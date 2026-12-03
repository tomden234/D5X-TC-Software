// D5XSlicer (D5X-TC) - tilt slicing and I3 G-code output (work package AP8).
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
#include "d5x/tilt/TiltSlicer.hpp"

#include <algorithm>
#include <array>
#include <chrono>
#include <cmath>
#include <cstdio>
#include <functional>
#include <limits>
#include <map>
#include <set>
#include <sstream>

#include "d5x/tilt/OrcaRegionRunner.hpp"

namespace Slic3r {
namespace D5X {

namespace {

constexpr const char *kI3Version = "0.1";

double angle_deg(const Vec3 &u, const Vec3 &v)
{
    return std::acos(std::clamp(u.normalized().dot(v.normalized()), -1.0, 1.0)) / kDeg;
}

std::string fmt(const char *f, double v)
{
    char buf[64];
    std::snprintf(buf, sizeof(buf), f, v);
    return buf;
}

// ------------------------------------------------------------------------------ pieces
struct Piece
{
    PieceInfo            info;
    bool                 is_fan = false;
    indexed_triangle_set local; // mesh in the Orca frame of the piece
    double               layer_height = 0.2;
    RegionProgram        prog;

    Vec3 to_bed(const Vec3 &l) const { return is_fan ? info.fan.to_bed(l) : info.rigid.to_bed(l); }
    // tool axis; in the fan the orientation is clamped to [0, delta]
    Vec3 dir(const Vec3 &l) const
    {
        return is_fan ? info.fan.normal(std::clamp(info.fan.psi_of(l), 0.0, info.fan.delta)) : info.rigid.d;
    }
    // Fan pieces, layer aware: the orientation belongs to the layer (slab height lz) the move prints in
    // or travels to; a point above that layer (z-hop, lift) is moved along the layer normal instead of
    // rotating further about the hinge. So the bed/head angles change once per layer (layer change)
    // and not on every z-hop.
    Vec3 fan_dir(double lz) const { return info.fan.normal(std::clamp(lz / info.fan.r_ref, 0.0, info.fan.delta)); }
    Vec3 fan_point(const Vec3 &l, double lz) const
    {
        Vec3 p = info.fan.to_bed(Vec3(l.x(), l.y(), std::min(l.z(), lz)));
        if (l.z() > lz)
            p += (l.z() - lz) * fan_dir(lz);
        return p;
    }
    // extrusion scale (true layer thickness / Orca layer height) for an in-layer segment
    double e_scale(const Vec3 &a, const Vec3 &b) const
    {
        if (!is_fan)
            return 1.0;
        const double r = 0.5 * (info.fan.r_of(a) + info.fan.r_of(b));
        return info.fan.thickness(std::max(r, 0.0)) / info.fan.layer_height_slab();
    }
};

// ------------------------------------------------------------------------------ poses
struct PathPoint
{
    Vec3   p_bed = Vec3::Zero();
    Vec3   n_bed = Vec3::UnitZ();
    double a = 0, b = 0;
    double P = 0, Q = 0;
    Vec3   world      = Vec3::Zero();
    Vec3   axis_world = Vec3::UnitZ();
    bool   bed_ok     = true;
};

class Poser
{
public:
    Poser(const Rtcp &rtcp, double cap, bool tilted) : m_rtcp(rtcp), m_cap(cap), m_tilted(tilted) {}
    PathPoint at(const Vec3 &p_bed, const Vec3 &n_bed) const
    {
        PathPoint pp;
        pp.p_bed = p_bed;
        pp.n_bed = n_bed.normalized();
        if (!m_tilted) {
            pp.world      = p_bed;
            pp.axis_world = Vec3::UnitZ();
            return pp;
        }
        const double tilt = angle_deg(pp.n_bed, Vec3::UnitZ());
        const TiltSplit ts = cached(pp.n_bed, std::min(tilt, m_cap));
        pp.a          = ts.a;
        pp.b          = ts.b;
        pp.P          = ts.P;
        pp.Q          = ts.Q;
        pp.axis_world = ts.axis_world;
        pp.world      = ts.bed.p + ts.bed.R * p_bed;
        pp.bed_ok     = ts.bed.ok;
        return pp;
    }
    const Rtcp &rtcp() const { return m_rtcp; }
    bool tilted() const { return m_tilted; }

private:
    TiltSplit cached(const Vec3 &n, double beta) const
    {
        if (m_has && (n - m_last_n).squaredNorm() < 1e-24 && std::abs(beta - m_last_beta) < 1e-12)
            return m_last;
        m_last      = split_tilt(m_rtcp, n, beta);
        m_last_n    = n;
        m_last_beta = beta;
        m_has       = true;
        return m_last;
    }
    const Rtcp       &m_rtcp;
    double            m_cap;
    bool              m_tilted;
    mutable bool      m_has = false;
    mutable Vec3      m_last_n;
    mutable double    m_last_beta = 0;
    mutable TiltSplit m_last;
};

// ------------------------------------------------------------------------------ emitter
struct Stats
{
    size_t g1 = 0, subdivided_moves = 0, extra_points = 0, joins = 0, tool_changes = 0;
    double e_total = 0, max_dev = 0, max_axis_dev = 0, max_angle_step = 0;
    double max_bed_tilt = 0, max_head_tilt = 0;
    bool   bed_limits_ok = true;
    std::vector<std::string> notes;
};

void interpolation_error(const Rtcp &rtcp, const PathPoint &A, const PathPoint &B, double t, const PathPoint &M, double &dev,
                         double &axdev);

// AP10: dynamic tilting setup handed to Emitter::finalize (nullptr = AP8 output, angles change per layer)
struct DynamicSetup
{
    TiltLimits      limits;
    DynamicSettings settings;
    nlohmann::json  report; // filled by finalize
    bool            applied = false;
};

// AP10: the emitter records the program first (text lines and G1 end points with their AP8 target pose)
// and writes it in finalize(): unchanged (AP8) or with the smoothed angle profiles of dynamic tilting.
class Emitter
{
public:
    Emitter(const Poser &poser, const TiltSliceOptions &opt) : m_poser(poser), m_opt(opt) {}

    std::ostringstream        out;
    std::vector<TwinWaypoint> wps;
    std::vector<int>          wp_tool;
    std::vector<size_t>       wp_line;
    std::vector<int>          wp_layer;  // global layer of the waypoint
    std::vector<char>         wp_forced; // join / approach / finish / tool change points
    int                       cur_layer = 0;
    std::vector<int>          piece_first_layers; // global layer at the start of each piece
    Stats                     st;
    int                       tool = 0;
    bool                      has_pos = false;
    PathPoint                 last;
    double                    retracted = 0; // mm of filament currently retracted
    size_t                    line_no   = 0;
    std::ostringstream        csv;
    bool                      want_csv = false;
    std::string               csv_piece;

    // ---- recording (called while the pieces are emitted)
    void line(const std::string &s)
    {
        Rec r;
        r.kind = Rec::Text;
        r.text = s;
        m_recs.push_back(std::move(r));
    }

    void g1(const PathPoint &pp, double e, double f, const char *kind, bool force_wp = false)
    {
        Rec r;
        r.kind     = Rec::Move;
        r.pp       = pp;
        r.e        = e;
        r.f        = f;
        r.what     = kind;
        r.force_wp = force_wp;
        r.layer    = cur_layer;
        r.tool     = tool;
        r.piece    = csv_piece;
        m_recs.push_back(std::move(r));
        if (std::abs(e) > 1e-9 && e < 0)
            retracted += -e;
        last    = pp;
        has_pos = true;
    }
    void flush_waypoint() { m_recs.push_back(marker(Rec::FlushWp)); }
    void extrude_only(double e, double f)
    {
        Rec r;
        r.kind = Rec::ExtrudeOnly;
        r.e    = e;
        r.f    = f;
        m_recs.push_back(std::move(r));
        if (e < 0)
            retracted += -e;
        else
            retracted = std::max(0.0, retracted - e);
    }
    void reset_feed() { m_recs.push_back(marker(Rec::ResetFeed)); }
    // after D5X_PARK_BED / D5X_TILT OFF the machine is at 0 deg: write all angle words on the next G1
    void reset_angles() { m_recs.push_back(marker(Rec::ResetAngles)); }

    // ---- writing: AP8 output (dyn == nullptr or flat program) or AP10 dynamic tilting
    void finalize(DynamicSetup *dyn);

private:
    enum Kind { KText, KMove, KExtrudeOnly, KResetFeed, KResetAngles, KFlushWp };
    struct Rec
    {
        enum { Text = KText, Move = KMove, ExtrudeOnly = KExtrudeOnly, ResetFeed = KResetFeed, ResetAngles = KResetAngles, FlushWp = KFlushWp };
        int         kind = Text;
        std::string text;
        PathPoint   pp;
        double      e = 0, f = 0;
        const char *what = "";
        bool        force_wp = false;
        int         layer = 0, tool = 0;
        std::string piece;
    };
    static Rec marker(int k)
    {
        Rec r;
        r.kind = k;
        return r;
    }
    struct CsvExtra
    {
        double t = 0, scale = 1, dev = 0;
        const PathPoint *target = nullptr;
    };

