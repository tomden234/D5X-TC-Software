// D5XSlicer (D5X-TC) - printer hub (AP2): Moonraker REST client and status model.
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
//
// Same Moonraker endpoints as Orca's MoonrakerPrinterAgent (/server/info, /printer/objects/query,
// /printer/gcode/script, /printer/print/*) plus the webcam list. Upload and "print" of a file reuse
// Orca's Moonraker PrintHost class in the GUI (gui/PrinterHubPanel.cpp); this client starts,
// pauses, resumes and cancels jobs and sends the anteach scripts.
#pragma once

#include "HttpTransport.hpp"

#include <nlohmann/json.hpp>

#include <memory>
#include <string>
#include <vector>

namespace Slic3r {
namespace D5X {
namespace hub {

class MoonrakerClient
{
public:
    MoonrakerClient(std::shared_ptr<IHttp> http, Endpoint endpoint, Timeouts timeouts = {});

    const Endpoint &endpoint() const { return m_endpoint; }

    // GET /server/info -> "result" (klippy_state, moonraker_version, ...)
    Result<nlohmann::json> server_info() const;
    // GET /printer/info -> "result" (state, state_message, hostname, software_version)
    Result<nlohmann::json> printer_info() const;
    // GET /printer/objects/list -> names
    Result<std::vector<std::string>> objects_list() const;
    // POST /printer/objects/query {"objects": {name: null, ...}} -> "result" (eventtime, status)
    Result<nlohmann::json> query(const std::vector<std::string> &objects) const;
    // POST /printer/gcode/script {"script": ...}. Returns once Klipper has run the script
    // (motion may still be queued unless the script ends with M400).
    Result<Empty> gcode(const std::string &script) const;
    // GET /server/webcams/list
    Result<std::vector<Webcam>> webcams() const;
    // POST /printer/print/start|pause|resume|cancel
    Result<Empty> print_start(const std::string &filename) const;
    Result<Empty> print_pause() const;
    Result<Empty> print_resume() const;
    Result<Empty> print_cancel() const;

    // Absolute URL of a webcam stream/snapshot. Moonraker lists them relative to the web server
    // (e.g. "/webcam/?action=stream"); they are resolved against the printer address, so the
    // address should be the web server (Mainsail/nginx, port 80) as in Mainsail (AP2-F2).
    std::string resolve_url(const std::string &maybe_relative) const;

    static std::vector<Webcam> parse_webcams(const nlohmann::json &result);

private:
    Result<nlohmann::json> get_result(const std::string &path) const;
    Result<nlohmann::json> post_result(const std::string &path, const nlohmann::json &body,
                                       std::chrono::milliseconds timeout) const;
    HttpRequest            make_request(const std::string &method, const std::string &path) const;

    std::shared_ptr<IHttp> m_http;
    Endpoint               m_endpoint;
    Timeouts               m_timeouts;
};

// Merges Moonraker status snapshots/updates (only changed fields are sent) and derives the
// PrinterStatus shown by the hub and checked by the safety rules.
class StatusModel
{
public:
    explicit StatusModel(ObjectNames names = {});

    // `status` = "status" of a query/subscribe result or params[0] of notify_status_update.
    void apply(const nlohmann::json &status, double eventtime = 0.0);
    // Klippy state from /server/info or notify_klippy_* (overrides webhooks.state until the next update).
    void set_klippy_state(const std::string &state, const std::string &message = {});
    void clear();

    const PrinterStatus  &status() const { return m_status; }
    const nlohmann::json &raw() const { return m_raw; }
    const ObjectNames    &names() const { return m_names; }

private:
    void derive();

    ObjectNames    m_names;
    nlohmann::json m_raw = nlohmann::json::object();
    PrinterStatus  m_status;
    std::string    m_klippy_override, m_klippy_message;
};

} // namespace hub
} // namespace D5X
} // namespace Slic3r
