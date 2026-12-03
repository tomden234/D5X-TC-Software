// D5XSlicer (D5X-TC) - printer hub (AP2): client of the digital twin service (d5x-twin serve).
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
//
// Every anteach target and every motion segment is checked with POST /reachable (collision: true)
// before anything is sent to the printer (B13, KONTEXT rule 7). The service binds to 127.0.0.1
// (DT1/DT2); default address http://127.0.0.1:8765.
#pragma once

#include "HttpTransport.hpp"

#include <nlohmann/json.hpp>

#include <array>
#include <memory>
#include <string>
#include <vector>

namespace Slic3r {
namespace D5X {
namespace hub {

using Vec3 = std::array<double, 3>;

struct TwinQuery
{
    Vec3                  point_bed{0, 0, 0};  // bed coordinates; with the bed parked flat (A=B=0, heave 0) = world
    Vec3                  normal_bed{0, 0, 1}; // tool axis (head 0 deg)
    std::array<double, 2> bed_angles{0, 0};
    int                   tool{3};
    bool                  collision{true};
};

struct TwinReason
{
    std::string code; // build_volume, collision, arm_reach, ... (twin reach.REASONS, AP9 uses the same codes)
    std::string text;
    std::string detail;
};

struct TwinContact
{
    std::string a, b; // body names, e.g. "head" / "static"
    std::string kind; // "collision" or "clearance"
    Vec3        point{0, 0, 0};
    bool        has_point{false};
};

struct TwinVerdict
{
    bool                     answered{false}; // the service answered (else `error`)
    bool                     ok{false};       // twin says reachable and collision free
    std::vector<TwinReason>  reasons;
    std::vector<TwinContact> contacts;
    double                   min_distance{std::nan("")};
    Vec3                     tcp_world{0, 0, 0};
    ErrorKind                error_kind{ErrorKind::none};
    std::string              error;

    bool                     has(const std::string &code) const;
    std::vector<std::string> codes() const;
};

class TwinClient
{
public:
    explicit TwinClient(std::shared_ptr<IHttp> http, std::string base_url = "http://127.0.0.1:8765",
                        std::chrono::milliseconds timeout = std::chrono::seconds(90));

    const std::string &base_url() const { return m_base; }

    // GET /health -> {"ok", "version", "machine", "cad_revision"}
    Result<nlohmann::json> health() const;
    // POST /reachable
    TwinVerdict reachable(const TwinQuery &q) const;

    static TwinVerdict parse_reachable(const nlohmann::json &j);

private:
    std::shared_ptr<IHttp>    m_http;
    std::string               m_base;
    std::chrono::milliseconds m_timeout;
};

} // namespace hub
} // namespace D5X
} // namespace Slic3r