    void write_line(const std::string &s)
    {
        out << s << '\n';
        ++line_no;
    }
    void write_extrude_only(double e, double f)
    {
        std::ostringstream l;
        l << "G1 E" << fmt("%.5f", e);
        if (f > 0) {
            l << " F" << fmt("%.0f", f);
            m_lastF = f;
        }
        write_line(l.str());
    }

    void write_g1(const PathPoint &pp, double e, double f, const char *kind, bool force_wp, int layer, int wtool,
                  const std::string &piece, const CsvExtra &cx)
    {
        std::ostringstream l;
        l << "G1 X" << fmt("%.3f", pp.world.x()) << " Y" << fmt("%.3f", pp.world.y()) << " Z" << fmt("%.3f", pp.world.z());
        if (m_poser.tilted()) {
            double Q = pp.P < 1e-6 && m_have_angles ? m_lastQ : pp.Q;
            // AP10: compare with the last WRITTEN value, so that slowly changing (smoothed) angles cannot
            // drift away from the G-code in steps below the threshold
            if (!m_have_angles || std::abs(pp.a - m_lastA) > 5e-5) {
                l << " A" << fmt("%.4f", pp.a);
                m_lastA = pp.a;
            }
            if (!m_have_angles || std::abs(pp.b - m_lastB) > 5e-5) {
                l << " B" << fmt("%.4f", pp.b);
                m_lastB = pp.b;
            }
            if (!m_have_angles || std::abs(pp.P - m_lastP) > 5e-5) {
                l << " P" << fmt("%.4f", pp.P);
                m_lastP = pp.P;
            }
            if (!m_have_angles || std::abs(Q - m_lastQ) > 5e-5) {
                l << " Q" << fmt("%.4f", Q);
                m_lastQ = Q;
            }
            m_have_angles = true;
            st.max_bed_tilt  = std::max(st.max_bed_tilt, angle_deg(bed_normal(pp.a, pp.b), Vec3::UnitZ()));
            st.max_head_tilt = std::max(st.max_head_tilt, pp.P);
            if (!pp.bed_ok)
                st.bed_limits_ok = false;
        }
        if (std::abs(e) > 1e-9) {
            l << " E" << fmt("%.5f", e);
            if (e > 0)
                st.e_total += e;
        }
        if (f > 0 && std::abs(f - m_lastF) > 0.5) {
            l << " F" << fmt("%.0f", f);
            m_lastF = f;
        }
        write_line(l.str());
        ++st.g1;
        // twin waypoint (thinned by distance, always on pose changes and forced points)
        bool keep = force_wp || wps.empty() || (pp.p_bed - wps.back().p_bed).norm() >= m_opt.twin_thin ||
                    std::abs(pp.a - wps.back().a) > 0.1 || std::abs(pp.b - wps.back().b) > 0.1 ||
                    angle_deg(pp.n_bed, wps.back().n_bed) > 0.1 || wp_tool.back() != wtool;
        if (keep) {
            wps.push_back(TwinWaypoint{pp.p_bed, pp.n_bed, pp.a, pp.b});
            wp_tool.push_back(wtool);
            wp_line.push_back(line_no);
            wp_layer.push_back(layer);
            wp_forced.push_back(force_wp ? 1 : 0);
        } else {
            m_pending       = TwinWaypoint{pp.p_bed, pp.n_bed, pp.a, pp.b};
            m_pending_line  = line_no;
            m_pending_layer = layer;
            m_has_pending   = true;
        }
        if (keep)
            m_has_pending = false;
        m_wtool = wtool;
        if (want_csv) {
            const PathPoint &tg = cx.target ? *cx.target : pp;
            csv << line_no << ',' << piece << ',' << kind << ',' << pp.p_bed.x() << ',' << pp.p_bed.y() << ',' << pp.p_bed.z() << ','
                << pp.n_bed.x() << ',' << pp.n_bed.y() << ',' << pp.n_bed.z() << ',' << pp.a << ',' << pp.b << ',' << pp.world.x()
                << ',' << pp.world.y() << ',' << pp.world.z() << ',' << pp.P << ',' << pp.Q << ',' << e << ',' << f << ','
                // AP10 columns: nominal time, AP8 target pose, deviation of the tool axis, feed factor
                << cx.t << ',' << tg.a << ',' << tg.b << ',' << tg.P << ',' << tg.Q << ',' << tg.n_bed.x() << ',' << tg.n_bed.y() << ','
                << tg.n_bed.z() << ',' << cx.dev << ',' << cx.scale << '\n';
        }
    }
    void write_flush_waypoint()
    {
        if (m_has_pending) {
            wps.push_back(m_pending);
            wp_tool.push_back(m_wtool);
            wp_line.push_back(m_pending_line);
            wp_layer.push_back(m_pending_layer);
            wp_forced.push_back(1);
            m_has_pending = false;
        }
    }

