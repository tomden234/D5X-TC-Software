// D5XSlicer (D5X-TC) - machine kinematics for the slicer: 3-PRS bed, RTCP and tilt split (AP8).
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
//
// Interface I3 v0.1 (00_Gemeinsam/SCHNITTSTELLE_I3.md): the slicer writes machine poses.
//   X Y Z  nozzle tip (TCP) in the machine WORLD frame (RTCP of the 3-PRS bed already applied)
//   A B    bed angles in degrees: bed normal n = Ry(B) Rx(A) ez (A about X first, then B about Y)
//   P Q    head tilt: angle of the tool axis to world z (P >= 0) and its azimuth (Q, 0 = +X, CCW)
// Reference implementation: the Python digital twin d5x_twin (DT1/DT2), classes Bed3PRS and
// Kinematics. The bed rotation is R = Rmin(n) Rz(yaw) with Rmin the minimal rotation from ez to the
// bed normal and yaw the parasitic yaw of the mechanism; the bed origin p moves sideways by up to
// 28 mm (parasitic shift). The 3-PRS constraints are solved in closed form (same equations as the
// twin, closed-form solution as in the AP9 firmware kin_d5x.c).
#pragma once

#include <array>
#include <string>
#include <utility>
#include <vector>

#include <Eigen/Dense>

namespace Slic3r {
namespace D5X {

using Vec3 = Eigen::Vector3d;
using Mat3 = Eigen::Matrix3d;

constexpr double kPi  = 3.14159265358979323846;
constexpr double kDeg = kPi / 180.0;

// ---------------------------------------------------------------- rotation helpers (twin: transforms.py)
Mat3 rot_x(double deg);
Mat3 rot_y(double deg);
Mat3 rot_z(double deg);
// Rotation about a unit axis by an angle in radians (Rodrigues).
Mat3 axis_angle(const Vec3 &axis, double rad);
// Minimal rotation that maps ez onto the unit vector n (twin rot_from_z with yaw 0).
Mat3 rot_from_n(const Vec3 &n);
// Lean +z by tilt_deg towards the horizontal direction az_deg (twin rot_tilt).
Mat3 rot_tilt(double az_deg, double tilt_deg);
// Bed normal for bed angles a (about X) then b (about Y): n = Ry(b) Rx(a) ez.
Vec3 bed_normal(double a_deg, double b_deg);
// Inverse of bed_normal: n = (cos a sin b, -sin a, cos a cos b).
std::pair<double, double> normal_to_ab(const Vec3 &n);
// Azimuth (0..360) and tilt (deg) of a direction.
std::pair<double, double> normal_to_az_tilt(const Vec3 &n);
// Head angles P (tilt to world z) and Q (azimuth, 0..360; 0 when P is ~0) of a world tool axis.
std::pair<double, double> axis_to_pq(const Vec3 &n_world);
Vec3 pq_to_axis(double P_deg, double Q_deg);

// ---------------------------------------------------------------- machine description (I1 subset)
struct BedGeometry
{
    std::array<double, 3> tower_angles{{210.0, 330.0, 90.0}}; // legs A, B, C (deg)
    double star_r    = 270.0;  // star joint radius
    double star_z    = -20.0;  // star joint height below the print surface
    double pivot_r   = 262.0;  // slider pivot radius
    double strut_len = 90.0;
    double tilt_max  = 30.0;
    std::array<double, 2> stroke{{-120.0, 150.2}};
    std::array<double, 2> lean{{-31.5, 17.5}};
    double print_r   = 210.0;
    bool   fixed     = false; // I1 bed.kinematics = "fixed": only the flat pose (0, 0) exists
};

struct MachineDesc
{
    BedGeometry bed;
    double      volume_r = 210.0;
    double      volume_h = 500.0;
    // design target head tilt over the bed radius (I1 hexapod.target_head_tilt): (r_max, tilt)
    std::vector<std::pair<double, double>> target_head_tilt{{1.0, 35.0}, {90.0, 30.0}, {175.0, 20.0}, {1e9, 0.0}};
    std::string source = "built-in v12 defaults";
    std::string schema_version;

