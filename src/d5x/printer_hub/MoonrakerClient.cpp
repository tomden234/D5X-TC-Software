// D5XSlicer (DTC) - printer hub (AP2): Moonraker REST client and status model.
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
#include "MoonrakerClient.hpp"

#include <algorithm>
#include <cmath>

namespace Slic3r {
namespace D5X {
namespace hub {

using nlohmann::json;

std::vector<std::string> ObjectNames::subscription() const
{
    std::vector<std::string> out{"webhooks", "print_stats", "virtual_sdcard", "display_status", "toolhead",
                                 "d5x_kinematics", "save_variables", bed_inner, bed_outer, chamber};
    for (const auto &t : tools)
        out.push_back(t);
    out.erase(std::remove_if(out.begin(), out.end(), [](const std::string &s) { return s.empty(); }), out.end());
    std::vector<std::string> unique;
    for (const auto &s : out)
        if (std::find(unique.begin(), unique.end(), s) == unique.end())
            unique.push_back(s);
    return unique;
}

double PrinterStatus::max_heater_target() const
{
    double m = 0.0;
    auto   take = [&m](const HeaterState &h) {
        if (h.present && std::isfinite(h.target))
            m = std::max(m, h.target);
    };
    take(bed_inner);
    take(bed_outer);
    take(chamber);
    for (const auto &t : tools)
        take(t);
    return m;
}

bool PrinterStatus::homed_xyz() const
{
    return homed_axes.find('x') != std::string::npos && homed_axes.find('y') != std::string::npos &&
           homed_axes.find('z') != std::string::npos;
}

// ------------------------------------------------------------------------------------------------
MoonrakerClient::MoonrakerClient(std::shared_ptr<IHttp> http, Endpoint endpoint, Timeouts timeouts)
    : m_http(std::move(http)), m_endpoint(std::move(endpoint)), m_timeouts(timeouts)
{
    while (!m_endpoint.base_url.empty() && m_endpoint.base_url.back() == '/')
        m_endpoint.base_url.pop_back();
    if (!m_endpoint.base_url.empty() && m_endpoint.base_url.find("://") == std::string::npos)
        m_endpoint.base_url = "http://" + m_endpoint.base_url;
}

HttpRequest MoonrakerClient::make_request(const std::string &method, const std::string &path) const
{
    HttpRequest r;
    r.method          = method;
    r.url             = join_url(m_endpoint.base_url, path);
    r.connect_timeout = m_timeouts.connect;
    r.timeout         = m_timeouts.request;
    if (!m_endpoint.api_key.empty())
        r.headers.emplace_back("X-Api-Key", m_endpoint.api_key);
    return r;
}

static Result<json> unwrap_result(const Result<HttpResponse> &resp)
{
    if (!resp.ok)
        return Result<json>::failure_from(resp);
    try {
        json j = json::parse(resp.value.body);
        if (j.is_object() && j.contains("result"))
            return Result<json>::success(j["result"]);
        if (j.is_object() && j.contains("error"))
            return Result<json>::failure(ErrorKind::protocol, error_message_from_body(resp.value.body), resp.value.status);
        return Result<json>::failure(ErrorKind::protocol, "answer has no \"result\" (not Moonraker?)", resp.value.status);
    } catch (const std::exception &e) {
        return Result<json>::failure(ErrorKind::protocol, std::string("answer is not JSON: ") + e.what(), resp.value.status);
    }
}

Result<json> MoonrakerClient::get_result(const std::string &path) const
{
    if (m_endpoint.base_url.empty())
        return Result<json>::failure(ErrorKind::bad_url, "no printer address");
    return unwrap_result(m_http->perform(make_request("GET", path)));
}

Result<json> MoonrakerClient::post_result(const std::string &path, const json &body, std::chrono::milliseconds timeout) const
{
    if (m_endpoint.base_url.empty())
        return Result<json>::failure(ErrorKind::bad_url, "no printer address");
    HttpRequest r  = make_request("POST", path);
    r.body         = body.dump();
    r.content_type = "application/json";
    r.timeout      = timeout;
    return unwrap_result(m_http->perform(r));
}

Result<json> MoonrakerClient::server_info() const { return get_result("/server/info"); }
Result<json> MoonrakerClient::printer_info() const { return get_result("/printer/info"); }

Result<std::vector<std::string>> MoonrakerClient::objects_list() const
{
    auto r = get_result("/printer/objects/list");
    if (!r.ok)
        return Result<std::vector<std::string>>::failure_from(r);
    std::vector<std::string> names;
    if (r.value.contains("objects") && r.value["objects"].is_array())
        for (const auto &n : r.value["objects"])
            if (n.is_string())
                names.push_back(n.get<std::string>());
    return Result<std::vector<std::string>>::success(std::move(names));
}

Result<json> MoonrakerClient::query(const std::vector<std::string> &objects) const
{
    json body;
    body["objects"] = json::object();
    for (const auto &o : objects)
        body["objects"][o] = nullptr;
    return post_result("/printer/objects/query", body, m_timeouts.request);
}

Result<Empty> MoonrakerClient::gcode(const std::string &script) const
{
    json body;
    body["script"] = script;
    auto r         = post_result("/printer/gcode/script", body, m_timeouts.gcode);
    if (!r.ok)
        return Result<Empty>::failure_from(r);
    return Result<Empty>::success({});
}

std::vector<Webcam> MoonrakerClient::parse_webcams(const json &result)
{
    std::vector<Webcam> out;
    if (!result.is_object() || !result.contains("webcams") || !result["webcams"].is_array())
        return out;
    for (const auto &w : result["webcams"]) {
        if (!w.is_object())
            continue;
        Webcam c;
        auto   str = [&w](const char *k) { return w.contains(k) && w[k].is_string() ? w[k].get<std::string>() : std::string(); };
        c.name         = str("name");
        c.location     = str("location");
        c.service      = str("service");
        c.stream_url   = str("stream_url");
        c.snapshot_url = str("snapshot_url");
        if (w.contains("enabled") && w["enabled"].is_boolean())
            c.enabled = w["enabled"].get<bool>();
        if (w.contains("flip_horizontal") && w["flip_horizontal"].is_boolean())
            c.flip_horizontal = w["flip_horizontal"].get<bool>();
        if (w.contains("flip_vertical") && w["flip_vertical"].is_boolean())
            c.flip_vertical = w["flip_vertical"].get<bool>();
        if (w.contains("rotation") && w["rotation"].is_number())
            c.rotation = w["rotation"].get<int>();
        out.push_back(std::move(c));
    }
    return out;
}

Result<std::vector<Webcam>> MoonrakerClient::webcams() const
{
    auto r = get_result("/server/webcams/list");
    if (!r.ok)
        return Result<std::vector<Webcam>>::failure_from(r);
    return Result<std::vector<Webcam>>::success(parse_webcams(r.value));
}

Result<Empty> MoonrakerClient::print_start(const std::string &filename) const
{
    json body;
    body["filename"] = filename;
    auto r           = post_result("/printer/print/start", body, m_timeouts.request);
    return r.ok ? Result<Empty>::success({}) : Result<Empty>::failure_from(r);
}

Result<Empty> MoonrakerClient::print_pause() const
{
    auto r = post_result("/printer/print/pause", json::object(), m_timeouts.request);
    return r.ok ? Result<Empty>::success({}) : Result<Empty>::failure_from(r);
}

Result<Empty> MoonrakerClient::print_resume() const
{
    auto r = post_result("/printer/print/resume", json::object(), m_timeouts.request);
    return r.ok ? Result<Empty>::success({}) : Result<Empty>::failure_from(r);
}

Result<Empty> MoonrakerClient::print_cancel() const
{
    auto r = post_result("/printer/print/cancel", json::object(), m_timeouts.request);
    return r.ok ? Result<Empty>::success({}) : Result<Empty>::failure_from(r);
}

std::string MoonrakerClient::resolve_url(const std::string &u) const
{
    if (u.empty())
        return u;
    if (u.rfind("http://", 0) == 0 || u.rfind("https://", 0) == 0)
        return u;
    const std::string origin = url_origin(m_endpoint.base_url);
    if (origin.empty())
        return u;
    return join_url(origin, u[0] == '/' ? u : "/" + u);
}

// ------------------------------------------------------------------------------------------------
StatusModel::StatusModel(ObjectNames names) : m_names(std::move(names)) {}

void StatusModel::clear()
{
    m_raw = json::object();
    m_klippy_override.clear();
    m_klippy_message.clear();
    m_status = PrinterStatus();
}

void StatusModel::apply(const json &status, double eventtime)
{
    if (status.is_object()) {
        for (auto it = status.begin(); it != status.end(); ++it) {
            if (!it.value().is_object())
                continue;
            json &obj = m_raw[it.key()];
            if (!obj.is_object())
                obj = json::object();
            for (auto f = it.value().begin(); f != it.value().end(); ++f)
                obj[f.key()] = f.value();
        }
        // A fresh webhooks state replaces a state set from notify_klippy_*.
        if (status.contains("webhooks"))
            m_klippy_override.clear();
    }
    if (eventtime > 0)
        m_status.eventtime = eventtime;
    derive();
}

void StatusModel::set_klippy_state(const std::string &state, const std::string &message)
{
    m_klippy_override = state;
    m_klippy_message  = message;
    derive();
}

static double num(const json &obj, const char *key, double def = std::nan(""))
{
    if (obj.is_object() && obj.contains(key) && obj[key].is_number())
        return obj[key].get<double>();
    return def;
}

static std::string str(const json &obj, const char *key)
{
    if (obj.is_object() && obj.contains(key) && obj[key].is_string())
        return obj[key].get<std::string>();
    return {};
}

static bool boolean(const json &obj, const char *key, bool def = false)
{
    if (obj.is_object() && obj.contains(key)) {
        if (obj[key].is_boolean())
            return obj[key].get<bool>();
        if (obj[key].is_number())
            return obj[key].get<double>() != 0.0;
    }
    return def;
}

void StatusModel::derive()
{
    PrinterStatus s;
    s.eventtime = m_status.eventtime;
    const json empty = json::object();
    auto       get   = [this, &empty](const std::string &name) -> const json & {
        auto it = m_raw.find(name);
        return it == m_raw.end() ? empty : *it;
    };

    const json &wh  = get("webhooks");
    s.klippy_state  = m_klippy_override.empty() ? str(wh, "state") : m_klippy_override;
    s.state_message = m_klippy_override.empty() ? str(wh, "state_message") : m_klippy_message;

    const json &ps   = get("print_stats");
    s.print_state    = str(ps, "state");
    s.filename       = str(ps, "filename");
    s.print_duration = num(ps, "print_duration", 0.0);
    const json &vsd  = get("virtual_sdcard");
    const json &ds   = get("display_status");
    double      prog = num(vsd, "progress");
    if (!std::isfinite(prog))
        prog = num(ds, "progress", 0.0);
    s.progress = std::clamp(std::isfinite(prog) ? prog : 0.0, 0.0, 1.0);

    auto heater = [&get](const std::string &name) {
        HeaterState h;
        if (name.empty() || !get(name).is_object() || get(name).empty())
            return h;
        const json &o = get(name);
        h.present     = o.contains("temperature") || o.contains("target");
        h.temperature = num(o, "temperature");
        h.target      = num(o, "target", 0.0);
        h.power       = num(o, "power", 0.0);
        return h;
    };
    s.bed_inner = heater(m_names.bed_inner);
    s.bed_outer = heater(m_names.bed_outer);
    s.chamber   = heater(m_names.chamber);
    for (size_t i = 0; i < s.tools.size(); ++i)
        s.tools[i] = heater(m_names.tools[i]);

    const json &th = get("toolhead");
    if (th.contains("position") && th["position"].is_array())
        for (const auto &v : th["position"])
            s.position.push_back(v.is_number() ? v.get<double>() : std::nan(""));
    s.homed_axes      = str(th, "homed_axes");
    s.active_extruder = str(th, "extruder");
    s.max_velocity    = num(th, "max_velocity");
    s.max_accel       = num(th, "max_accel");

    const json &dk = get("d5x_kinematics");
    s.has_d5x      = dk.is_object() && !dk.empty();
    if (s.has_d5x) {
        s.tool = dk.contains("tool") && dk["tool"].is_number() ? dk["tool"].get<int>() : -1;
        if (dk.contains("tool_known") && !boolean(dk, "tool_known"))
            s.tool = -1;
        if (dk.contains("dry_run")) {
            s.dry_run_known = dk["dry_run"].is_boolean() || dk["dry_run"].is_number();
            s.dry_run       = boolean(dk, "dry_run");
        }
        s.tilt_mode        = boolean(dk, "tilt_mode");
        s.d5x_homed        = boolean(dk, "homed");
        s.chamber_temp_max = num(dk, "chamber_temp_max", 55.0);
    }
    const json &sv = get("save_variables"); // AP13 pellet counter
    if (sv.contains("variables") && sv["variables"].is_object()) {
        const json &v   = sv["variables"];
        if (num(v, "dx_tool_docked", 0.0) == 1.0)
            s.tool = -1;
        s.station_count = long(num(v, "d5x_station_count", -1.0));
        s.station_limit = long(num(v, "d5x_station_limit", 10000.0));
    }
    m_status = std::move(s);
}

} // namespace hub
} // namespace D5X
} // namespace Slic3r
