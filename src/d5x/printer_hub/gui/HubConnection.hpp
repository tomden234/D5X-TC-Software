// D5XSlicer (DTC) - printer hub (AP2): connection state shared by the hub tab and the anteach dialog.
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
//
// Owns the Moonraker client, the WebSocket status stream and the twin client. All network work
// runs on background threads; the GUI polls snapshot() from a wxTimer (no callbacks into wx).
#pragma once

#include "d5x/printer_hub/MoonrakerClient.hpp"
#include "d5x/printer_hub/StatusStream.hpp"
#include "d5x/printer_hub/TwinClient.hpp"

#include <atomic>
#include <deque>
#include <memory>
#include <mutex>
#include <string>
#include <thread>
#include <vector>

namespace Slic3r {
namespace D5X {
namespace hub {
namespace gui {

struct HubSnapshot
{
    std::string              address;      // printer base URL (empty = none configured)
    LinkState                link{LinkState::stopped};
    std::string              link_message;
    bool                     reachable{false}; // /server/info answered
    std::string              moonraker_version, hostname;
    PrinterStatus            status;
    std::vector<Webcam>      webcams;
    bool                     twin_ok{false};
    std::string              twin_message; // version or error
    std::string              twin_url;
    std::deque<std::string>  log;          // newest last
    unsigned                 generation{0};// increments on every change
};

class HubConnection
{
public:
    HubConnection();
    ~HubConnection();

    // Printer address: preset "print_host" (same as Orca's Print button, fixed address H4), overridable with
    // the environment variable D5X_PRINTER_HUB_URL. Twin: D5X_TWIN_URL or http://127.0.0.1:8765.
    static void address_from_app(std::string &url, std::string &api_key, std::string &twin_url);

    void connect(const std::string &url, const std::string &api_key, const std::string &twin_url);
    void disconnect();
    bool connected_or_connecting() const;

    HubSnapshot    snapshot() const;
    nlohmann::json raw_status() const; // merged Moonraker objects, for the hub page
    // Re-reads webcams, printer name and twin state in the background (they may appear after the connect).
    void refresh_info();
    void        add_log(const std::string &line);
    void        check_twin(); // async

    // Clients for actions (valid while connected; copies are cheap shared objects).
    std::shared_ptr<MoonrakerClient> client() const;
    std::shared_ptr<TwinClient>      twin() const;
    Endpoint                         endpoint() const;

private:
    void on_status(const nlohmann::json &st, double t);
    void on_link(LinkState s, const std::string &msg);
    void touch(); // generation++
    // Puts the connect thread aside and joins the ones that have ended (wait: all of them, for the destructor).
    void retire_connect_thread(bool wait);

    // A connect thread that a newer connect or a disconnect has overtaken. It may still sit in a request to a
    // printer that does not answer; it ends by itself after that request and is joined then, never from the
    // GUI thread while it runs.
    struct Retired
    {
        std::thread                        thread;
        std::shared_ptr<std::atomic<bool>> done;
    };

    mutable std::mutex               m_mutex;
    std::shared_ptr<IHttp>           m_http;
    std::shared_ptr<MoonrakerClient> m_client;
    std::shared_ptr<TwinClient>      m_twin;
    std::unique_ptr<StatusStream>    m_stream;
    StatusModel                      m_model;
    HubSnapshot                      m_snap;
    std::thread                      m_connect_thread;
    std::shared_ptr<std::atomic<bool>> m_connect_done; // set by m_connect_thread when it ends
    std::vector<Retired>             m_retired;        // GUI thread only
    std::thread                      m_twin_thread;
    std::thread                      m_info_thread;
    std::atomic<bool>                m_info_busy{false};
    std::atomic<bool>                m_twin_busy{false};
    std::atomic<unsigned>            m_session{0};
};

} // namespace gui
} // namespace hub
} // namespace D5X
} // namespace Slic3r