    const Poser            &m_poser;
    const TiltSliceOptions &m_opt;
    std::vector<Rec>        m_recs;
    bool                    m_have_angles = false;
    double                  m_lastA = 0, m_lastB = 0, m_lastP = 0, m_lastQ = 0, m_lastF = -1;
    bool                    m_has_pending = false;
    TwinWaypoint            m_pending;
    size_t                  m_pending_line  = 0;
    int                     m_pending_layer = 0;
    int                     m_wtool         = 0;
};

bool is_hard_boundary(const std::string &t)
{
    if (t.rfind("D5X_TILT", 0) == 0 || t.rfind("D5X_PARK_BED", 0) == 0)
        return true;
    // tool change T0..T7
    return t.size() == 2 && t[0] == 'T' && t[1] >= '0' && t[1] <= '9';
}

void Emitter::finalize(DynamicSetup *dyn)
{
    st.max_bed_tilt  = 0;
    st.max_head_tilt = 0;
    st.bed_limits_ok = true;
    const bool dynamic = dyn != nullptr && m_poser.tilted();
    // ---------------------------------------------------------------- AP8: replay unchanged
    auto replay_marker = [&](const Rec &r) {
        switch (r.kind) {
        case Rec::Text: write_line(r.text); break;
        case Rec::ExtrudeOnly: write_extrude_only(r.e, r.f); break;
        case Rec::ResetFeed: m_lastF = -1; break;
        case Rec::ResetAngles: m_have_angles = false; break;
        case Rec::FlushWp: write_flush_waypoint(); break;
        case Rec::Move: break;
        }
    };
    if (!dynamic) {
        for (const Rec &r : m_recs) {
            if (r.kind == Rec::Move)
                write_g1(r.pp, r.e, r.f, r.what, r.force_wp, r.layer, r.tool, r.piece, CsvExtra());
            else
                replay_marker(r);
        }
        return;
    }
    // ---------------------------------------------------------------- AP10: dynamic tilting
    const Rtcp &rtcp = m_poser.rtcp();
    std::vector<DynPoint> dp;
    std::vector<size_t>   rec_of; // record index of each point
    bool boundary = true;
    double last_feed = m_opt.join_feed / 60.0;
    for (size_t i = 0; i < m_recs.size(); ++i) {
        const Rec &r = m_recs[i];
        if ((r.kind == Rec::Text && is_hard_boundary(r.text)) || r.kind == Rec::ResetAngles) {
            boundary = true;
            continue;
        }
        if (r.kind != Rec::Move)
            continue;
        DynPoint p;
        p.p_bed = r.pp.p_bed;
        p.A     = r.pp.a;
        p.B     = r.pp.b;
        p.I     = r.pp.axis_world.x();
        p.J     = r.pp.axis_world.y();
        p.n_bed = r.pp.n_bed;
        p.len   = (boundary || dp.empty()) ? 0.0 : (r.pp.p_bed - dp.back().p_bed).norm();
        if (r.f > 0)
            last_feed = r.f / 60.0;
        p.feed          = last_feed;
        p.extrude       = r.e > 1e-9;
        p.segment_start = boundary;
        boundary        = false;
        dp.push_back(p);
        rec_of.push_back(i);
    }
    const DynamicResult res = smooth_tilt_dynamics(rtcp, dp, dyn->limits, dyn->settings);
    dyn->report = res.report;
    if (!res.ok) {
        // keep the AP8 program (angles per layer); the firmware limits the angle steps itself
        dyn->report["fallback"] = "AP8 output (per-layer angles): " + res.error;
        dyn->applied            = false;
        for (const Rec &r : m_recs) {
            if (r.kind == Rec::Move)
                write_g1(r.pp, r.e, r.f, r.what, r.force_wp, r.layer, r.tool, r.piece, CsvExtra());
            else
                replay_marker(r);
        }
        return;
    }
    dyn->applied = true;
    // pose from the smoothed channels (RTCP exact for the bed-frame point)
    auto pose_of = [&](const Vec3 &p_bed, const std::array<double, 4> &c) {
        PathPoint pp;
        pp.p_bed          = p_bed;
        pp.a              = c[0];
        pp.b              = c[1];
        const BedPose bp  = rtcp.bed().pose(c[0], c[1]);
        pp.axis_world     = ij_to_axis(c[2], c[3]);
        const auto pq     = axis_to_pq(pp.axis_world);
        pp.P              = pq.first;
        pp.Q              = pq.second;
        pp.world          = bp.p + bp.R * p_bed;
        pp.n_bed          = (bp.R.transpose() * pp.axis_world).normalized();
        pp.bed_ok         = bp.ok;
        return pp;
    };
    st.max_dev = st.max_axis_dev = st.max_angle_step = 0;
    size_t extra = 0, subdivided = 0;
    PathPoint prev;
    size_t    j = 0; // point index
    for (size_t i = 0; i < m_recs.size(); ++i) {
        const Rec &r = m_recs[i];
        if (r.kind != Rec::Move) {
            replay_marker(r);
            continue;
        }
        const std::array<double, 4> c = {res.A[j], res.B[j], res.I[j], res.J[j]};
        const PathPoint S             = pose_of(r.pp.p_bed, c);
        const double    f_out         = r.f > 0 ? r.f * res.feed_scale[j] : r.f;
        CsvExtra        cx;
        cx.t      = res.t[j];
        cx.scale  = res.feed_scale[j];
        cx.dev    = res.dev_deg[j];
        cx.target = &r.pp;
        if (dp[j].segment_start || j == 0) {
            write_g1(S, r.e, f_out, r.what, r.force_wp, r.layer, r.tool, r.piece, cx);
        } else {
            // subdivide until the firmware interpolation (I3, AP9-F3) stays within the tolerances
            const double t0 = res.t[j - 1], t1 = res.t[j];
            const Vec3   p0 = prev.p_bed, p1 = r.pp.p_bed;
            auto point = [&](double u) { return pose_of((1.0 - u) * p0 + u * p1, res.at(t0 + u * (t1 - t0))); };
            std::vector<std::pair<double, PathPoint>> pieces;
            std::function<void(double, double, const PathPoint &, const PathPoint &, int)> rec =
                [&](double u0, double u1, const PathPoint &A, const PathPoint &B, int depth) {
                    const double um = 0.5 * (u0 + u1);
                    const PathPoint M = point(um);
                    double dev = 0, axdev = 0;
                    interpolation_error(rtcp, A, B, 0.5, M, dev, axdev);
                    const double dang = std::max({std::abs(A.a - B.a), std::abs(A.b - B.b), angle_deg(A.axis_world, B.axis_world)});
                    if ((dang > m_opt.angle_step_max || dev > m_opt.chord_tol || axdev > m_opt.axis_tol_deg) && depth < 16) {
                        rec(u0, um, A, M, depth + 1);
                        rec(um, u1, M, B, depth + 1);
                        return;
                    }
                    if (dang > 1e-9) {
                        for (double q : {0.25, 0.5, 0.75}) {
                            double d2 = 0, a2 = 0;
                            interpolation_error(rtcp, A, B, q, point(u0 + q * (u1 - u0)), d2, a2);
                            st.max_dev      = std::max(st.max_dev, d2);
                            st.max_axis_dev = std::max(st.max_axis_dev, a2);
                        }
                        st.max_angle_step = std::max(st.max_angle_step, dang);
                    }
                    pieces.emplace_back(u1, u1 >= 1.0 ? S : B);
                };
            rec(0.0, 1.0, prev, S, 0);
            if (pieces.size() > 1) {
                ++subdivided;
                extra += pieces.size() - 1;
            }
            double u_prev = 0.0;
            for (size_t q = 0; q < pieces.size(); ++q) {
                const double u1 = pieces[q].first;
                CsvExtra     cq = cx;
                cq.t            = t0 + u1 * (t1 - t0);
                write_g1(pieces[q].second, r.e * (u1 - u_prev), f_out, r.what, r.force_wp && q + 1 == pieces.size(), r.layer, r.tool,
                         r.piece, cq);
                u_prev = u1;
            }
        }
        prev = S;
        ++j;
    }
    st.subdivided_moves += subdivided;
    st.extra_points += extra;
    dyn->report["subdivided_moves"] = subdivided;
    dyn->report["extra_points"]     = extra;
}

// Deviation of the firmware interpolation (I3 + AP9-F3) at fraction t between A and B from the intended point M.
void interpolation_error(const Rtcp &rtcp, const PathPoint &A, const PathPoint &B, double t, const PathPoint &M, double &dev,
                         double &axdev)
{
    const Vec3   w = (1 - t) * A.world + t * B.world;
    const double a = (1 - t) * A.a + t * B.a, b = (1 - t) * A.b + t * B.b;
    const BedPose bp = rtcp.bed().pose(a, b);
    const Vec3   pb  = bp.R.transpose() * (w - bp.p);
    dev              = (pb - M.p_bed).norm();
    const Vec3 ia = A.axis_world, ib = B.axis_world;
    const double i = (1 - t) * ia.x() + t * ib.x(), j = (1 - t) * ia.y() + t * ib.y();
    const Vec3 aw(i, j, std::sqrt(std::max(0.0, 1.0 - i * i - j * j)));
    axdev = angle_deg(bp.R.transpose() * aw, M.n_bed);
}

// Emits the curve c(t), t in [0, 1] (bed point and tool axis), as G1 moves so that the firmware
// interpolation stays within the tolerances. e/f are spread over the pieces by length.
void emit_curve(Emitter &em, const Poser &poser, const TiltSliceOptions &opt, const std::function<std::pair<Vec3, Vec3>(double)> &c,
                const PathPoint &start, double e_total, const std::function<double(double, double)> &e_scale, double f,
                const char *kind, bool force_wp = false)
{
    struct Seg { double t0, t1; PathPoint A, B; };
    auto point = [&](double t) {
        const auto pn = c(t);
        return poser.at(pn.first, pn.second);
    };
    std::vector<std::pair<double, PathPoint>> pts; // accepted end points (t, point)
    std::function<void(double, double, const PathPoint &, const PathPoint &, int)> rec =
        [&](double t0, double t1, const PathPoint &A, const PathPoint &B, int depth) {
            const double tm = 0.5 * (t0 + t1);
            const PathPoint M = point(tm);
            double dev = 0, axdev = 0;
            bool   split = false;
            if (poser.tilted()) {
                const double dang = std::max({std::abs(A.a - B.a), std::abs(A.b - B.b), angle_deg(A.axis_world, B.axis_world)});
                interpolation_error(poser.rtcp(), A, B, 0.5, M, dev, axdev);
                split = dang > opt.angle_step_max || dev > opt.chord_tol || axdev > opt.axis_tol_deg;
            } else {
                dev   = ((A.p_bed + B.p_bed) * 0.5 - M.p_bed).norm();
                split = dev > opt.chord_tol;
            }
            if (split && depth < 16) {
                rec(t0, tm, A, M, depth + 1);
                rec(tm, t1, M, B, depth + 1);
            } else {
                // record the final error at the quarter points too
                if (poser.tilted()) {
                    for (double q : {0.25, 0.5, 0.75}) {
                        double d2 = 0, a2 = 0;
                        interpolation_error(poser.rtcp(), A, B, q, point(t0 + q * (t1 - t0)), d2, a2);
                        em.st.max_dev      = std::max(em.st.max_dev, d2);
                        em.st.max_axis_dev = std::max(em.st.max_axis_dev, a2);
                    }
                    em.st.max_angle_step = std::max(em.st.max_angle_step,
                                                    std::max({std::abs(A.a - B.a), std::abs(A.b - B.b), angle_deg(A.axis_world, B.axis_world)}));
                } else {
                    em.st.max_dev = std::max(em.st.max_dev, dev);
                }
                pts.emplace_back(t1, B);
            }
        };
    const PathPoint end = point(1.0);
    rec(0.0, 1.0, start, end, 0);
    if (pts.size() > 1) {
        ++em.st.subdivided_moves;
        em.st.extra_points += pts.size() - 1;
    }
    double t_prev = 0.0;
    for (size_t i = 0; i < pts.size(); ++i) {
        const double t1    = pts[i].first;
        const double scale = e_scale(t_prev, t1);
        const double e     = e_total * (t1 - t_prev) * scale;
        const double fo    = (e_total > 0 && scale > 1.0) ? f / scale : f; // keep the volumetric rate of the Orca plan
        em.g1(pts[i].second, e, fo, kind, force_wp && i + 1 == pts.size());
        t_prev = t1;
    }
}

// Travel from the current position to `target` (bed point + tool axis): lift along the current axis,
// move above the target with the pose ramp (dynamic, subdivided), lower along the target axis.
void emit_join(Emitter &em, const Poser &poser, const TiltSliceOptions &opt, const PathPoint &target, double f_travel)
{
    ++em.st.joins;
    const PathPoint up_t = poser.at(target.p_bed + opt.lift * target.n_bed, target.n_bed);
    if (em.has_pos) {
        const PathPoint from = em.last;
        const PathPoint up_f = poser.at(from.p_bed + opt.lift * from.n_bed, from.n_bed);
        em.g1(up_f, 0, f_travel, "join", true);
        const Vec3 p0 = up_f.p_bed, p1 = up_t.p_bed, n0 = from.n_bed, n1 = target.n_bed;
        const double ang = std::acos(std::clamp(n0.dot(n1), -1.0, 1.0));
        auto curve = [&](double t) {
            Vec3 n = n0;
            if (ang > 1e-9) {
                const Vec3 ax = n0.cross(n1).normalized();
                n = axis_angle(ax, t * ang) * n0;
            }
            return std::make_pair(Vec3((1 - t) * p0 + t * p1), n);
        };
        emit_curve(em, poser, opt, curve, up_f, 0.0, [](double, double) { return 1.0; }, f_travel, "join", true);
    } else {
        em.g1(up_t, 0, f_travel, "approach", true);
    }
    em.g1(target, 0, f_travel, "join", true);
}

// ------------------------------------------------------------------------------ program emission
struct EmitContext
{
    int    global_layer   = 0;
    int    total_layers   = 0;
    double retract_length = 0.8;
    double retract_speed  = 2100; // mm/min
    double travel_feed    = 6000;
    bool   tilt_on_done   = false;
    bool   finished       = false;
};

void emit_finish(Emitter &em, const Poser &poser, const TiltSliceOptions &opt, EmitContext &ctx)
{
    if (ctx.finished)
        return;
    ctx.finished = true;
    if (em.retracted < 1e-6)
        em.extrude_only(-ctx.retract_length, ctx.retract_speed);
    if (em.has_pos) {
        const PathPoint up = poser.at(em.last.p_bed + std::max(opt.lift, 5.0) * em.last.n_bed, em.last.n_bed);
        em.g1(up, 0, ctx.travel_feed, "finish", true);
    }
    em.flush_waypoint();
    if (poser.tilted()) {
        em.line("; D5X: leave the tilted pose before the end G-code (I3: bed and head go to 0 deg)");
        em.line("D5X_TILT OFF");
    }
}

void emit_piece(Emitter &em, const Poser &poser, const TiltSliceOptions &opt, const Piece &pc, bool first, bool last, EmitContext &ctx)
{
    const auto &items = pc.prog.items;
    size_t first_ext = items.size(), last_move = items.size();
    for (size_t i = 0; i < items.size(); ++i)
        if (items[i].kind == RegionItem::Move) {
            if (first_ext == items.size() && items[i].move.e > 1e-9)
                first_ext = i;
            last_move = i;
        }
    em.csv_piece = pc.info.kind + std::to_string(pc.info.region);
    em.piece_first_layers.push_back(ctx.global_layer + 1);
    em.line("; D5X piece " + pc.info.kind + " region " + std::to_string(pc.info.region) + ": " + pc.info.note);
    if (first_ext == items.size()) {
        em.line("; (piece has no extrusion)");
        return;
    }
    // fan pieces: slab height of the layer each item belongs to (next extrusion at or after the item)
    std::vector<double> lzv(items.size(), 0.0);
    if (pc.is_fan) {
        double nxt = std::numeric_limits<double>::quiet_NaN();
        for (size_t k = items.size(); k-- > 0;) {
            if (items[k].kind == RegionItem::Move && items[k].move.e > 1e-9)
                nxt = items[k].move.to.z();
            lzv[k] = nxt;
        }
        double last_ext = 0.0;
        for (size_t k = 0; k < items.size(); ++k) {
            if (std::isnan(lzv[k]))
                lzv[k] = last_ext; // trailing moves after the last extrusion
            else if (items[k].kind == RegionItem::Move && items[k].move.e > 1e-9)
                last_ext = lzv[k];
        }
    }
    auto bed_point = [&](const Vec3 &l, size_t k) { return pc.is_fan ? pc.fan_point(l, lzv[k]) : pc.to_bed(l); };
    auto axis_at   = [&](const Vec3 &l, size_t k) { return pc.is_fan ? pc.fan_dir(lzv[k]) : pc.dir(l); };
    auto map_item  = [&](const Vec3 &l, size_t k) { return poser.at(bed_point(l, k), axis_at(l, k)); };
    bool approach_pending = true;
    double lead_net_e     = 0;
    for (size_t i = 0; i < items.size(); ++i) {
        const RegionItem &it = items[i];
        // ---- lead-in: commands and comments only, moves are replaced by the join
        if (i < first_ext) {
            if (it.kind == RegionItem::ExtrudeOnly)
                lead_net_e += it.e;
            else if (it.kind == RegionItem::Command) {
                std::string t = it.text;
                if (t.rfind("SET_PRINT_STATS_INFO TOTAL_LAYER=", 0) == 0)
                    t = "SET_PRINT_STATS_INFO TOTAL_LAYER=" + std::to_string(ctx.total_layers);
                if (!first && (t.rfind("PRINT_START", 0) == 0))
                    continue;
                em.line(t);
            } else if (it.kind == RegionItem::Comment) {
                if (it.text.rfind(";D5X_LAYER", 0) == 0) {
                    ++ctx.global_layer;
                    em.cur_layer = ctx.global_layer;
                    em.line(";LAYER_CHANGE");
                    em.line("SET_PRINT_STATS_INFO CURRENT_LAYER=" + std::to_string(ctx.global_layer));
                } else
                    em.line(it.text);
            } else if (it.kind == RegionItem::ToolChange) {
                em.tool = it.tool;
                em.line("D5X_PARK_BED");
                em.line("T" + std::to_string(it.tool));
                em.has_pos = false;
                em.reset_angles();
                ++em.st.tool_changes;
            }
            continue;
        }
        if (i == first_ext) {
            if (first && !ctx.tilt_on_done) {
                em.line("G90");
                em.line("M83");
                if (poser.tilted()) {
                    em.line("D5X_TILT ON");
                    ctx.tilt_on_done = true;
                }
            }
            (void) lead_net_e;
            // join the previous piece (or approach the start) and restore the filament
            const PathPoint target = map_item(it.move.from, i);
            if (em.has_pos && em.retracted < 1e-6)
                em.extrude_only(-ctx.retract_length, ctx.retract_speed);
            emit_join(em, poser, opt, target, ctx.travel_feed);
            if (em.retracted > 1e-6) {
                em.extrude_only(em.retracted, ctx.retract_speed);
                em.retracted = 0;
            }
            approach_pending = false;
        }
        if (last && i > last_move && !ctx.finished && (it.kind == RegionItem::Command || it.kind == RegionItem::ToolChange))
            emit_finish(em, poser, opt, ctx);
        switch (it.kind) {
        case RegionItem::Move: {
            const RegionMove &mv = it.move;
            if (approach_pending) {
                // after a tool change: approach the start of this move from above, then do the move
                emit_join(em, poser, opt, map_item(mv.from, i), ctx.travel_feed);
                approach_pending = false;
            }
            const PathPoint B     = map_item(mv.to, i);
            const double    scale = pc.e_scale(mv.from, mv.to);
            const char     *kind  = mv.e > 1e-9 ? "extrude" : (mv.e < -1e-9 ? "wipe" : "travel");
            const double    fo    = (mv.e > 0 && scale > 1.0) ? mv.f / scale : mv.f; // keep the volumetric rate of the Orca plan
            const bool orientation_changes = poser.tilted() && em.has_pos && angle_deg(em.last.n_bed, B.n_bed) > 1e-7;
            if (!orientation_changes) {
                // constant pose: the bed-frame path is the affine image of the Orca move (one G1)
                em.g1(B, mv.e * scale, fo, kind);
            } else {
                // fan layer change: straight in the bed frame, tool axis turned from the old to the new layer,
                // subdivided until the firmware interpolation stays within the tolerances
                const PathPoint A = em.last;
                const Vec3 n0 = A.n_bed, n1 = B.n_bed;
                const double ang = std::acos(std::clamp(n0.dot(n1), -1.0, 1.0));
                const Vec3 ax = n0.cross(n1).norm() > 1e-12 ? Vec3(n0.cross(n1).normalized()) : Vec3::UnitX();
                auto curve = [&](double t) {
                    return std::make_pair(Vec3((1 - t) * A.p_bed + t * B.p_bed), Vec3(axis_angle(ax, t * ang) * n0));
                };
                emit_curve(em, poser, opt, curve, A, mv.e * scale, [](double, double) { return 1.0; }, fo, kind);
            }
            break;
        }
        case RegionItem::ExtrudeOnly:
            em.extrude_only(it.e, it.f);
            break;
        case RegionItem::Command: {
            std::string t = it.text;
            if (t.rfind("PRINT_START", 0) == 0)
                break;
            em.line(t);
            break;
        }
        case RegionItem::Comment:
            if (it.text.rfind(";D5X_LAYER", 0) == 0) {
                ++ctx.global_layer;
                em.cur_layer = ctx.global_layer;
                em.line(";LAYER_CHANGE");
                em.line("; D5X layer " + std::to_string(ctx.global_layer) + " (" + pc.info.kind + " region " +
                        std::to_string(pc.info.region) + ")");
                em.line("SET_PRINT_STATS_INFO CURRENT_LAYER=" + std::to_string(ctx.global_layer));
            } else
                em.line(it.text);
            break;
        case RegionItem::ToolChange: {
            // I3: D5X_PARK_BED before every tool change; afterwards approach the next point from above
            if (em.retracted < 1e-6)
                em.extrude_only(-ctx.retract_length, ctx.retract_speed);
            if (em.has_pos) {
                const PathPoint up = poser.at(em.last.p_bed + std::max(opt.lift, 5.0) * em.last.n_bed, em.last.n_bed);
                em.g1(up, 0, ctx.travel_feed, "toolchange", true);
            }
            em.flush_waypoint();
            em.line("D5X_PARK_BED");
            em.line("T" + std::to_string(it.tool));
            em.tool    = it.tool;
            em.has_pos = false;
            em.reset_feed();
            em.reset_angles();
            approach_pending = true;
            ++em.st.tool_changes;
            break;
        }
        }
    }
    em.flush_waypoint();
    if (last)
        emit_finish(em, poser, opt, ctx);
}

double opt_float(const DynamicPrintConfig &c, const char *key, double def)
{
    const ConfigOption *o = c.option(key);
    if (!o)
        return def;
    if (const auto *v = dynamic_cast<const ConfigOptionFloats *>(o))
        return v->values.empty() ? def : v->values.front();
    if (const auto *v = dynamic_cast<const ConfigOptionFloat *>(o))
        return v->value;
    if (const auto *v = dynamic_cast<const ConfigOptionFloatOrPercent *>(o))
        return v->value;
    return def;
}

void cfg_set(DynamicPrintConfig &c, const std::string &k, const std::string &v)
{
    if (c.def()->get(k) == nullptr)
        return;
    try {
        c.set_deserialize_strict(k, v);
    } catch (const std::exception &) {
        // option with another value type in this Orca version: keep the profile value
    }
}

// Settings of every piece run (all pieces are planar prints in their own frame).
void common_overrides(DynamicPrintConfig &c, bool first, bool last)
{
    cfg_set(c, "enable_arc_fitting", "0");
    cfg_set(c, "exclude_object", "0");
    cfg_set(c, "spiral_mode", "0");
    cfg_set(c, "enable_prime_tower", "0");
    cfg_set(c, "use_relative_e_distances", "1");
    cfg_set(c, "z_offset", "0");
    cfg_set(c, "adaptive_layer_height", "0");
    cfg_set(c, "before_layer_change_gcode", "");
    cfg_set(c, "layer_change_gcode", ";D5X_LAYER {layer_num} {layer_z}");
    if (!first)
        cfg_set(c, "machine_start_gcode", "");
    if (!last)
        cfg_set(c, "machine_end_gcode", "");
}

// Pieces that do not start on the bed: no first-layer treatment, no skirt/brim/raft.
void upper_piece_overrides(DynamicPrintConfig &c, double layer_height)
{
    const std::string h = fmt("%.5f", layer_height);
    cfg_set(c, "layer_height", h);
    cfg_set(c, "initial_layer_print_height", h);
    cfg_set(c, "skirt_loops", "0");
    cfg_set(c, "brim_type", "no_brim");
    cfg_set(c, "raft_layers", "0");
    cfg_set(c, "elefant_foot_compensation", "0");
    cfg_set(c, "draft_shield", "disabled");
    cfg_set(c, "enable_support", "0");
    cfg_set(c, "slow_down_layers", "0");
    // first-layer speeds, widths and temperatures = normal values
    const char *speed_pairs[][2] = {{"initial_layer_speed", "outer_wall_speed"},
                                    {"initial_layer_infill_speed", "sparse_infill_speed"},
                                    {"initial_layer_travel_speed", "travel_speed"}};
    for (auto &p : speed_pairs)
        if (const ConfigOption *o = c.option(p[1]))
            cfg_set(c, p[0], o->serialize());
    if (const ConfigOption *o = c.option("line_width"))
        cfg_set(c, "initial_layer_line_width", o->serialize());
    if (const ConfigOption *o = c.option("nozzle_temperature"))
        cfg_set(c, "nozzle_temperature_initial_layer", o->serialize());
    if (const auto *fan = dynamic_cast<const ConfigOptionInts *>(c.option("close_fan_the_first_x_layers"))) {
        std::string v;
        for (size_t i = 0; i < fan->values.size(); ++i)
            v += (i ? "," : "") + std::string("0");
        if (!v.empty())
            cfg_set(c, "close_fan_the_first_x_layers", v);
    }
}

// Volume centroid of a closed mesh (bed frame).
Vec3 mesh_centroid(const indexed_triangle_set &its)
{
    double V = 0.0;
    Vec3   c = Vec3::Zero();
    for (const auto &f : its.indices) {
        const Vec3 a = its.vertices[f[0]].cast<double>(), b = its.vertices[f[1]].cast<double>(), d = its.vertices[f[2]].cast<double>();
        const double v = a.dot(b.cross(d)) / 6.0;
        V += v;
        c += v * (a + b + d) / 4.0;
    }
    if (std::abs(V) < 1e-12) {
        Vec3 mn = Vec3::Constant(1e30), mx = Vec3::Constant(-1e30);
        for (const auto &p : its.vertices) {
            mn = mn.cwiseMin(p.cast<double>());
            mx = mx.cwiseMax(p.cast<double>());
        }
        return 0.5 * (mn + mx);
    }
    return c / V;
}

nlohmann::json vec_json(const Vec3 &v) { return {std::round(v.x() * 1e6) / 1e6, std::round(v.y() * 1e6) / 1e6, std::round(v.z() * 1e6) / 1e6}; }

} // namespace

// ================================================================================ tilt_slice
TiltSliceResult tilt_slice(const indexed_triangle_set &mesh_bed, const TiltObjectPlan &plan, const TiltSliceOptions &opt, bool tilt_enabled)
{
    TiltSliceResult res;
    const auto      t_start = std::chrono::steady_clock::now();
    nlohmann::json &rep     = res.report;
    rep["generator"]   = "D5XSlicer d5x_tilt_slice (AP8 + AP10 dynamic tilting)";
    rep["i3_version"]  = kI3Version;
    rep["object"]      = {{"id", plan.id}, {"name", plan.name}, {"verdict_i5", plan.verdict}};

    // ---- machine and config
    MachineDesc machine;
    try {
        machine = opt.machine_json.empty() ? MachineDesc() : MachineDesc::load(opt.machine_json);
    } catch (const std::exception &e) {
        res.error = e.what();
        return res;
    }
    const Rtcp rtcp(machine);
    rep["machine"] = {{"source", machine.source}, {"schema_version", machine.schema_version}, {"bed_tilt_max", machine.bed.tilt_max}};
    DynamicPrintConfig base;
    std::string        err;
    if (!load_print_config(opt.settings_json, opt.overrides, base, err)) {
        res.error = err;
        return res;
    }
    const double h_nom = opt_float(base, "layer_height", 0.2);
    const double h_min = std::max(opt_float(base, "min_layer_height", 0.08), 0.05);
    const double h_max = std::min(opt_float(base, "max_layer_height", 0.3), 0.6);
    const double first_h = opt_float(base, "initial_layer_print_height", h_nom);
    EmitContext  ctx_proto;
    ctx_proto.retract_length = opt_float(base, "retraction_length", 0.8);
    ctx_proto.retract_speed  = 60.0 * opt_float(base, "retraction_speed", 35.0);
    ctx_proto.travel_feed    = std::min(60.0 * opt_float(base, "travel_speed", 200.0), opt.join_feed);
    const double mesh_volume = volume(mesh_bed);
    rep["mesh_volume_mm3"]   = mesh_volume;
    double r_part = 0;
    for (const auto &v : mesh_bed.vertices)
        r_part = std::max(r_part, std::hypot(double(v.x()), double(v.y())));

    // ---- twin
    TwinClient  twin(opt.twin_url);
    bool        twin_ok = false;
    std::string twin_version, twin_err;
    if (opt.twin_enabled)
        twin_ok = twin.health(twin_version, twin_err);
    rep["twin"] = {{"enabled", opt.twin_enabled}, {"url", opt.twin_url}, {"available", twin_ok}, {"version", twin_version},
                   {"error", twin_err}, {"collision", opt.twin_collision}, {"step_mm", opt.twin_step}, {"waypoint_spacing_mm", opt.twin_thin}};

    const bool want_tilt = tilt_enabled && plan.regions.size() > 1 && plan.verdict != "support";
    std::string fallback_reason;
    // the analysis (I5) already decided "0 deg with support" (e.g. a red segment, I3 3.4)
    const bool i5_fallback = tilt_enabled && plan.regions.size() > 1 && plan.verdict == "support";
    rep["plan"] = {{"regions", plan.regions.size()}, {"verdict", plan.verdict}, {"verdict_reason", plan.verdict_reason}};
    nlohmann::json warnings = nlohmann::json::array();
    for (size_t k = 1; k < plan.regions.size(); ++k)
        if (plan.regions[k].supports_needed)
            warnings.push_back("I5 region " + std::to_string(plan.regions[k].id) +
                               ": residual overhang (supports_needed); tilted regions are printed without support");
    rep["warnings"] = warnings;

    // ---- AP10: dynamic tilting - limits (I1 + payload table of the twin) and E6 settings
    DynamicSetup dyn_proto;
    {
        TiltLimits &L = dyn_proto.limits;
        if (!opt.machine_json.empty())
            L.apply_machine_json(opt.machine_json);
        // payload = the finished part (conservative: full volume, solid)
        const double density = opt.payload_density > 0 ? opt.payload_density : opt_float(base, "filament_density", 1.24);
        const double mass_kg = mesh_volume * density * 1e-6;
        const Vec3   com     = mesh_centroid(mesh_bed);
        nlohmann::json dj = {{"enabled", opt.dynamic},
                             {"payload", {{"mass_kg", mass_kg}, {"com_bed", vec_json(com)}, {"density_g_cm3", density},
                                          {"note", "finished part, solid (conservative)"}}}};
        if (!opt.tilt_limits_json.empty()) {
            try {
                const PayloadTable tab = PayloadTable::load(opt.tilt_limits_json);
                double rate = 0, acc = 0;
                if (tab.lookup(mass_kg, std::max(0.0, com.z()), std::hypot(com.x(), com.y()), rate, acc)) {
                    dj["payload_table"] = {{"file", opt.tilt_limits_json}, {"tilt_rate_max", rate}, {"tilt_accel_max", acc},
                                           {"twin", tab.meta.value("twin_version", std::string())}};
                    if (rate <= 1e-6) {
                        // the bed motors cannot tilt this payload at all (twin): never tilt (I3 3.4)
                        if (want_tilt)
                            fallback_reason = "payload " + fmt("%.2f", mass_kg) + " kg exceeds the bed motor limit of the twin (" +
                                              opt.tilt_limits_json + ")";
                    } else if (rate < L.bed_rate || acc < L.bed_accel) {
                        L.bed_rate  = std::min(L.bed_rate, rate);
                        L.bed_accel = std::min(L.bed_accel, acc);
                        L.bed_jerk  = std::min(L.bed_jerk, 10.0 * L.bed_accel);
                        L.source += " + payload table of the twin";
                    }
                }
            } catch (const std::exception &e) {
                rep["warnings"].push_back(std::string("tilt limit table not used: ") + e.what());
            }
        }
        DynamicSettings S = DynamicSettings::from_quality(opt.quality);
        if (opt.smooth_time > 0)
            S.smooth_time = opt.smooth_time;
        if (opt.rate_fraction > 0)
            S.rate_fraction = opt.rate_fraction;
        if (opt.max_dev_deg > 0)
            S.max_dev_deg = opt.max_dev_deg;
        dyn_proto.settings = S;
        dj["limits"]       = L.to_json();
        dj["settings"]     = S.to_json();
        rep["dynamic"]     = dj;
    }

    // ================================================================ build the pieces
    std::vector<Piece> pieces;
    if (want_tilt) {
        indexed_triangle_set remaining = mesh_bed;
        Vec3   h_prev = Vec3::Zero(); // origin of the previous region frame (bed frame)
        for (size_t k = 1; k < plan.regions.size() && fallback_reason.empty(); ++k) {
            const Vec3 d_prev = plan.regions[k - 1].build_direction.normalized();
            const Vec3 d_next = plan.regions[k].build_direction.normalized();
            FanFrame  fan;
            std::string msg;
            indexed_triangle_set fan_vol, rest;
            // layer grid of the previous region: offsets along d_prev measured from its origin h_prev
            const double base_off = d_prev.dot(h_prev);
            double c = 0.0;
            if (plan.regions[k].start_z > 0.0) {
                // AP7 band: from z_from on, the layers are perpendicular to d_next -> the transition ends
                // below the overhang that starts at z_from (band_end_offset)
                const double zf = plan.regions[k].start_z;
                std::string  end_rule;
                const double c_delta_v = band_end_offset(remaining, zf, d_prev, d_next, end_rule);
                double       c_delta   = std::isfinite(c_delta_v) ? c_delta_v : std::numeric_limits<double>::max();
                auto snap_down = [&](double cc) {
                    const double z = cc - base_off;
                    const double zs = (k == 1) ? first_h + std::floor((z - first_h) / h_nom + 1e-9) * h_nom
                                               : std::floor(z / h_nom + 1e-9) * h_nom;
                    const double z_min = (k == 1) ? first_h + h_nom : 2.0 * h_nom; // keep at least two layers
                    return zs < z_min - 1e-9 ? std::numeric_limits<double>::quiet_NaN() : base_off + zs;
                };
                if (c_delta == std::numeric_limits<double>::max() ||
                    !build_transition_to(remaining, d_prev, d_next, c_delta, plan.regions[k].hinge_margin, h_nom, h_min, h_max,
                                         opt.fan_max_edge, snap_down, fan, fan_vol, rest, c, msg)) {
                    fallback_reason = "region " + std::to_string(plan.regions[k].id) + " (I5 z_from " + fmt("%.2f", zf) + "): " + msg;
                    break;
                }
                msg += "; " + end_rule;
            } else {
                // AP8 stub: the transition starts at the given layer plane, snapped to the layer grid
                c = plan.regions[k].start_offset;
                const double z_prev = c - base_off;
                const double z_snap = (k == 1) ? first_h + std::max(0.0, std::round((z_prev - first_h) / h_nom)) * h_nom
                                               : std::max(1.0, std::round(z_prev / h_nom)) * h_nom;
                c = base_off + z_snap;
                if (!build_transition(remaining, d_prev, d_next, c, plan.regions[k].hinge_margin, h_nom, h_min, h_max, opt.fan_max_edge,
                                      fan, fan_vol, rest, msg)) {
                    fallback_reason = "region " + std::to_string(plan.regions[k].id) + ": " + msg;
                    break;
                }
            }
            const Vec3 p0 = c * d_prev;
            // piece k-1: the part below plane 0
            {
                Piece pc;
                pc.info.kind      = "rigid";
                pc.info.region    = plan.regions[k - 1].id;
                pc.info.direction = d_prev;
                indexed_triangle_set lower = cut_by_plane(remaining, p0, d_prev, false);
                pc.info.volume_mm3 = volume(lower);
                if (k == 1) {
                    pc.info.rigid = RigidFrame(); // bed frame
                } else {
                    pc.info.rigid.d = d_prev;
                    pc.info.rigid.R = rot_from_n(d_prev).transpose();
                    pc.info.rigid.t = -(pc.info.rigid.R * h_prev); // origin on the end plane of the previous transition
                }
                pc.local        = transformed(lower, pc.info.rigid.R, pc.info.rigid.t);
                if (k > 1) {
                    const BoundingBoxf3 bb = bounding_box(pc.local);
                    const Vec3 shift(-0.5 * (bb.min.x() + bb.max.x()), -0.5 * (bb.min.y() + bb.max.y()), 0.0);
                    pc.local        = transformed(pc.local, Mat3::Identity(), shift);
                    pc.info.rigid.t += shift;
                }
                pc.layer_height = h_nom;
                pc.info.note    = "build direction " + fmt("%.3f", d_prev.x()) + " " + fmt("%.3f", d_prev.y()) + " " + fmt("%.3f", d_prev.z());
                pieces.push_back(std::move(pc));
            }
            // fan piece
            if (volume(fan_vol) > 0.5) {
                Piece pc;
                pc.is_fan          = true;
                pc.info.kind       = "fan";
                pc.info.region     = plan.regions[k].id;
                pc.info.direction  = d_next;
                pc.info.volume_mm3 = volume(fan_vol);
                pc.info.fan        = fan;
                pc.info.note       = msg;
                indexed_triangle_set slab = fan_to_slab(fan_vol, pc.info.fan);
                const BoundingBoxf3  bb   = bounding_box(slab);
                pc.info.fan.offset        = Vec3(-0.5 * (bb.min.x() + bb.max.x()), -0.5 * (bb.min.y() + bb.max.y()), 0.0);
                pc.local                  = transformed(slab, Mat3::Identity(), pc.info.fan.offset);
                pc.layer_height           = pc.info.fan.layer_height_slab();
                pieces.push_back(std::move(pc));
            }
            remaining = rest;
            h_prev    = fan.h;
        }
        if (fallback_reason.empty() && volume(remaining) > 0.5) {
            // last rigid piece (empty when the transition already holds the rest of the part)
            Piece pc;
            const Vec3 d       = plan.regions.back().build_direction.normalized();
            pc.info.kind       = "rigid";
            pc.info.region     = plan.regions.back().id;
            pc.info.direction  = d;
            pc.info.volume_mm3 = volume(remaining);
            pc.info.rigid.d    = d;
            pc.info.rigid.R    = rot_from_n(d).transpose();
            pc.info.rigid.t    = -(pc.info.rigid.R * h_prev);
            pc.local           = transformed(remaining, pc.info.rigid.R, pc.info.rigid.t);
            const BoundingBoxf3 bb = bounding_box(pc.local);
            const Vec3 shift(-0.5 * (bb.min.x() + bb.max.x()), -0.5 * (bb.min.y() + bb.max.y()), 0.0);
            pc.local        = transformed(pc.local, Mat3::Identity(), shift);
            pc.info.rigid.t += shift;
            pc.layer_height = h_nom;
            pc.info.note    = "build direction " + fmt("%.3f", d.x()) + " " + fmt("%.3f", d.y()) + " " + fmt("%.3f", d.z());
            if (bb.min.z() < -0.05)
                pc.info.note += "; WARNING: part below the region start plane (" + fmt("%.3f", bb.min.z()) + " mm)";
            pieces.push_back(std::move(pc));
        }
        // volume check: the pieces must cover the part exactly (no gaps, no double material)
        double vsum = 0;
        for (const auto &pc : pieces)
            vsum += pc.info.volume_mm3;
        rep["partition"] = {{"pieces_volume_mm3", vsum}, {"relative_error", mesh_volume > 0 ? (vsum - mesh_volume) / mesh_volume : 0.0}};
        if (fallback_reason.empty() && mesh_volume > 0 && std::abs(vsum - mesh_volume) / mesh_volume > 1e-3)
            fallback_reason = "partition volume differs from the part by " + fmt("%.3f", 100 * (vsum - mesh_volume) / mesh_volume) + " %";
    }

    // ================================================================ slice the pieces with Orca
    auto slice_pieces = [&](std::vector<Piece> &ps, bool with_support) -> bool {
        int total_layers = 0;
        for (size_t i = 0; i < ps.size(); ++i) {
            Piece &pc = ps[i];
            DynamicPrintConfig cfg = base;
            common_overrides(cfg, i == 0, i + 1 == ps.size());
            if (i > 0)
                upper_piece_overrides(cfg, pc.layer_height);
            if (i == 0 && ps.size() > 1 && !plan.regions.empty() && plan.regions[0].supports_needed)
                cfg_set(cfg, "enable_support", "1"); // residual overhang in the upright region (normal bed support)
            if (with_support) {
                cfg_set(cfg, "enable_support", "1");
                cfg_set(cfg, "support_threshold_angle", std::to_string(int(std::lround(90.0 - opt.overhang_limit)) + 1));
            }
            else if (i == 0 && ps.size() > 1)
                cfg_set(cfg, "enable_support", "0");
            std::string e;
            const std::string g = run_orca(pc.local, cfg, e, "d5x_" + pc.info.kind + std::to_string(pc.info.region));
            if (g.empty()) {
                fallback_reason = "Orca failed on piece " + std::to_string(i) + " (" + pc.info.kind + "): " + e;
                return false;
            }
            pc.prog = parse_region_gcode(g);
            if (!pc.prog.error.empty()) {
                fallback_reason = "piece " + std::to_string(i) + ": " + pc.prog.error;
                return false;
            }
            pc.info.layers      = pc.prog.layers;
            pc.info.extruded_mm = pc.prog.extruded;
            total_layers += pc.prog.layers;
        }
        (void) total_layers;
        return true;
    };

    auto emit_program = [&](const std::vector<Piece> &ps, const Poser &poser, Emitter &em) {
        EmitContext ctx = ctx_proto;
        for (const auto &pc : ps)
            ctx.total_layers += pc.prog.layers;
        for (size_t i = 0; i < ps.size(); ++i)
            emit_piece(em, poser, opt, ps[i], i == 0, i + 1 == ps.size(), ctx);
        return ctx.total_layers;
    };

    auto twin_check = [&](const Emitter &em, nlohmann::json &jr) -> bool {
        if (!opt.twin_enabled || !twin_ok) {
            jr["checked"] = false;
            return false;
        }
        // Pass 1: kinematics (joint, stroke, cone, singularity, build volume limits) for every waypoint,
        //         the twin samples the path between them (step, 1 deg).
        // Pass 2: collision incl. the 2 mm clearance (DT1-F6) for a subset: every forced point (joins,
        //         approach, finish, tool change) and the extreme points (min/max x, y in the bed frame) of
        //         every n-th layer plus the first and last layer of each piece. The twin needs ~0.25 s per
        //         collision sample with clearance, so checking every waypoint would take hours.
        // One request series per tool (the active tool changes the collision geometry).
        bool           ok = true;
        size_t         samples = 0, samples_col = 0, n_col = 0;
        double         secs = 0;
        nlohmann::json fails = nlohmann::json::array();
        auto run = [&](const std::vector<size_t> &idx, bool collision, double step, const char *pass) -> bool {
            size_t k0 = 0;
            while (k0 < idx.size()) {
                size_t k1 = k0;
                while (k1 < idx.size() && em.wp_tool[idx[k1]] == em.wp_tool[idx[k0]])
                    ++k1;
                std::vector<TwinWaypoint> seg;
                for (size_t k = k0; k < k1; ++k)
                    seg.push_back(em.wps[idx[k]]);
                const TwinResult tr = twin.check_path(seg, em.wp_tool[idx[k0]], step, collision);
                if (!tr.available) {
                    jr["error"]   = tr.error;
                    jr["checked"] = false;
                    return false;
                }
                (collision ? samples_col : samples) += tr.samples;
                secs += tr.seconds;
                if (!tr.ok)
                    ok = false;
                for (size_t f = 0; f < tr.failures.size() && fails.size() < 50; ++f) {
                    const TwinFailure &tf = tr.failures[f];
                    const size_t gi = idx[std::min(k0 + tf.index, idx.size() - 1)];
                    fails.push_back({{"pass", pass}, {"waypoint", gi}, {"gcode_line", em.wp_line[gi]}, {"s", tf.s},
                                     {"point_bed", vec_json(tf.p_bed)}, {"codes", tf.codes}, {"detail", tf.detail}});
                }
                k0 = k1;
            }
            return true;
        };
        std::vector<size_t> all(em.wps.size());
        for (size_t i = 0; i < all.size(); ++i)
            all[i] = i;
        if (!run(all, false, opt.twin_step, "kinematics"))
            return false;
        if (opt.twin_collision) {
            // layer extremes
            std::map<int, std::array<size_t, 5>> ext; // layer -> first, min x, max x, min y, max y
            std::map<int, int> layer_first_of_piece;
            for (size_t i = 0; i < em.wps.size(); ++i) {
                auto it = ext.find(em.wp_layer[i]);
                if (it == ext.end()) {
                    ext[em.wp_layer[i]] = {i, i, i, i, i};
                    continue;
                }
                auto &e = it->second;
                const Vec3 &p = em.wps[i].p_bed;
                if (p.x() < em.wps[e[1]].p_bed.x()) e[1] = i;
                if (p.x() > em.wps[e[2]].p_bed.x()) e[2] = i;
                if (p.y() < em.wps[e[3]].p_bed.y()) e[3] = i;
                if (p.y() > em.wps[e[4]].p_bed.y()) e[4] = i;
            }
            std::set<int> chosen_layers;
            int prev_layer = std::numeric_limits<int>::min();
            for (const auto &kv : ext) {
                // first/last layers of a piece are where the angle changes; keep every n-th layer too
                if (kv.first % std::max(1, opt.twin_collision_stride) == 0 || kv.first == ext.begin()->first || kv.first == ext.rbegin()->first ||
                    kv.first != prev_layer + 1)
                    chosen_layers.insert(kv.first);
                prev_layer = kv.first;
            }
            for (const int l : em.piece_first_layers) {
                chosen_layers.insert(l);
                chosen_layers.insert(l - 1);
                chosen_layers.insert(l + 1);
            }
            std::set<size_t> pick;
            for (size_t i = 0; i < em.wps.size(); ++i)
                if (em.wp_forced[i])
                    pick.insert(i);
            for (const int l : chosen_layers) {
                auto it = ext.find(l);
                if (it != ext.end())
                    for (size_t i : it->second)
                        pick.insert(i);
            }
            std::vector<size_t> sub(pick.begin(), pick.end());
            n_col = sub.size();
            if (!run(sub, true, opt.twin_collision_step, "collision"))
                return false;
        }
        jr["checked"]              = true;
        jr["ok"]                   = ok;
        jr["waypoints"]            = em.wps.size();
        jr["samples"]              = samples;
        jr["collision_waypoints"]  = n_col;
        jr["collision_samples"]    = samples_col;
        jr["seconds"]              = secs;
        jr["failures"]             = fails;
        return ok;
    };

    auto stats_json = [](const Stats &s) {
        return nlohmann::json{{"g1_lines", s.g1}, {"subdivided_moves", s.subdivided_moves}, {"extra_points", s.extra_points},
                              {"joins", s.joins}, {"tool_changes", s.tool_changes}, {"filament_mm", s.e_total},
                              {"max_interpolation_error_mm", s.max_dev}, {"max_axis_error_deg", s.max_axis_dev},
                              {"max_angle_step_deg", s.max_angle_step}, {"max_bed_tilt_deg", s.max_bed_tilt},
                              {"max_head_tilt_deg", s.max_head_tilt}, {"bed_limits_ok", s.bed_limits_ok}};
    };

    std::string header_twin;
    std::string header_dyn;
    if (want_tilt && fallback_reason.empty() && !slice_pieces(pieces, false)) {
        // fallback_reason set by slice_pieces
    }
    nlohmann::json candidates = nlohmann::json::array();
    bool accepted = false;
    std::string body;
    Stats       acc_stats;
    std::string acc_csv;
    if (want_tilt && fallback_reason.empty()) {
        double max_tilt = 0;
        for (const auto &pc : pieces)
            max_tilt = std::max(max_tilt, angle_deg(pc.info.direction, Vec3::UnitZ()));
        const double bed_max  = machine.bed.tilt_max - opt.bed_tilt_margin;
        const double head_max = machine.head_tilt_target(r_part);
        std::vector<double> caps = bed_tilt_candidates(max_tilt, bed_max, head_max, opt.candidate_step);
        rep["split"] = {{"max_build_tilt_deg", max_tilt}, {"bed_max_deg", bed_max}, {"head_max_deg", head_max}, {"part_radius_mm", r_part},
                        {"rule", "R1-F9: bed takes the main angle, head the rest"}};
        if (caps.empty())
            fallback_reason = "build tilt " + fmt("%.1f", max_tilt) + " deg exceeds bed " + fmt("%.1f", bed_max) + " + head " +
                              fmt("%.1f", head_max) + " deg";
        for (double cap : caps) {
            Poser   poser(rtcp, cap, true);
            Emitter em(poser, opt);
            em.want_csv = true;
            emit_program(pieces, poser, em);
            DynamicSetup dset          = dyn_proto;
            dset.settings.bed_tilt_max = cap + 1e-6;
            em.finalize(opt.dynamic ? &dset : nullptr);
            nlohmann::json cj = {{"bed_tilt_cap_deg", cap}, {"stats", stats_json(em.st)}};
            if (opt.dynamic) {
                cj["dynamic"] = {{"applied", dset.applied},
                                 {"peaks_smoothed", dset.report.value("peaks_smoothed", nlohmann::json())},
                                 {"max_deviation_deg", dset.report.value("max_deviation_deg", nlohmann::json())},
                                 {"fallback", dset.report.value("fallback", std::string())}};
            }
            bool ok = em.st.bed_limits_ok;
            if (!ok)
                cj["rejected_by"] = "slicer bed limits (3-PRS stroke/strut/tilt)";
            if (ok && opt.force_fallback) {
                ok = false;
                cj["rejected_by"] = "force_fallback (test switch)";
            }
            if (ok) {
                nlohmann::json tj;
                const bool checked_ok = twin_check(em, tj);
                cj["twin"] = tj;
                if (!tj.value("checked", false)) {
                    if (opt.allow_unchecked) {
                        cj["accepted_unchecked"] = true;
                        header_twin = "; D5X twin check: NOT DONE (" + tj.value("error", std::string("twin not available")) +
                                      ") - written with --allow-unchecked, development only, do not print";
                    } else {
                        ok = false;
                        cj["rejected_by"] = "twin not available (I3 3.4: no unchecked tilted poses)";
                    }
                } else if (!checked_ok) {
                    ok = false;
                    cj["rejected_by"] = "twin";
                } else {
                    header_twin = "; D5X twin check: OK, " + std::to_string(tj.value("waypoints", 0)) + " waypoints, " +
                                  std::to_string(tj.value("samples", 0)) + " kinematic samples, " +
                                  std::to_string(tj.value("collision_samples", 0)) + " collision samples (" +
                                  std::to_string(tj.value("collision_waypoints", 0)) + " waypoints)" + (opt.twin_collision ? "" : " - collision OFF") +
                                  ", twin " + twin_version;
                }
            }
            candidates.push_back(cj);
            if (ok) {
                accepted         = true;
                res.bed_tilt_cap = cap;
                if (opt.dynamic) {
                    for (auto it = dset.report.begin(); it != dset.report.end(); ++it)
                        rep["dynamic"][it.key()] = it.value();
                    rep["dynamic"]["applied"] = dset.applied;
                    const nlohmann::json pk  = dset.report.value("peaks_smoothed", nlohmann::json::object());
                    const nlohmann::json st_ = dset.report.value("smooth_time_s", nlohmann::json::object());
                    const nlohmann::json dv  = dset.report.value("max_deviation_deg", nlohmann::json::object());
                    header_dyn = "; D5X dynamic tilting: " + std::string(dset.applied ? "ON" : "OFF (AP8 angles per layer)") +
                                 ", quality " + fmt("%.2f", dset.settings.quality) + ", filter T1 " + fmt("%.2f", st_.value("min", 0.0)) +
                                 ".." + fmt("%.2f", st_.value("max", 0.0)) + " s, bed " + fmt("%.2f", pk.value("bed_tilt_rate_deg_s", 0.0)) +
                                 " deg/s " + fmt("%.1f", pk.value("bed_tilt_accel_deg_s2", 0.0)) + " deg/s2, head " +
                                 fmt("%.2f", pk.value("head_tilt_rate_deg_s", 0.0)) + " deg/s, max axis deviation " +
                                 fmt("%.2f", dv.value("extrusion", 0.0)) + " deg";
                }
                body             = em.out.str();
                acc_stats        = em.st;
                acc_csv          = em.csv.str();
                break;
            }
            // without the twin every candidate would fail the same way
            if (cj.contains("rejected_by") && cj["rejected_by"].get<std::string>().rfind("twin not available", 0) == 0)
                break;
        }
        rep["candidates"] = candidates;
        if (!accepted && fallback_reason.empty())
            fallback_reason = "no bed/head split passed the checks (see candidates)";
    }

    // ================================================================ fallback / flat program
    if (!accepted) {
        res.fallback        = want_tilt || i5_fallback;
        res.fallback_reason = want_tilt ? fallback_reason : (i5_fallback ? plan.verdict_reason : "tilting not requested");
        std::vector<Piece> flat(1);
        flat[0].info.kind       = "rigid";
        flat[0].info.region     = 0;
        flat[0].info.volume_mm3 = mesh_volume;
        flat[0].info.note       = res.fallback ? "fallback 0 deg with support" : "flat (no tilt)";
        flat[0].local           = mesh_bed;
        flat[0].layer_height    = h_nom;
        if (!slice_pieces(flat, res.fallback && opt.supports_enabled)) {
            res.error = fallback_reason;
            rep["error"] = res.error;
            return res;
        }
        Poser   poser(rtcp, 0.0, false);
        Emitter em(poser, opt);
        em.want_csv = true;
        emit_program(flat, poser, em);
        em.finalize(nullptr);
        nlohmann::json tj;
        const bool tw = twin_check(em, tj);
        rep["flat_twin"] = tj;
        if (tj.value("checked", false) && !tw) {
            res.error    = "even the flat program is rejected by the twin";
            rep["error"] = res.error;
            return res;
        }
        header_twin = tj.value("checked", false) ? "; D5X twin check (flat program): OK, " + std::to_string(tj.value("samples", 0)) + " samples"
                                                 : "; D5X twin check (flat program): not done (" + tj.value("error", std::string("twin disabled")) + ")";
        body      = em.out.str();
        acc_stats = em.st;
        acc_csv   = em.csv.str();
        pieces    = std::move(flat);
    }
    res.tilted = accepted;

    // ================================================================ assemble
    std::ostringstream g;
    g << "; generated by D5XSlicer d5x_tilt_slice (AP8 + AP10, OrcaSlicer 2.5.3 pipeline per piece)\n";
    g << "; D5X_I3_VERSION " << kI3Version << "\n";
    g << "; X Y Z = nozzle tip (TCP) in machine WORLD coordinates (RTCP of the 3-PRS bed applied by the slicer),\n";
    g << "; A B = bed angles (A about X, then B about Y, deg), P Q = head tilt / azimuth (deg), F = speed relative to the bed\n";
    g << "; machine description: " << machine.source << " (schema " << machine.schema_version << ")\n";
    if (res.tilted) {
        g << "; D5X tilt: ON, bed takes up to " << fmt("%.2f", res.bed_tilt_cap) << " deg, head the rest (R1-F9)\n";
        for (const auto &pc : pieces)
            g << "; D5X piece " << pc.info.kind << " region " << pc.info.region << ": " << pc.info.layers << " layers, "
              << fmt("%.1f", pc.info.volume_mm3) << " mm3, " << pc.info.note << "\n";
    } else {
        g << "; D5X tilt: OFF" << (res.fallback ? " (FALLBACK to 0 deg with support: " + res.fallback_reason + ")" : "") << "\n";
    }
    g << header_twin << "\n";
    if (!header_dyn.empty())
        g << header_dyn << "\n";
    g << "; D5X max bed tilt " << fmt("%.3f", acc_stats.max_bed_tilt) << " deg, max head tilt " << fmt("%.3f", acc_stats.max_head_tilt)
      << " deg, max interpolation error " << fmt("%.4f", acc_stats.max_dev) << " mm\n";
    g << body;
    res.gcode    = g.str();
    res.path_csv = "line,piece,kind,x_bed,y_bed,z_bed,nx_bed,ny_bed,nz_bed,a,b,x_world,y_world,z_world,P,Q,e,f,"
                   "t_nominal,a_target,b_target,P_target,Q_target,nx_target,ny_target,nz_target,dev_deg,feed_scale\n" +
                   acc_csv;
    res.pieces.clear();
    nlohmann::json pj = nlohmann::json::array();
    for (const auto &pc : pieces) {
        res.pieces.push_back(pc.info);
        nlohmann::json p = {{"kind", pc.info.kind}, {"region", pc.info.region}, {"direction", vec_json(pc.info.direction)},
                            {"volume_mm3", pc.info.volume_mm3}, {"layers", pc.info.layers}, {"filament_mm_orca", pc.info.extruded_mm},
                            {"note", pc.info.note}, {"dropped_commands", pc.prog.dropped.size()}};
        if (pc.is_fan) {
            const FanFrame &f = pc.info.fan;
            p["fan"] = {{"hinge_point", vec_json(f.h)}, {"hinge_direction", vec_json(f.e_l)}, {"angle_deg", f.delta / kDeg},
                        {"layers", f.layers}, {"r_min", f.r_min}, {"r_max", f.r_max}, {"thickness_min", f.thickness(f.r_min)},
                        {"thickness_max", f.thickness(f.r_max)}, {"slab_layer_height", f.layer_height_slab()}};
        }
        pj.push_back(p);
    }
    rep["pieces"]   = pj;
    rep["result"]   = {{"tilted", res.tilted}, {"fallback", res.fallback}, {"fallback_reason", res.fallback_reason},
                       {"bed_tilt_cap_deg", res.bed_tilt_cap}, {"stats", stats_json(acc_stats)}};
    rep["seconds"]  = std::chrono::duration<double>(std::chrono::steady_clock::now() - t_start).count();
    res.ok          = true;
    return res;
}

} // namespace D5X
} // namespace Slic3r
