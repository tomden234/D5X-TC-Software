// D5XSlicer (DTC) - printer hub: page protocol, see HubBridge.hpp.
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
#include "HubBridge.hpp"
#include "HubCore.hpp"

#include <algorithm>
#include <cctype>
#include <cmath>
#include <cstdio>
#include <mutex>
#include <set>
#include <thread>

namespace Slic3r {
namespace D5X {
namespace hub {

using nlohmann::json;

namespace {

constexpr size_t MAX_MESSAGE = 1024 * 1024;
constexpr size_t MAX_PATH    = 4096;
constexpr size_t MAX_ANSWER  = 8 * 1024 * 1024;
constexpr size_t MAX_OPTION  = 16 * 1024;

std::string text_of(const json &m, const char *key)
{
    const auto it = m.find(key);
    return it != m.end() && it->is_string() ? it->get<std::string>() : std::string();
}

bool starts_with(const std::string &s, const char *prefix) { return s.rfind(prefix, 0) == 0; }

bool control_char(unsigned char c) { return c < 0x20 || c == 0x7f; }

int hex_value(char c)
{
    if (c >= '0' && c <= '9')
        return c - '0';
    if (c >= 'a' && c <= 'f')
        return c - 'a' + 10;
    if (c >= 'A' && c <= 'F')
        return c - 'A' + 10;
    return -1;
}

bool percent_decode(const std::string &in, std::string &out)
{
    out.clear();
    for (size_t i = 0; i < in.size(); ++i) {
        if (in[i] != '%') {
            out.push_back(in[i]);
            continue;
        }
        if (i + 2 >= in.size() || hex_value(in[i + 1]) < 0 || hex_value(in[i + 2]) < 0)
            return false;
        out.push_back(char(hex_value(in[i + 1]) * 16 + hex_value(in[i + 2])));
        i += 2;
    }
    return true;
}

bool allowed_prefix(const std::string &method, const std::string &path)
{
    if (method == "GET" && path == "/machine/system_info")
        return true;
    for (const char *p : {"/server/", "/printer/", "/d5x/", "/phantom/"})
        if (starts_with(path, p))
            return true;
    return false;
}

} // namespace

bool parse_command(const std::string &text, PageCommand &out)
{
    if (text.size() > MAX_MESSAGE)
        return false;
    json m = json::parse(text, nullptr, false);
    if (!m.is_object() || text_of(m, "d5x") != "hub")
        return false;
    static const std::set<std::string> known = {"ready",  "request",        "connect", "disconnect",
                                                "open",   "select_printer", "set_option"};
    const std::string cmd = text_of(m, "cmd");
    if (known.count(cmd) == 0)
        return false;
    out.cmd  = cmd;
    out.body = std::move(m);
    return true;
}

bool check_request_path(const std::string &method, const std::string &path, std::string &target, std::string &error)
{
    target.clear();
    auto refuse = [&error](const char *why) {
        error = why;
        return false;
    };
    if (method != "GET" && method != "POST" && method != "DELETE")
        return refuse("method not allowed");
    if (path.empty() || path.size() > MAX_PATH || path[0] != '/' || starts_with(path, "//"))
        return refuse("path not allowed");
    for (unsigned char c : path)
        if (control_char(c) || c == '\\' || c == '#')
            return refuse("path not allowed");

    const std::string plain = path.substr(0, path.find('?'));
    std::string       decoded;
    if (!percent_decode(plain, decoded) || starts_with(decoded, "//"))
        return refuse("path not allowed");
    for (unsigned char c : decoded)
        if (control_char(c) || c == '\\')
            return refuse("path not allowed");
    // no "." or ".." folder, written plainly or percent-encoded
    for (size_t begin = 0; begin <= decoded.size();) {
        size_t end = decoded.find('/', begin);
        if (end == std::string::npos)
            end = decoded.size();
        const std::string part = decoded.substr(begin, end - begin);
        if (part == "." || part == "..")
            return refuse("path not allowed");
        begin = end + 1;
    }
    if (!allowed_prefix(method, plain) || !allowed_prefix(method, decoded))
        return refuse("path not allowed");

    for (unsigned char c : path) {
        if (c > 0x20 && c < 0x7f)
            target.push_back(char(c));
        else {
            char buf[4];
            std::snprintf(buf, sizeof(buf), "%%%02X", c);
            target += buf;
        }
    }
    return true;
}

bool parse_request(const json &m, PageRequest &out, std::string &error)
{
    out = PageRequest();
    if (!m.is_object()) {
        error = "invalid request";
        return false;
    }
    if (const auto id = m.find("id"); id != m.end() && id->is_number_integer() && id->get<long long>() >= 0)
        out.id = id->get<long long>();
    if (out.id < 0) {
        error = "invalid request";
        return false;
    }
    out.method = text_of(m, "method");
    if (!check_request_path(out.method, text_of(m, "path"), out.target, error))
        return false;
    if (out.method == "POST") {
        const auto body = m.find("body");
        if (body == m.end() || body->is_null())
            out.body = "{}";
        else if (body->is_object())
            out.body = body->dump(-1, ' ', false, json::error_handler_t::replace);
        else {
            error = "invalid request";
            return false;
        }
    }
    std::string decoded;
    percent_decode(out.target.substr(0, out.target.find('?')), decoded);
    out.emergency = out.method == "POST" && decoded == "/printer/emergency_stop";
    // a G-code script is answered when Klipper has run it (homing, calibration)
    out.timeout = decoded == "/printer/gcode/script" ? std::chrono::milliseconds(std::chrono::seconds(300)) :
                                                       std::chrono::milliseconds(std::chrono::seconds(8));
    if (const auto t = m.find("timeoutMs"); t != m.end() && t->is_number()) {
        const double ms = t->get<double>();
        if (std::isfinite(ms) && ms > 0)
            out.timeout = std::chrono::milliseconds((long long) std::clamp(ms, 500.0, 1800000.0));
    }
    return true;
}

HttpRequest make_http_request(const Endpoint &endpoint, const PageRequest &request)
{
    std::string base = endpoint.base_url;
    if (!base.empty() && base.find("://") == std::string::npos)
        base = "http://" + base;
    HttpRequest r;
    r.method          = request.method;
    r.url             = base.empty() ? std::string() : join_url(base, request.target);
    r.body            = request.body;
    r.content_type    = request.body.empty() ? "" : "application/json";
    r.timeout         = request.timeout;
    r.connect_timeout = std::min(request.timeout, std::chrono::milliseconds(std::chrono::seconds(3)));
    if (!endpoint.api_key.empty())
        r.headers.emplace_back("X-Api-Key", endpoint.api_key);
    return r;
}

bool parse_open(const json &m, OpenCommand &out)
{
    out = OpenCommand();
    static const std::set<std::string> known = {"anteach",       "service",    "print_plate", "print_file",
                                                "toolheads_tab", "device_tab", "preferences"};
    if (!m.is_object() || known.count(text_of(m, "what")) == 0)
        return false;
    out.what = text_of(m, "what");
    if (const auto t = m.find("tool"); t != m.end() && t->is_number_integer()) {
        const long long v = t->get<long long>();
        if (is_nozzle_dock(v))
            out.tool = int(v);
    }
    const std::string service = text_of(m, "service");
    if (service == "cameras" || service == "soak")
        out.service = service;
    return true;
}

bool valid_option(const std::string &key, const json &value)
{
    if (key.empty() || key.size() > 64)
        return false;
    for (unsigned char c : key)
        if (!std::isalnum(c) && c != '_' && c != '-' && c != '.')
            return false;
    return encode_option(value).size() <= MAX_OPTION;
}

std::string encode_option(const json &value) { return value.dump(-1, ' ', true, json::error_handler_t::replace); }

json decode_option(const std::string &stored)
{
    json v = json::parse(stored, nullptr, false);
    return v.is_discarded() ? json(stored) : v;
}

json options_from_settings(const std::map<std::string, std::string> &settings)
{
    json              out = json::object();
    const std::string prefix(HUB_OPTION_PREFIX);
    for (const auto &[key, value] : settings)
        if (key.size() > prefix.size() && key.compare(0, prefix.size(), prefix) == 0)
            out[key.substr(prefix.size())] = decode_option(value);
    return out;
}

bool is_hub_page_url(const std::string &url)
{
    if (!starts_with(url, "file:"))
        return false;
    const std::string path = url.substr(0, url.find_first_of("?#"));
    const std::string end  = "/d5x/web/hub/index.html";
    return path.size() >= end.size() && path.compare(path.size() - end.size(), end.size(), end) == 0;
}

bool is_fault_page_url(const std::string &url, const std::string &base)
{
    if (base.empty())
        return false;
    const std::string page = base + "/fehler";
    return starts_with(url, page.c_str()) && (url.size() == page.size() || url[page.size()] == '?');
}

// ------------------------------------------------------------------------------------------------
json hello_message(const HelloInfo &info)
{
    json printers = json::array();
    for (const auto &p : info.printers)
        printers.push_back({{"id", p.id}, {"name", p.name}, {"address", p.address}});
    return {{"type", "hello"},          {"dark", info.dark},         {"base", info.base},
            {"printers", printers},     {"selected", info.selected}, {"options", info.options}};
}

json state_message(const StateInfo &info)
{
    const bool connected = info.link == LinkState::connected;
    json       webcams   = json::array();
    json       tools     = json::array();
    if (connected)
        for (const auto &c : info.webcams)
            if (c.enabled)
                webcams.push_back({{"name", c.name}, {"stream_url", c.stream_url}, {"snapshot_url", c.snapshot_url}});
    for (const auto &t : info.tools)
        tools.push_back({{"index", t.index},
                         {"colour", t.colour},
                         {"type", t.type},
                         {"preset", t.preset},
                         {"nozzle", t.nozzle},
                         {"remainingG", t.remaining_g >= 0 ? json(t.remaining_g) : json(nullptr)}});
    json log = json::array();
    for (const auto &line : info.log)
        log.push_back(line);
    json station = nullptr;
    if (connected && info.station_count >= 0)
        station = {{"count", info.station_count}, {"limit", info.station_limit}};
    return {{"type", "state"},
            {"connected", connected},
            {"link", info.link_text},
            {"klippy", connected ? info.klippy : std::string()},
            {"base", info.base},
            {"name", info.name},
            {"status", connected && info.status.is_object() ? info.status : json::object()},
            {"webcams", webcams},
            {"twin", {{"ok", info.twin_ok}, {"text", info.twin_text}, {"url", info.twin_url}}},
            {"station", station},
            {"tools", tools},
            {"upload", info.upload_percent >= 0 ? json(info.upload_percent) : json(nullptr)},
            {"log", log}};
}

json toast_message(const std::string &kind, const std::string &text) { return {{"type", "toast"}, {"kind", kind}, {"text", text}}; }

json error_response(long long id, const std::string &error, int status)
{
    return {{"type", "response"}, {"id", id}, {"ok", false}, {"status", status}, {"body", ""}, {"error", error}};
}

json response_message(long long id, const Result<HttpResponse> &result)
{
    const int status = result.ok ? result.value.status : result.http_status;
    if (result.value.body.size() > MAX_ANSWER)
        return error_response(id, "answer too large", status);
    json body = json::parse(result.value.body, nullptr, false);
    if (body.is_discarded())
        body = result.value.body;
    json m = {{"type", "response"}, {"id", id}, {"ok", result.ok}, {"status", status}, {"body", std::move(body)}};
    if (!result.ok)
        m["error"] = result.message;
    return m;
}

std::string receive_script(const json &message)
{
    // ensure_ascii: nothing in the data can end a JavaScript line or string early
    return "window.d5xHub && window.d5xHub.receive(" + message.dump(-1, ' ', true, json::error_handler_t::replace) + ");";
}

std::vector<std::string> hub_subscription(const std::vector<std::string> &base, const std::vector<std::string> &available)
{
    std::vector<std::string> out;
    std::set<std::string>    seen;
    auto                     add = [&](const std::string &name) {
        if (!name.empty() && out.size() < 96 && seen.insert(name).second)
            out.push_back(name);
    };
    for (const auto &n : base)
        add(n);
    for (const char *n : {"gcode_move", "motion_report", "idle_timeout", "pause_resume", "fan", "d5x_tool_offsets"})
        add(n);
    for (const auto &n : available)
        for (const char *prefix : {"d5x", "extruder", "heater_generic ", "heater_fan ", "controller_fan ", "fan_generic ",
                                   "temperature_sensor ", "temperature_fan ", "filament_switch_sensor ",
                                   "filament_motion_sensor "})
            if (starts_with(n, prefix)) {
                add(n);
                break;
            }
    return out;
}

// ------------------------------------------------------------------------------------------------
struct RequestRunner::Shared
{
    std::mutex        mutex;
    std::vector<Done> done;
    unsigned          page{0};
    int               running{0};
    bool              closed{false};
};

RequestRunner::RequestRunner() : m_shared(std::make_shared<Shared>()) {}

RequestRunner::~RequestRunner()
{
    std::lock_guard<std::mutex> lock(m_shared->mutex);
    m_shared->closed = true;
    m_shared->done.clear();
}

bool RequestRunner::start(std::shared_ptr<IHttp> http, HttpRequest request, long long id, bool priority)
{
    unsigned page;
    {
        std::lock_guard<std::mutex> lock(m_shared->mutex);
        if (!priority && m_shared->running >= MAX_PARALLEL)
            return false;
        ++m_shared->running;
        page = m_shared->page;
    }
    auto work = [shared = m_shared, http = std::move(http), request = std::move(request), id, page]() {
        Done d;
        try {
            const Result<HttpResponse> r = http->perform(request);
            d.kind                       = r.kind;
            d.message                    = response_message(id, r);
        } catch (const std::exception &e) {
            d.kind    = ErrorKind::protocol;
            d.message = error_response(id, e.what());
        }
        std::lock_guard<std::mutex> lock(shared->mutex);
        --shared->running;
        if (!shared->closed && page == shared->page)
            shared->done.push_back(std::move(d));
    };
    try {
        // detached: a request may run for minutes, closing the tab or the program must not wait for it
        std::thread(std::move(work)).detach();
    } catch (const std::exception &) {
        std::lock_guard<std::mutex> lock(m_shared->mutex);
        --m_shared->running;
        return false;
    }
    return true;
}

std::vector<RequestRunner::Done> RequestRunner::take()
{
    std::lock_guard<std::mutex> lock(m_shared->mutex);
    std::vector<Done>           out;
    out.swap(m_shared->done);
    return out;
}

void RequestRunner::new_page()
{
    std::lock_guard<std::mutex> lock(m_shared->mutex);
    ++m_shared->page;
    m_shared->done.clear();
}

int RequestRunner::running() const
{
    std::lock_guard<std::mutex> lock(m_shared->mutex);
    return m_shared->running;
}

} // namespace hub
} // namespace D5X
} // namespace Slic3r
