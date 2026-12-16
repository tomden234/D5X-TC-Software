// D5XSlicer (DTC) - printer hub: protocol between the web page and the slicer, without wxWidgets.
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
//
// The page resources/d5x/web/hub/index.html sends {d5x: "hub", cmd, ...} and gets messages through
// window.d5xHub.receive(). Here: reading these messages, the allow-list of the HTTP paths the page may
// request, running the requests on worker threads, and the JSON of the messages to the page.
// The wx side is gui/PrinterHubPanel.cpp.
#pragma once

#include "HttpTransport.hpp"
#include "StatusStream.hpp" // LinkState

#include <nlohmann/json.hpp>

#include <chrono>
#include <deque>
#include <map>
#include <memory>
#include <string>
#include <vector>

namespace Slic3r {
namespace D5X {
namespace hub {

// ------------------------------------------------------------------------------------------------
// page -> slicer

struct PageCommand
{
    std::string    cmd; // ready, request, connect, disconnect, select_printer, open, set_option
    nlohmann::json body;
};

// false: not a message of the hub page (not JSON, other "d5x", unknown command, too large).
bool parse_command(const std::string &text, PageCommand &out);

// Only paths of the printer's API: /server/ /printer/ /d5x/ /phantom/ and GET /machine/system_info.
// `target` is the path to send (spaces and non-ASCII bytes percent-encoded). Anything that could name
// another host or leave the allowed folders is refused.
bool check_request_path(const std::string &method, const std::string &path, std::string &target, std::string &error);

struct PageRequest
{
    long long                 id{-1}; // -1: the message has no usable id, nothing can be answered
    std::string               method;
    std::string               target;
    std::string               body; // JSON, POST only
    std::chrono::milliseconds timeout{std::chrono::seconds(8)};
    bool                      emergency{false}; // emergency stop: never held back
};

bool parse_request(const nlohmann::json &message, PageRequest &out, std::string &error);

// The request to the selected printer; the host always comes from `endpoint`.
HttpRequest make_http_request(const Endpoint &endpoint, const PageRequest &request);

struct OpenCommand
{
    std::string what;     // anteach, service, print_plate, print_file, toolheads_tab, device_tab, preferences
    int         tool{-1}; // anteach: 0..3, 6..9, -1 = from the start
    std::string service;  // service: "cameras", "soak", empty = ask
};

bool parse_open(const nlohmann::json &message, OpenCommand &out);

// set_option: stored as d5x_hub_<key> in the application settings, the value as JSON text.
constexpr const char *HUB_OPTION_PREFIX = "d5x_hub_";
bool           valid_option(const std::string &key, const nlohmann::json &value);
std::string    encode_option(const nlohmann::json &value);
nlohmann::json decode_option(const std::string &stored);
// All d5x_hub_* entries of the settings section, without the prefix.
nlohmann::json options_from_settings(const std::map<std::string, std::string> &settings);

// The web view may only show (and take commands from) the hub page itself.
bool is_hub_page_url(const std::string &url);

// The one page the hub may show in a frame: the fault simulation of the selected printer (base = http://host:port).
bool is_fault_page_url(const std::string &url, const std::string &base);

// ------------------------------------------------------------------------------------------------
// slicer -> page

struct PrinterEntry
{
    std::string id, name, address;
};

struct HelloInfo
{
    bool                      dark{false};
    std::string               base; // http://host:port, empty = no address
    std::vector<PrinterEntry> printers;
    std::string               selected;
    nlohmann::json            options = nlohmann::json::object();
};

nlohmann::json hello_message(const HelloInfo &info);

struct ToolSlot
{
    int         index{0};
    std::string colour, type, preset;
    double      nozzle{0.4};
    double      remaining_g{-1.0}; // < 0: unknown
};

struct StateInfo
{
    LinkState               link{LinkState::stopped};
    std::string             link_text;
    std::string             klippy;
    std::string             base;
    std::string             name;
    nlohmann::json          status = nlohmann::json::object(); // merged raw Moonraker objects
    std::vector<Webcam>     webcams;                           // URLs already absolute
    bool                    twin_ok{false};
    std::string             twin_text, twin_url;
    long                    station_count{-1}, station_limit{-1};
    std::vector<ToolSlot>   tools;
    int                     upload_percent{-1}; // "Print file": -1 = no upload running
    std::deque<std::string> log;                // newest last
};

// While the printer is not connected, status, webcams, klippy and station are left empty.
nlohmann::json state_message(const StateInfo &info);

nlohmann::json toast_message(const std::string &kind, const std::string &text);
nlohmann::json response_message(long long id, const Result<HttpResponse> &result);
nlohmann::json error_response(long long id, const std::string &error, int status = 0);

// JavaScript that hands the message to the page.
std::string receive_script(const nlohmann::json &message);

// Printer objects the status stream subscribes to for the page: the hub's own list, what the page shows
// in addition, and fans, sensors and D5X objects the printer reports.
std::vector<std::string> hub_subscription(const std::vector<std::string> &base, const std::vector<std::string> &available);

// ------------------------------------------------------------------------------------------------
// Runs the page's requests on worker threads. The workers touch nothing but the transport and a shared
// mailbox, so the runner (and its panel) may be destroyed while requests are still running.
class RequestRunner
{
public:
    static constexpr int MAX_PARALLEL = 24;

    struct Done
    {
        nlohmann::json message; // a "response"
        ErrorKind      kind{ErrorKind::none};
    };

    RequestRunner();
    ~RequestRunner();
    RequestRunner(const RequestRunner &)            = delete;
    RequestRunner &operator=(const RequestRunner &) = delete;

    // false: too many requests are running already (never for `priority`).
    bool start(std::shared_ptr<IHttp> http, HttpRequest request, long long id, bool priority = false);
    // Finished requests since the last call.
    std::vector<Done> take();
    // The page was loaded again: answers still on the way belong to the old one and are dropped.
    void new_page();
    int  running() const;

private:
    struct Shared;
    std::shared_ptr<Shared> m_shared;
};

} // namespace hub
} // namespace D5X
} // namespace Slic3r
