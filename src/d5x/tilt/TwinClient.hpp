// D5XSlicer (D5X-TC) - client of the digital twin service (d5x-twin serve, 127.0.0.1:8765) (AP8).
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
//
// The slicer never writes poses that the twin reports as unreachable or colliding (I3 section 3.4).
// Paths are checked in batches with POST /reachable_path (points and tool axes in BED coordinates,
// bed angles a/b per waypoint; the twin applies its own RTCP, independent of the slicer's).
#pragma once

#include <string>
#include <vector>

#include "d5x/kinematics/D5XKinematics.hpp"

namespace Slic3r {
namespace D5X {

struct TwinWaypoint
{
    Vec3   p_bed  = Vec3::Zero();
    Vec3   n_bed  = Vec3::UnitZ(); // tool axis, bed frame
    double a = 0, b = 0;           // bed angles
};

struct TwinFailure
{
    size_t                   index = 0;  // waypoint index (start of the failing segment)
    double                   s     = 0;  // position along the segment
    Vec3                     p_bed = Vec3::Zero();
    std::vector<std::string> codes;      // twin reason codes (build_volume, bed_stroke, collision, ...)
    std::string              detail;
};

struct TwinResult
{
    bool                     available = false; // service answered
    bool                     ok        = false;
    size_t                   samples   = 0;
    double                   seconds   = 0;
    std::vector<TwinFailure> failures;
    std::string              error;
};

class TwinClient
{
public:
    explicit TwinClient(std::string base_url = "http://127.0.0.1:8765", double timeout_s = 900.0);
    // GET /health; fills version on success.
    bool health(std::string &version, std::string &error) const;
    // POST /reachable_path in chunks (consecutive chunks share their boundary waypoint).
    TwinResult check_path(const std::vector<TwinWaypoint> &path, int tool, double step_mm, bool collision,
                          size_t chunk = 1500, bool stop_at_first = false) const;
    const std::string &url() const { return m_url; }

private:
    bool post(const std::string &path, const std::string &body, std::string &response, std::string &error) const;
    bool get(const std::string &path, std::string &response, std::string &error) const;
    std::string m_url;
    double      m_timeout;
};

} // namespace D5X
} // namespace Slic3r
