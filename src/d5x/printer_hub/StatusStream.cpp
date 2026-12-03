// D5XSlicer (D5X-TC) - printer hub (AP2): live status over Moonraker's WebSocket.
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
#include "StatusStream.hpp"
#include "HttpTransport.hpp"

#include <boost/asio/connect.hpp>
#include <boost/asio/io_context.hpp>
#include <boost/asio/ip/tcp.hpp>
#include <boost/beast/core.hpp>
#include <boost/beast/websocket.hpp>

#include <algorithm>
#include <memory>

namespace Slic3r {
namespace D5X {
namespace hub {

namespace asio      = boost::asio;
namespace beast     = boost::beast;
namespace websocket = beast::websocket;
using tcp           = asio::ip::tcp;
using nlohmann::json;

const char *link_state_name(LinkState s)
{
    switch (s) {
    case LinkState::stopped: return "stopped";
    case LinkState::connecting: return "connecting";
    case LinkState::connected: return "connected";
    case LinkState::lost: return "lost";
    }
    return "?";
}

StatusStream::StatusStream(Endpoint endpoint, std::vector<std::string> objects, OnStatus on_status, OnLink on_link,
                           StreamTimings timings)
    : m_endpoint(std::move(endpoint))
    , m_objects(std::move(objects))
    , m_on_status(std::move(on_status))
    , m_on_link(std::move(on_link))
    , m_timings(timings)
{}

StatusStream::~StatusStream() { stop(); }

std::string StatusStream::websocket_url(const std::string &base_url)
{
    Url         u;
    std::string err;
    std::string b = base_url.find("://") == std::string::npos ? "http://" + base_url : base_url;
    if (!parse_url(b, u, err))
        return {};
    const bool v6 = u.host.find(':') != std::string::npos;
    return "ws://" + (v6 ? "[" + u.host + "]" : u.host) + ":" + u.port + "/websocket";
}

void StatusStream::start()
{
    if (m_thread.joinable())
        return;
    m_stop = false;
    m_thread = std::thread([this] { run(); });
}

void StatusStream::stop()
{
    m_stop = true;
    {
        std::lock_guard<std::mutex> lock(m_mutex);
        if (m_ioc != nullptr)
            m_ioc->stop(); // thread safe: run() returns, the session's objects are destroyed on the stream thread
    }
    m_cv.notify_all();
    if (m_thread.joinable() && m_thread.get_id() != std::this_thread::get_id())
        m_thread.join();
}

void StatusStream::run()
{
    auto delay = m_timings.reconnect_min;
    while (!m_stop) {
        if (m_on_link)
            m_on_link(LinkState::connecting, websocket_url(m_endpoint.base_url));
        bool got_status = false;
        {
            asio::io_context ioc;
            {
                std::lock_guard<std::mutex> lock(m_mutex);
                if (m_stop)
                    break;
                m_ioc = &ioc;
            }
            session(ioc, got_status);
            std::lock_guard<std::mutex> lock(m_mutex);
            m_ioc = nullptr;
        }
        if (m_stop)
            break;
        delay = got_status ? m_timings.reconnect_min : std::min(delay * 2, m_timings.reconnect_max);
        std::unique_lock<std::mutex> lock(m_mutex);
        m_cv.wait_for(lock, delay, [this] { return m_stop.load(); });
    }
    if (m_on_link)
        m_on_link(LinkState::stopped, {});
}

bool StatusStream::session(asio::io_context &ioc, bool &got_status)
{
    Url         u;
    std::string err;
    std::string base = m_endpoint.base_url.find("://") == std::string::npos ? "http://" + m_endpoint.base_url : m_endpoint.base_url;
    if (!parse_url(base, u, err) || u.scheme != "http") {
        if (m_on_link)
            m_on_link(LinkState::lost, err.empty() ? "only http:// addresses are supported" : err);
        return false;
    }

    tcp::resolver                          resolver(ioc);
    auto                                   ws = std::make_shared<websocket::stream<beast::tcp_stream>>(ioc);
    beast::flat_buffer                     buffer;
    std::string                            last_error;
    int                                    next_id = 1;
    int                                    subscribe_id = 0;
    std::string                            out_msg;
    const std::string                      host_hdr = (u.host.find(':') != std::string::npos ? "[" + u.host + "]" : u.host) + ":" + u.port;

    auto fail = [&](const std::string &what, beast::error_code ec) {
        last_error = what + ": " + ec.message();
    };

    std::function<void()> send_subscribe;
    std::function<void()> read_next;

    send_subscribe = [&]() {
        json req;
        req["jsonrpc"] = "2.0";
        req["method"]  = "printer.objects.subscribe";
        json objs      = json::object();
        for (const auto &o : m_objects)
            objs[o] = nullptr;
        req["params"]["objects"] = objs;
        subscribe_id             = next_id++;
        req["id"]                = subscribe_id;
        out_msg                  = req.dump();
        ws->text(true);
        ws->async_write(asio::buffer(out_msg), [&](beast::error_code ec, std::size_t) {
            if (ec)
                fail("subscribe", ec);
        });
    };

    read_next = [&]() {
        ws->async_read(buffer, [&](beast::error_code ec, std::size_t) {
            if (ec) {
                fail("read", ec);
                return;
            }
            const std::string msg = beast::buffers_to_string(buffer.data());
            buffer.consume(buffer.size());
            try {
                const json j = json::parse(msg);
                if (j.contains("id") && j["id"].is_number() && j["id"].get<int>() == subscribe_id) {
                    if (j.contains("result") && j["result"].is_object()) {
                        const json &r  = j["result"];
                        const double t = r.contains("eventtime") && r["eventtime"].is_number() ? r["eventtime"].get<double>() : 0.0;
                        got_status     = true;
                        if (m_on_link)
                            m_on_link(LinkState::connected, websocket_url(m_endpoint.base_url));
                        if (m_on_status && r.contains("status"))
                            m_on_status(r["status"], t, true);
                    } else if (j.contains("error") && m_on_link) {
                        m_on_link(LinkState::lost, "subscribe refused: " + j["error"].dump());
                    }
                } else if (j.contains("method") && j["method"].is_string()) {
                    const std::string method = j["method"].get<std::string>();
                    if (method == "notify_status_update") {
                        if (j.contains("params") && j["params"].is_array() && !j["params"].empty() && m_on_status) {
                            const double t = j["params"].size() > 1 && j["params"][1].is_number() ? j["params"][1].get<double>() : 0.0;
                            m_on_status(j["params"][0], t, false);
                        }
                    } else if (method == "notify_klippy_ready") {
                        if (m_on_link)
                            m_on_link(LinkState::connected, method);
                        send_subscribe(); // Klipper restarted: subscriptions are gone
                    } else if (method == "notify_klippy_shutdown" || method == "notify_klippy_disconnected") {
                        if (m_on_link)
                            m_on_link(LinkState::connected, method);
                    }
                }
            } catch (...) {
                // ignore frames that are not JSON
            }
            if (!m_stop)
                read_next();
        });
    };

    resolver.async_resolve(u.host, u.port, [&](beast::error_code ec, tcp::resolver::results_type results) {
        if (ec)
            return fail("resolve", ec);
        beast::get_lowest_layer(*ws).expires_after(m_timings.handshake);
        beast::get_lowest_layer(*ws).async_connect(results, [&](beast::error_code ec, const tcp::endpoint &) {
            if (ec)
                return fail("connect", ec);
            beast::get_lowest_layer(*ws).expires_never();
            websocket::stream_base::timeout to{};
            to.handshake_timeout = m_timings.handshake;
            to.idle_timeout      = m_timings.idle;
            to.keep_alive_pings  = true;
            ws->set_option(to);
            const std::string key = m_endpoint.api_key;
            ws->set_option(websocket::stream_base::decorator([key](websocket::request_type &req) {
                req.set(beast::http::field::user_agent, "D5XSlicer-printer-hub");
                if (!key.empty())
                    req.set("X-Api-Key", key);
            }));
            ws->read_message_max(std::size_t(16) * 1024 * 1024);
            ws->async_handshake(host_hdr, "/websocket", [&](beast::error_code ec) {
                if (ec)
                    return fail("handshake", ec);
                send_subscribe();
                read_next();
            });
        });
    });

    ioc.run();
    if (!m_stop && m_on_link)
        m_on_link(LinkState::lost, last_error.empty() ? "connection closed" : last_error);
    return !m_stop;
}

} // namespace hub
} // namespace D5X
} // namespace Slic3r
