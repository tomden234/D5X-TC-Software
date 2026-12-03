// D5XSlicer (D5X-TC) - machine kinematics for the slicer: 3-PRS bed, RTCP and tilt split (AP8).
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
#include "d5x/kinematics/D5XKinematics.hpp"

#include <algorithm>
#include <cmath>
#include <fstream>
#include <map>
#include <stdexcept>

#include <nlohmann/json.hpp>

namespace Slic3r {
namespace D5X {

// ======================================================================== rotation helpers
Mat3 rot_x(double deg)
{
    const double c = std::cos(deg * kDeg), s = std::sin(deg * kDeg);
    Mat3 R;
    R << 1, 0, 0, 0, c, -s, 0, s, c;
    return R;
}

Mat3 rot_y(double deg)
{
    const double c = std::cos(deg * kDeg), s = std::sin(deg * kDeg);
    Mat3 R;
    R << c, 0, s, 0, 1, 0, -s, 0, c;
    return R;
}

Mat3 rot_z(double deg)
{
    const double c = std::cos(deg * kDeg), s = std::sin(deg * kDeg);
    Mat3 R;
    R << c, -s, 0, s, c, 0, 0, 0, 1;
    return R;
}

Mat3 axis_angle(const Vec3 &axis, double rad)
{
    return Eigen::AngleAxisd(rad, axis.normalized()).toRotationMatrix();
}

Mat3 rot_from_n(const Vec3 &nin)
{
    const Vec3 n = nin.normalized();
    if (n.z() <= -1.0 + 1e-12) {
        // 180 deg: rotate about x (any horizontal axis is minimal)
        return rot_x(180.0);
    }
    const double k = 1.0 / (1.0 + n.z());
    Mat3 R;
    R << 1.0 - k * n.x() * n.x(), -k * n.x() * n.y(), n.x(),
         -k * n.x() * n.y(), 1.0 - k * n.y() * n.y(), n.y(),
         -n.x(), -n.y(), n.z();
    return R;
}

Mat3 rot_tilt(double az_deg, double tilt_deg)
{
    const Vec3 axis(-std::sin(az_deg * kDeg), std::cos(az_deg * kDeg), 0.0);
    return axis_angle(axis, tilt_deg * kDeg);
}

Vec3 bed_normal(double a_deg, double b_deg)
{
    const double ca = std::cos(a_deg * kDeg), sa = std::sin(a_deg * kDeg);
    const double cb = std::cos(b_deg * kDeg), sb = std::sin(b_deg * kDeg);
    return Vec3(ca * sb, -sa, ca * cb);
}

std::pair<double, double> normal_to_ab(const Vec3 &nin)
{
    const Vec3   n = nin.normalized();
    const double a = -std::asin(std::clamp(n.y(), -1.0, 1.0)) / kDeg;
    const double b = std::atan2(n.x(), n.z()) / kDeg;
    return {a, b};
}

std::pair<double, double> normal_to_az_tilt(const Vec3 &nin)
{
    const Vec3   n    = nin.normalized();
    const double tilt = std::acos(std::clamp(n.z(), -1.0, 1.0)) / kDeg;
    double       az   = tilt > 1e-9 ? std::atan2(n.y(), n.x()) / kDeg : 0.0;
    az = std::fmod(az + 360.0, 360.0);
    return {az, tilt};
}

std::pair<double, double> axis_to_pq(const Vec3 &n_world)
{
    const auto at = normal_to_az_tilt(n_world);
    return {at.second, at.second > 1e-9 ? at.first : 0.0};
}

Vec3 pq_to_axis(double P_deg, double Q_deg)
{
    const double sp = std::sin(P_deg * kDeg);
    return Vec3(sp * std::cos(Q_deg * kDeg), sp * std::sin(Q_deg * kDeg), std::cos(P_deg * kDeg));
}

// ======================================================================== machine description
MachineDesc MachineDesc::load(const std::string &path)
{
    std::ifstream f(path, std::ios::binary);
    if (!f)
        throw std::runtime_error("D5X: cannot open machine description " + path);
    nlohmann::json j;
    try {
        f >> j;
    } catch (const std::exception &e) {
        throw std::runtime_error("D5X: invalid JSON in " + path + ": " + e.what());
    }
    MachineDesc m;
    try {
        m.source         = path;
        m.schema_version = j.value("schema_version", std::string());
        const auto &bed  = j.at("bed");
        const std::string kin = bed.value("kinematics", std::string("3-PRS"));
        if (kin == "fixed") {
            // fixed flat bed (2026-12-03): the 3-PRS data keep their defaults and only the pose (0, 0) is allowed
            m.bed.fixed    = true;
            m.bed.tilt_max = 0.0;
        } else if (kin != "3-PRS") {
            throw std::runtime_error("bed.kinematics is neither 3-PRS nor fixed");
        } else {
            std::map<std::string, double> tower_angle;
            for (const auto &t : j.at("towers"))
                tower_angle[t.at("name").get<std::string>()] = t.at("angle").get<double>();
            m.bed.tower_angles = {tower_angle.at("A"), tower_angle.at("B"), tower_angle.at("C")};
            m.bed.star_r       = bed.at("star_joint_radius").get<double>();
            m.bed.star_z       = bed.at("star_joint_z").get<double>();
            m.bed.pivot_r      = bed.at("slider_pivot_radius").get<double>();
            m.bed.strut_len    = bed.at("strut_length").get<double>();
            m.bed.tilt_max     = bed.at("tilt_max").get<double>();
            m.bed.stroke       = {bed.at("slider_stroke")[0].get<double>(), bed.at("slider_stroke")[1].get<double>()};
            m.bed.lean         = {bed.at("strut_lean_limits")[0].get<double>(), bed.at("strut_lean_limits")[1].get<double>()};
        }
        m.bed.print_r      = bed.at("print_diameter").get<double>() / 2.0;
        const auto &bv     = j.at("build_volume");
        m.volume_r         = bv.at("diameter").get<double>() / 2.0;
        m.volume_h         = bv.at("height").get<double>();
        m.target_head_tilt.clear();
        if (j.at("hexapod").value("head_tilt_enabled", true)) {
            for (const auto &t : j.at("hexapod").at("target_head_tilt"))
                m.target_head_tilt.emplace_back(t.at("r_max").get<double>(), t.at("tilt").get<double>());
        } else {
            m.target_head_tilt.emplace_back(1e9, 0.0); // head held level
        }
    } catch (const std::exception &e) {
        throw std::runtime_error("D5X: machine description " + path + " incomplete: " + e.what());
    }
    return m;
}

double MachineDesc::head_tilt_target(double r) const
{
    for (size_t i = 0; i < target_head_tilt.size(); ++i) {
        const auto &band = target_head_tilt[i];
        if (i == 0 ? (r < band.first) : (r <= band.first))
            return band.second;
    }
    return 0.0;
}

// ======================================================================== 3-PRS bed
Bed3PRS::Bed3PRS(const BedGeometry &g) : m_g(g)
{
    for (int k = 0; k < 3; ++k) {
        const double ph = g.tower_angles[k] * kDeg;
        m_u[k]          = Vec3(std::cos(ph), std::sin(ph), 0.0);
        m_t[k]          = Vec3(-std::sin(ph), std::cos(ph), 0.0);
    }
    // null vector of the 2x3 matrix of tangents (eliminates the bed xy shift)
    const Vec3 r1(m_t[0].x(), m_t[1].x(), m_t[2].x());
    const Vec3 r2(m_t[0].y(), m_t[1].y(), m_t[2].y());
    const Vec3 lam = r1.cross(r2);
    m_lam          = {lam[0], lam[1], lam[2]};
    Eigen::Matrix2d M = Eigen::Matrix2d::Zero();
    for (int k = 0; k < 3; ++k) {
        const Eigen::Vector2d t(m_t[k].x(), m_t[k].y());
        M += t * t.transpose();
    }
    m_Minv = M.inverse();
    // reference of the slider coordinate: pivot heights of the flat bed
    const BedPose flat = solve(0.0, 0.0, 0.0);
    m_pivot_flat       = flat.slider;
}

BedPose Bed3PRS::solve(double a_deg, double b_deg, double heave) const
{
    BedPose bp;
    bp.a          = a_deg;
    bp.b          = b_deg;
    const Vec3 n  = bed_normal(a_deg, b_deg);
    const Mat3 Rt = rot_from_n(n);
    const auto at = normal_to_az_tilt(n);
    bp.az         = at.first;
    bp.tilt       = at.second;
    std::array<double, 3> al{}, be{}, ga{};
    double A = 0, B = 0, C = 0;
    for (int k = 0; k < 3; ++k) {
        al[k] = m_g.star_r * (Rt * m_u[k]).dot(m_t[k]);
        be[k] = m_g.star_r * (Rt * m_t[k]).dot(m_t[k]);
        ga[k] = m_g.star_z * n.dot(m_t[k]);
        A += m_lam[k] * al[k];
        B += m_lam[k] * be[k];
        C += m_lam[k] * ga[k];
    }
    const double R0  = std::hypot(A, B);
    bool         ok  = true;
    double       yaw = 0.0;
    if (R0 < 1e-12 || std::abs(C) > R0) {
        ok = false;
        bp.reasons |= BedStrutReach;
    } else {
        const double ph = std::atan2(B, A), de = std::acos(-C / R0);
        const double y1 = std::remainder(ph + de, 2.0 * kPi);
        const double y2 = std::remainder(ph - de, 2.0 * kPi);
        yaw             = std::abs(y1) <= std::abs(y2) ? y1 : y2;
    }
    const double c = std::cos(yaw), s = std::sin(yaw);
    Eigen::Vector2d g(0, 0);
    for (int k = 0; k < 3; ++k) {
        const double gk = c * al[k] + s * be[k] + ga[k];
        g += Eigen::Vector2d(m_t[k].x(), m_t[k].y()) * gk;
    }
    const Eigen::Vector2d pxy = -(m_Minv * g);
    bp.p    = Vec3(pxy.x(), pxy.y(), heave);
    bp.R    = Rt * rot_z(yaw / kDeg);
    bp.yaw  = yaw / kDeg;
    const double ls = m_g.strut_len;
    for (int k = 0; k < 3; ++k) {
        const Vec3   sP(m_g.star_r * m_u[k].x(), m_g.star_r * m_u[k].y(), m_g.star_z);
        const Vec3   S  = bp.R * sP + bp.p;
        const double dr = S.dot(m_u[k]) - m_g.pivot_r;
        if (!(std::abs(dr) < ls)) {
            ok = false;
            bp.reasons |= BedStrutReach;
        }
        const double drc = std::clamp(dr, -ls, ls);
        bp.slider[k]     = S.z() - std::sqrt(ls * ls - drc * drc) - m_pivot_flat[k];
        bp.lean[k]       = std::asin(drc / ls) / kDeg;
    }
    bp.ok = ok;
    return bp;
}

BedPose Bed3PRS::pose(double a_deg, double b_deg, double heave) const
{
    if (m_g.fixed) {
        BedPose bp;
        bp.a = a_deg, bp.b = b_deg;
        bp.reasons = std::abs(a_deg) > 1e-9 || std::abs(b_deg) > 1e-9 ? unsigned(BedTilt) : 0u;
        bp.ok      = bp.reasons == 0;
        (void) heave;
        return bp;
    }
    BedPose bp = solve(a_deg, b_deg, heave);
    if (bp.tilt > m_g.tilt_max + 1e-9)
        bp.reasons |= BedTilt;
    for (int k = 0; k < 3; ++k) {
        if (bp.slider[k] < m_g.stroke[0] - 1e-9 || bp.slider[k] > m_g.stroke[1] + 1e-9)
            bp.reasons |= BedStroke;
        if (bp.lean[k] < m_g.lean[0] || bp.lean[k] > m_g.lean[1])
            bp.reasons |= BedLean;
    }
    bp.ok = bp.reasons == 0;
    return bp;
}

// ======================================================================== RTCP
Rtcp::Rtcp(const MachineDesc &m) : m_m(m), m_bed(m.bed) {}

Vec3 Rtcp::bed_to_world(const Vec3 &p_bed, double a, double b) const
{
    const BedPose bp = m_bed.pose(a, b);
    return bp.p + bp.R * p_bed;
}

Vec3 Rtcp::world_to_bed(const Vec3 &p_world, double a, double b) const
{
    const BedPose bp = m_bed.pose(a, b);
    return bp.R.transpose() * (p_world - bp.p);
}

MachinePose Rtcp::pose(const Vec3 &p_bed, const Vec3 &axis_bed, const BedPose &bed) const
{
    MachinePose mp;
    mp.bed        = bed;
    mp.A          = bed.a;
    mp.B          = bed.b;
    mp.tcp_world  = bed.p + bed.R * p_bed;
    mp.axis_world = (bed.R * axis_bed.normalized()).normalized();
    const auto pq = axis_to_pq(mp.axis_world);
    mp.P          = pq.first;
    mp.Q          = pq.second;
    return mp;
}

MachinePose Rtcp::pose(const Vec3 &p_bed, const Vec3 &axis_bed, double a, double b) const
{
    return pose(p_bed, axis_bed, m_bed.pose(a, b));
}

// ======================================================================== tilt split
TiltSplit split_tilt(const Rtcp &rtcp, const Vec3 &d_in, double bed_tilt_deg)
{
    TiltSplit   ts;
    const Vec3  d  = d_in.normalized();
    const auto  at = normal_to_az_tilt(d);
    ts.total_tilt  = at.second;
    const double beta = std::clamp(bed_tilt_deg, 0.0, ts.total_tilt);
    double yaw = 0.0;
    BedPose bp;
    double a = 0, b = 0;
    for (int it = 0; it < 6; ++it) {
        // bed normal leans away from d (towards az + 180) by beta; the parasitic yaw turns d about the
        // bed normal, so the lean direction is corrected by the yaw of the previous iteration
        const Vec3 n = beta > 1e-12 ? Vec3(rot_tilt(at.first + yaw + 180.0, beta) * Vec3::UnitZ()) : Vec3::UnitZ();
        const auto ab = normal_to_ab(n);
        a  = ab.first;
        b  = ab.second;
        bp = rtcp.bed().pose(a, b);
        if (std::abs(bp.yaw - yaw) < 1e-10)
            break;
        yaw = bp.yaw;
    }
    ts.a          = a;
    ts.b          = b;
    ts.bed        = bp;
    ts.bed_tilt   = bp.tilt;
    ts.axis_world = (bp.R * d).normalized();
    const auto pq = axis_to_pq(ts.axis_world);
    ts.P          = pq.first;
    ts.Q          = pq.second;
    return ts;
}

std::vector<double> bed_tilt_candidates(double total, double bed_max, double head_max, double step)
{
    std::vector<double> out;
    const double hi = std::min(total, bed_max);
    const double lo = std::max(0.0, total - head_max);
    if (hi < lo - 1e-9)
        return out;
    out.push_back(hi);
    for (double v = std::floor((hi - 1e-9) / step) * step; v > lo + 1e-9; v -= step)
        out.push_back(v);
    if (lo < hi - 1e-9)
        out.push_back(lo);
    return out;
}

} // namespace D5X
} // namespace Slic3r
