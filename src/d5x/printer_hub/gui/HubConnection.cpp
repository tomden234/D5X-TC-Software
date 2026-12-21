// D5XSlicer (DTC) - printer hub (AP2): connection state shared by the hub tab and the anteach dialog.
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
#include "HubConnection.hpp"
#include "d5x/printer_hub/HubBridge.hpp"

#include "libslic3r/AppConfig.hpp"
#include "libslic3r/PresetBundle.hpp"
#include "slic3r/GUI/GUI_App.hpp"

#include <cstdlib>
#include <ctime>
#include <iomanip>
#include <sstream>

namespace Slic3r {
namespace D5X {
namespace hub {
namespace gui {

using nlohmann::json;

static std::string clock_now()
{
    std::time_t t = std::time(nullptr);
    std::tm     tm{};
#ifdef _WIN32
    localtime_s(&tm, &t);
#else
    localtime_r(&t, &tm);
#endif
    std::ostringstream ss;
    ss << std::put_time(&tm, "%H:%M:%S");
    return ss.str();
}

HubConnection::HubConnection() : m_http(make_default_http()) {}

HubConnection::~HubConnection()
{
    disconnect();
    retire_connect_thread(true); // the object goes away: now the threads that still use it have to end
    if (m_info_thread.joinable())
        m_info_thread.join();
    if (m_twin_thread.joinable())
        m_twin_thread.join();
}

void HubConnection::address_from_app(std::string &url, std::string &api_key, std::string &twin_url)
{
    url.clear();
    api_key.clear();
    if (const char *env = std::getenv("D5X_PRINTER_HUB_URL"); env != nullptr && *env != '\0')
        url = env;
    else if (GUI::wxGetApp().preset_bundle != nullptr) {
        // Same source as Orca's "Print" button (Plater::send_gcode_legacy): the edited printer preset.
        const DynamicPrintConfig &cfg = GUI::wxGetApp().preset_bundle->printers.get_edited_preset().config;
        if (cfg.has("print_host"))
            url = cfg.opt_string("print_host");
        if (cfg.has("printhost_apikey"))
            api_key = cfg.opt_string("printhost_apikey");
    }
    twin_url = "http://127.0.0.1:8765";
    if (const char *env = std::getenv("D5X_TWIN_URL"); env != nullptr && *env != '\0')
        twin_url = env;
    else if (GUI::wxGetApp().app_config != nullptr && !GUI::wxGetApp().app_config->get("d5x_twin_url").empty())
        twin_url = GUI::wxGetApp().app_config->get("d5x_twin_url");
}

void HubConnection::touch() { ++m_snap.generation; }

void HubConnection::add_log(const std::string &line)
{
    std::lock_guard<std::mutex> lock(m_mutex);
    m_snap.log.push_back(clock_now() + "  " + line);
    while (m_snap.log.size() > 200)
        m_snap.log.pop_front();
    touch();
}

void HubConnection::connect(const std::string &url_in, const std::string &api_key, const std::string &twin_url)
{
    disconnect();
    std::string url = url_in;
    if (!url.empty() && url.find("://") == std::string::npos)
        url = "http://" + url;
    const unsigned session = ++m_session;
    Timeouts       to;
    to.connect = std::chrono::seconds(2);
    to.request = std::chrono::seconds(4);
    to.gcode   = std::chrono::seconds(300); // anteach moves end with M400
    std::shared_ptr<MoonrakerClient> client = std::make_shared<MoonrakerClient>(m_http, Endpoint{url, api_key}, to);
    {
        std::lock_guard<std::mutex> lock(m_mutex);
        m_client = client;
        m_twin   = std::make_shared<TwinClient>(m_http, twin_url);
        m_model.clear();
        m_snap.address      = client->endpoint().base_url;
        m_snap.twin_url     = twin_url;
        m_snap.link         = LinkState::connecting;
        m_snap.link_message.clear();
        m_snap.reachable = false;
        m_snap.status    = PrinterStatus();
        m_snap.webcams.clear();
        touch();
    }
    add_log("connect " + client->endpoint().base_url);

    // The thread is no longer joined by disconnect() (see there), so a newer session can start while it still
    // runs. Everything it writes is therefore checked against its session under the mutex.
    auto done      = std::make_shared<std::atomic<bool>>(false);
    m_connect_done = done;
    m_connect_thread = std::thread([this, session, client, done]() {
        struct Finish
        {
            std::shared_ptr<std::atomic<bool>> flag;
            ~Finish() { *flag = true; }
        } finish{done};
        std::vector<std::string> objects;
        {
            std::lock_guard<std::mutex> lock(m_mutex);
            if (session != m_session)
                return;
            objects = hub_subscription(m_model.names().subscription(), {});
        }
        auto info = client->server_info();
        {
            std::lock_guard<std::mutex> lock(m_mutex);
            if (session != m_session)
                return;
            m_snap.reachable = info.ok;
            if (info.ok) {
                m_snap.moonraker_version = info.value.value("moonraker_version", "");
                m_model.set_klippy_state(info.value.value("klippy_state", ""), {});
            } else
                m_snap.link_message = std::string(error_kind_name(info.kind)) + ": " + info.message;
            touch();
        }
        if (!info.ok)
            add_log(std::string("printer not reachable (") + error_kind_name(info.kind) + "): " + info.message);
        if (info.ok) {
            if (auto p = client->printer_info(); p.ok) {
                std::lock_guard<std::mutex> lock(m_mutex);
                if (session == m_session)
                    m_snap.hostname = p.value.value("hostname", "");
            }
            if (auto l = client->objects_list(); l.ok) {
                std::lock_guard<std::mutex> lock(m_mutex);
                if (session == m_session)
                    objects = hub_subscription(m_model.names().subscription(), l.value);
            }
            if (session != m_session)
                return;
            if (auto q = client->query(objects); q.ok && q.value.contains("status") && session == m_session)
                on_status(q.value["status"], q.value.value("eventtime", 0.0));
            if (auto cams = client->webcams(); cams.ok) {
                std::lock_guard<std::mutex> lock(m_mutex);
                if (session == m_session) {
                    m_snap.webcams = cams.value;
                    touch();
                }
            }
        }
        if (session != m_session)
            return;
        // Live status; the stream keeps retrying while the printer is offline.
        auto stream = std::make_unique<StatusStream>(
            client->endpoint(), objects,
            [this, session](const json &st, double t, bool) {
                if (session == m_session)
                    on_status(st, t);
            },
            [this, session](LinkState s, const std::string &msg) {
                if (session == m_session)
                    on_link(s, msg);
            });
        stream->start();
        {
            std::lock_guard<std::mutex> lock(m_mutex);
            if (session == m_session) { // disconnect() counts the session up under this mutex
                m_stream = std::move(stream);
                return;
            }
        }
        stream->stop(); // overtaken while the stream started; not under the mutex, its callbacks take it
    });
    check_twin();
}

void HubConnection::retire_connect_thread(bool wait)
{
    if (m_connect_thread.joinable())
        m_retired.push_back({std::move(m_connect_thread), m_connect_done});
    for (auto it = m_retired.begin(); it != m_retired.end();) {
        if (wait || it->done->load()) {
            it->thread.join();
            it = m_retired.erase(it);
        } else
            ++it;
    }
}

void HubConnection::disconnect()
{
    std::unique_ptr<StatusStream> stream;
    {
        std::lock_guard<std::mutex> lock(m_mutex);
        ++m_session; // under the mutex: the connect thread installs its stream only for its own session
        stream = std::move(m_stream);
    }
    // Not joined here any more. This runs on the GUI thread (button "Verbinden", the address watch of the hub
    // panel every 500 ms, the printer choice), and the connect thread may sit in a request to a printer that
    // accepts the connection and does not answer. Measured 2026-12-20: the window stood still for 3 s on a
    // second "Verbinden" one second after the first (request timeout 4 s). The thread sees the new session
    // after its request and ends by itself.
    retire_connect_thread(false);
    if (stream)
        stream->stop();
    std::lock_guard<std::mutex> lock(m_mutex);
    if (m_snap.link != LinkState::stopped) {
        m_snap.link = LinkState::stopped;
        m_snap.log.push_back(clock_now() + "  disconnected");
    }
    m_snap.reachable = false;
    touch();
}

bool HubConnection::connected_or_connecting() const
{
    std::lock_guard<std::mutex> lock(m_mutex);
    return m_snap.link != LinkState::stopped;
}

void HubConnection::on_status(const json &st, double t)
{
    std::lock_guard<std::mutex> lock(m_mutex);
    m_model.apply(st, t);
    m_snap.status = m_model.status();
    touch();
}

void HubConnection::on_link(LinkState s, const std::string &msg)
{
    std::string logline;
    {
        std::lock_guard<std::mutex> lock(m_mutex);
        if (msg == "notify_klippy_shutdown")
            m_model.set_klippy_state("shutdown", "Klipper shutdown");
        else if (msg == "notify_klippy_disconnected")
            m_model.set_klippy_state("disconnected", "Klippy disconnected");
        else if (msg == "notify_klippy_ready")
            m_model.set_klippy_state("ready", {});
        m_snap.status = m_model.status();
        if (s != m_snap.link || msg.rfind("notify_", 0) == 0)
            logline = std::string(link_state_name(s)) + (msg.empty() ? "" : ": " + msg);
        if (s == LinkState::connected)
            m_snap.reachable = true;
        m_snap.link         = s;
        m_snap.link_message = msg;
        touch();
    }
    if (!logline.empty())
        add_log(logline);
}

void HubConnection::check_twin()
{
    if (m_twin_busy.exchange(true))
        return;
    if (m_twin_thread.joinable())
        m_twin_thread.join();
    std::shared_ptr<TwinClient> twin;
    {
        std::lock_guard<std::mutex> lock(m_mutex);
        twin = m_twin;
    }
    if (!twin) {
        m_twin_busy = false;
        return;
    }
    m_twin_thread = std::thread([this, twin]() {
        auto h = twin->health();
        {
            std::lock_guard<std::mutex> lock(m_mutex);
            m_snap.twin_ok      = h.ok && h.value.value("ok", false);
            m_snap.twin_message = h.ok ? "d5x-twin " + h.value.value("version", "?") : std::string(error_kind_name(h.kind)) + ": " + h.message;
            touch();
        }
        m_twin_busy = false;
    });
}

nlohmann::json HubConnection::raw_status() const
{
    std::lock_guard<std::mutex> lock(m_mutex);
    return m_model.raw();
}

void HubConnection::refresh_info()
{
    check_twin();
    if (m_info_busy.exchange(true))
        return;
    if (m_info_thread.joinable())
        m_info_thread.join();
    std::shared_ptr<MoonrakerClient> client;
    unsigned                         session = 0;
    {
        std::lock_guard<std::mutex> lock(m_mutex);
        if (m_snap.link == LinkState::connected)
            client = m_client;
        session = m_session;
    }
    if (!client) {
        m_info_busy = false;
        return;
    }
    m_info_thread = std::thread([this, client, session]() {
        auto cams = client->webcams();
        auto info = client->printer_info();
        {
            std::lock_guard<std::mutex> lock(m_mutex);
            if (session == m_session) {
                if (cams.ok)
                    m_snap.webcams = cams.value;
                if (info.ok)
                    m_snap.hostname = info.value.value("hostname", "");
                touch();
            }
        }
        m_info_busy = false;
    });
}

HubSnapshot HubConnection::snapshot() const
{
    std::lock_guard<std::mutex> lock(m_mutex);
    return m_snap;
}

std::shared_ptr<MoonrakerClient> HubConnection::client() const
{
    std::lock_guard<std::mutex> lock(m_mutex);
    return m_client;
}

std::shared_ptr<TwinClient> HubConnection::twin() const
{
    std::lock_guard<std::mutex> lock(m_mutex);
    return m_twin;
}

Endpoint HubConnection::endpoint() const
{
    std::lock_guard<std::mutex> lock(m_mutex);
    return m_client ? m_client->endpoint() : Endpoint{};
}

} // namespace gui
} // namespace hub
} // namespace D5X
} // namespace Slic3r
