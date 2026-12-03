// D5XSlicer (D5X-TC) - printer hub (AP2): client of the digital twin service (d5x-twin serve).
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
#include "TwinClient.hpp"

#include <algorithm>

namespace Slic3r {
namespace D5X {
namespace hub {

using nlohmann::json;

bool TwinVerdict::has(const std::string &code) const
{
    return std::any_of(reasons.begin(), reasons.end(), [&code](const TwinReason &r) { return r.code == code; });
}

std::vector<std::string> TwinVerdict::codes() const
{
    std::vector<std::string> out;
    for (const auto &r : reasons)
        if (std::find(out.begin(), out.end(), r.code) == out.end())
            out.push_back(r.code);
    return out;
}

TwinClient::TwinClient(std::shared_ptr<IHttp> http, std::string base_url, std::chrono::milliseconds timeout)
    : m_http(std::move(http)), m_base(std::move(base_url)), m_timeout(timeout)
{
    while (!m_base.empty() && m_base.back() == '/')
        m_base.pop_back();
}

Result<json> TwinClient::health() const
{
    HttpRequest r;
    r.url     = join_url(m_base, "/health");
    r.timeout = std::chrono::seconds(5);
    auto resp = m_http->perform(r);
    if (!resp.ok)
        return Result<json>::failure_from(resp);
    try {
        return Result<json>::success(json::parse(resp.value.body));
    } catch (const std::exception &e) {
        return Result<json>::failure(ErrorKind::protocol, std::string("twin answer is not JSON: ") + e.what());
    }
}

TwinVerdict TwinClient::parse_reachable(const json &j)
{
    TwinVerdict v;
    v.answered = true;
    v.ok       = j.value("ok", false);
    if (j.contains("reasons") && j["reasons"].is_array())
        for (const auto &r : j["reasons"]) {
            TwinReason tr;
            tr.code   = r.value("code", "");
            tr.text   = r.value("text", "");
            tr.detail = r.value("detail", "");
            v.reasons.push_back(std::move(tr));
        }
    if (j.contains("metrics") && j["metrics"].is_object()) {
        const json &m = j["metrics"];
        if (m.contains("min_distance") && m["min_distance"].is_number())
            v.min_distance = m["min_distance"].get<double>();
        if (m.contains("collision_pairs") && m["collision_pairs"].is_array())
            for (const auto &p : m["collision_pairs"]) {
                TwinContact c;
                c.a    = p.value("a", "");
                c.b    = p.value("b", "");
                c.kind = p.value("kind", "");
                if (p.contains("point") && p["point"].is_array() && p["point"].size() == 3) {
                    for (size_t i = 0; i < 3; ++i)
                        c.point[i] = p["point"][i].get<double>();
                    c.has_point = true;
                }
                v.contacts.push_back(std::move(c));
            }
    }
    if (j.contains("state") && j["state"].is_object() && j["state"].contains("tcp_world") && j["state"]["tcp_world"].is_array() &&
        j["state"]["tcp_world"].size() == 3)
        for (size_t i = 0; i < 3; ++i)
            v.tcp_world[i] = j["state"]["tcp_world"][i].get<double>();
    // Reachable without reasons but "ok": false would be inconsistent; trust "ok".
    return v;
}

TwinVerdict TwinClient::reachable(const TwinQuery &q) const
{
    json body;
    body["point_bed"]  = {q.point_bed[0], q.point_bed[1], q.point_bed[2]};
    body["normal_bed"] = {q.normal_bed[0], q.normal_bed[1], q.normal_bed[2]};
    body["bed_angles"] = {q.bed_angles[0], q.bed_angles[1]};
    body["tool"]       = q.tool;
    body["collision"]  = q.collision;

    HttpRequest r;
    r.method       = "POST";
    r.url          = join_url(m_base, "/reachable");
    r.body         = body.dump();
    r.content_type = "application/json";
    r.timeout      = m_timeout; // the first collision query loads the CAD geometry (~10 s)
    auto resp      = m_http->perform(r);
    if (!resp.ok) {
        TwinVerdict v;
        v.error_kind = resp.kind;
        v.error      = resp.message;
        return v;
    }
    try {
        return parse_reachable(json::parse(resp.value.body));
    } catch (const std::exception &e) {
        TwinVerdict v;
        v.error_kind = ErrorKind::protocol;
        v.error      = std::string("twin answer is not JSON: ") + e.what();
        return v;
    }
}

} // namespace hub
} // namespace D5X
} // namespace Slic3r
