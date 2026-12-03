// D5XSlicer (D5X-TC) - 5-axis module: automatic orientation (normal and 5-axis, E9).
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
//
// Normal: least support (critical overhang area), low height, enough contact with the plate.
// 5 axes: least residual overhang after the tilt proposal, few and small tilts, low height, contact.
// The result is a rotation; the caller applies it (GUI: with an Orca undo snapshot) and can undo it.
#pragma once

#include "Machine.hpp"
#include "TiltPlanner.hpp"

#include <vector>

namespace Slic3r {
namespace D5X {
namespace FiveAxis {

enum class OrientMode { Normal, FiveAxis };
const char *to_string(OrientMode m);

struct OrientSettings
{
    double threshold_deg   = 45.0;
    int    directions      = 240;  // candidate "up" directions on a Fibonacci sphere (+ the 6 axes + current)
    int    five_axis_top_k = 16;   // candidates that get a full tilt plan in 5-axis mode
    double w_height        = 0.10; // weight of height / bounding-box diagonal
    double w_contact       = 0.20; // penalty if the plate contact is below 2 % of the surface
    double w_tilt          = 0.20; // 5 axes: weight of the mean tilt (normalised to 90 deg)
    double w_changes       = 0.02; // 5 axes: per tilt change
    bool   tilt_enabled    = true;
    double quality         = 0.0;  // planner quality for the 5-axis evaluation (coarse = fast)
};

struct OrientCandidate
{
    Mat3d  R             = Mat3d::Identity(); // rotation applied to the current part (about its centre)
    Vec3d  up            = Vec3d::UnitZ();    // direction of the current part that becomes +z
    double score         = 0.0;
    double overhang_area = 0.0; // critical area for the vertical build direction, mm^2
    double residual_area = 0.0; // 5 axes: after the tilt proposal; normal: = overhang_area
    double height        = 0.0;
    double contact_area  = 0.0;
    double mean_tilt     = 0.0; // 5 axes: height-weighted mean tilt of the build direction
    int    tilt_changes  = 0;
};

struct OrientResult
{
    OrientMode      mode = OrientMode::Normal;
    OrientCandidate current;   // score of the orientation as it is
    OrientCandidate best;
    bool            improved = false; // best is better than current
    int             evaluated = 0;
};

OrientResult auto_orient(const Mesh &mesh_bed, OrientMode mode, const OrientSettings &s, const MachineLimits &limits);

// Rotates the part about the centre of its bounding box and puts it back on the plate at the same x/y.
Mesh apply_orientation(const Mesh &mesh_bed, const Mat3d &R);

} // namespace FiveAxis
} // namespace D5X
} // namespace Slic3r