    // Reads the I1 machine description d5x_machine.json (throws std::runtime_error on errors).
    static MachineDesc load(const std::string &path);
    // Design target head tilt at bed radius r (first band strict '<', the others '<=', like the twin).
    double head_tilt_target(double r) const;
};

// ---------------------------------------------------------------- 3-PRS bed
enum BedReason : unsigned {
    BedStrutReach = 1u << 0, // strut cannot reach the star joint
    BedTilt       = 1u << 1, // tilt above the limit
    BedStroke     = 1u << 2, // slider outside the stroke
    BedLean       = 1u << 3, // strut lean outside the limits
};

struct BedPose
{
    bool   ok      = false;
    unsigned reasons = 0;
    Mat3   R       = Mat3::Identity(); // bed frame -> world rotation
    Vec3   p       = Vec3::Zero();     // bed origin in world
    double a = 0, b = 0;               // requested angles (deg)
    double tilt = 0, az = 0, yaw = 0;  // deg; yaw = parasitic yaw
    std::array<double, 3> slider{{0, 0, 0}}; // pivot height relative to the flat bed
    std::array<double, 3> lean{{0, 0, 0}};   // strut lean (deg)
};

class Bed3PRS
{
public:
    explicit Bed3PRS(const BedGeometry &g);
    BedPose pose(double a_deg, double b_deg, double heave = 0.0) const;
    const BedGeometry &geometry() const { return m_g; }

private:
    BedPose solve(double a_deg, double b_deg, double heave) const;
    BedGeometry m_g;
    std::array<Vec3, 3> m_u, m_t;
    std::array<double, 3> m_lam{};
    Eigen::Matrix2d m_Minv;
    std::array<double, 3> m_pivot_flat{{0, 0, 0}};
};

// ---------------------------------------------------------------- RTCP
struct MachinePose
{
    Vec3   tcp_world  = Vec3::Zero();
    Vec3   axis_world = Vec3::UnitZ();
    double A = 0, B = 0, P = 0, Q = 0;
    BedPose bed;
};

class Rtcp
{
public:
    explicit Rtcp(const MachineDesc &m);
    const MachineDesc &machine() const { return m_m; }
    const Bed3PRS &bed() const { return m_bed; }

    Vec3 bed_to_world(const Vec3 &p_bed, double a, double b) const;
    Vec3 world_to_bed(const Vec3 &p_world, double a, double b) const;
    // Full machine pose for a bed-frame point and tool axis (bed frame, pointing from the nozzle up).
    MachinePose pose(const Vec3 &p_bed, const Vec3 &axis_bed, double a, double b) const;
    MachinePose pose(const Vec3 &p_bed, const Vec3 &axis_bed, const BedPose &bed) const;

private:
    MachineDesc m_m;
    Bed3PRS     m_bed;
};

// ---------------------------------------------------------------- tilt split (R1-F9)
// The build direction d (bed frame, unit vector, = tool axis) should point straight up in the
// world. R1-F9: the bed takes the main angle, the head (effector) the rest. split_tilt() tilts the
// bed by bed_tilt (deg, 0 .. angle(d, ez)) along the minimal rotation that brings d towards ez, so
// the world tool axis keeps the remaining tilt (head tilt P) in the vertical plane of d. The
// parasitic yaw is fed back (fixed-point iteration) so that the residual stays in that plane.
struct TiltSplit
{
    double a = 0, b = 0;          // bed angles
    double bed_tilt = 0;          // achieved bed tilt (deg)
    double total_tilt = 0;        // angle(d, ez) in the bed frame
    double P = 0, Q = 0;          // head angles
    Vec3   axis_world = Vec3::UnitZ();
    BedPose bed;
};

TiltSplit split_tilt(const Rtcp &rtcp, const Vec3 &d_bed, double bed_tilt_deg);

// Candidate bed tilts for a build direction, preferred first (R1-F9: bed first).
// bed_max: allowed bed tilt (I1 bed.tilt_max minus margin); head_max: allowed head tilt at the
// position; step: grid in degrees. Returns an empty list when no split can reach the direction.
std::vector<double> bed_tilt_candidates(double total_tilt, double bed_max, double head_max, double step = 5.0);

} // namespace D5X
} // namespace Slic3r
