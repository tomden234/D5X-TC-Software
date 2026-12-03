// D5XSlicer (D5X-TC) - printer hub (AP2): live status over Moonraker's WebSocket.
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
//
// JSON-RPC 2.0 on ws://<printer>/websocket: printer.objects.subscribe, then notify_status_update
// (only changed fields) - the same protocol Orca's MoonrakerPrinterAgent uses, but with the D5X
// objects (two bed zones, chamber, eight tools, d5x_kinematics, save_variables). Runs in its own
// thread, reconnects with a growing delay; stop() returns quickly.
#pragma once

#include "HubCore.hpp"

#include <nlohmann/json.hpp>

#include <atomic>
#include <condition_variable>
#include <functional>
#include <mutex>
#include <string>
#include <thread>
#include <vector>

namespace boost { namespace asio { class io_context; } }

namespace Slic3r {
namespace D5X {
namespace hub {

enum class LinkState { stopped, connecting, connected, lost };

const char *link_state_name(LinkState s);

struct StreamTimings
{
    std::chrono::milliseconds handshake{std::chrono::seconds(5)};
    std::chrono::milliseconds idle{std::chrono::seconds(20)}; // no frame (incl. pong) -> reconnect
    std::chrono::milliseconds reconnect_min{std::chrono::seconds(1)};
    std::chrono::milliseconds reconnect_max{std::chrono::seconds(15)};
};

class StatusStream
{
public:
    // Called on the stream thread. `status` = status object (full on subscribe, partial afterwards).
    using OnStatus = std::function<void(const nlohmann::json &status, double eventtime, bool full)>;
    // Connection changes and klippy events ("notify_klippy_ready", ...), on the stream thread.
    using OnLink = std::function<void(LinkState state, const std::string &message)>;

    StatusStream(Endpoint endpoint, std::vector<std::string> objects, OnStatus on_status, OnLink on_link,
                 StreamTimings timings = {});
    ~StatusStream();

    StatusStream(const StatusStream &)            = delete;
    StatusStream &operator=(const StatusStream &) = delete;

    void start();
    void stop(); // joins the thread
    bool running() const { return m_thread.joinable(); }

    // ws://host:port/websocket for an http:// printer address.
    static std::string websocket_url(const std::string &base_url);

private:
    void run();
    bool session(boost::asio::io_context &ioc, bool &got_status); // false = stopped

    Endpoint                 m_endpoint;
    std::vector<std::string> m_objects;
    OnStatus                 m_on_status;
    OnLink                   m_on_link;
    StreamTimings            m_timings;

    std::thread             m_thread;
    std::atomic<bool>       m_stop{false};
    std::mutex              m_mutex;
    std::condition_variable m_cv;
    boost::asio::io_context *m_ioc{nullptr}; // guarded by m_mutex
};

} // namespace hub
} // namespace D5X
} // namespace Slic3r
