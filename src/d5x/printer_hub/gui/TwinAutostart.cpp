// D5XSlicer (D5X-TC) - digital twin autostart, see TwinAutostart.hpp.
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
#include "TwinAutostart.hpp"
#include "HubText.hpp"
#include "../HttpTransport.hpp"

#include "libslic3r/AppConfig.hpp"
#include "libslic3r/PresetBundle.hpp"
#include "libslic3r/PrintConfig.hpp"
#include "slic3r/GUI/GUI_App.hpp"
#include "slic3r/GUI/NotificationManager.hpp"
#include "slic3r/GUI/Plater.hpp"
#include "slic3r/GUI/PrinterWebView.hpp"

#include <boost/log/trivial.hpp>

#include <wx/filename.h>
#include <wx/timer.h>
#include <wx/utils.h>

#include <atomic>
#include <chrono>
#include <memory>
#include <string>
#include <thread>

namespace Slic3r {
namespace D5X {
namespace hub {
namespace gui {

namespace {

constexpr const char *INFO_URL = "http://127.0.0.1:7125/server/info";

enum class State { probing, absent, launched, ready, done };

// Shared with the worker thread. The thread touches nothing else (no wxWidgets, no application
// object), so it may simply be left behind when the program ends.
struct Probe
{
    std::atomic<State> state{State::probing};
    std::atomic<bool>  timed_out{false};
};

// Something listens unless the connection itself fails.
bool listening()
{
    HttpRequest request;
    request.url             = INFO_URL;
    request.connect_timeout = std::chrono::seconds(3);
    request.timeout         = std::chrono::seconds(2);
    const auto result       = BeastHttp().perform(request);
    return result.ok || result.kind != ErrorKind::offline;
}

bool answering()
{
    HttpRequest request;
    request.url             = INFO_URL;
    request.connect_timeout = std::chrono::seconds(1);
    request.timeout         = std::chrono::seconds(2);
    return BeastHttp().perform(request).ok;
}

void watch(std::shared_ptr<Probe> probe)
{
    if (listening()) {
        probe->state = State::done;
        return;
    }
    probe->state = State::absent;
    // the UI thread starts the script
    while (probe->state == State::absent)
        std::this_thread::sleep_for(std::chrono::milliseconds(100));
    if (probe->state != State::launched)
        return;
    const auto end = std::chrono::steady_clock::now() + std::chrono::seconds(45);
    while (std::chrono::steady_clock::now() < end) {
        if (answering()) {
            probe->state = State::ready;
            return;
        }
        std::this_thread::sleep_for(std::chrono::milliseconds(500));
    }
    probe->timed_out = true;
    probe->state     = State::done;
}

bool printer_is_local_twin()
{
    const PresetBundle *bundle = GUI::wxGetApp().preset_bundle;
    if (bundle == nullptr)
        return false;
    const auto *option = const_cast<PresetBundle *>(bundle)->printers.get_edited_preset().config.option<ConfigOptionString>("print_host");
    if (option == nullptr)
        return false;
    std::string host = option->value;
    if (host.rfind("http://", 0) == 0)
        host.erase(0, 7);
    while (!host.empty() && (host.back() == '/' || host.back() == ' '))
        host.pop_back();
    return host == "127.0.0.1:7125" || host == "localhost:7125";
}

void notify(const wxString &message)
{
    if (GUI::Plater *plater = GUI::wxGetApp().plater())
        plater->get_notification_manager()->push_notification(std::string(message.utf8_str()));
}

// Same folder and Python as the "Cameras" and "Endurance run" buttons (ServiceDialog.cpp).
bool launch()
{
    wxString dir;
    if (!wxGetEnv("D5X_TWIN_DIR", &dir) || dir.empty())
        dir = wxString::FromUTF8(GUI::wxGetApp().app_config->get("d5x_twin_dir"));
    if (dir.empty())
        dir = "C:\\dev\\d5x-twin";
    const wxString script = dir + "\\tools\\twin_app.ps1";
    if (!wxFileName::FileExists(script)) {
        BOOST_LOG_TRIVIAL(info) << "D5X twin autostart: script not found: " << script.utf8_str();
        return false;
    }
    wxExecuteEnv env;
    env.cwd = dir;
    wxGetEnvMap(&env.env);
    wxString py;
    if (!wxGetEnv("D5X_PYTHON", &py) || py.empty()) {
        py = wxString::FromUTF8(GUI::wxGetApp().app_config->get("d5x_python"));
        if (!py.empty())
            env.env["D5X_PYTHON"] = py;
    }
    const wxString command = wxString::Format("powershell.exe -NoProfile -NonInteractive -WindowStyle Hidden -File \"%s\" -NurDienst", script);
    const bool     started = wxExecute(command, wxEXEC_ASYNC | wxEXEC_HIDE_CONSOLE, nullptr, &env) != 0;
    BOOST_LOG_TRIVIAL(info) << "D5X twin autostart: " << (started ? "started " : "could not start ") << script.utf8_str();
    return started;
}

// Follows the worker from the UI thread.
class Watcher : public wxTimer
{
public:
    void begin()
    {
        if (m_probe)
            return;
        m_probe = std::make_shared<Probe>();
        std::thread(watch, m_probe).detach();
        Start(200);
    }

    void Notify() override
    {
        if (!m_probe || GUI::wxGetApp().is_closing())
            return finish();
        switch (m_probe->state.load()) {
        case State::absent:
            if (launch())
                m_probe->state = State::launched;
            else {
                notify(tr("The digital twin could not be started."));
                finish();
            }
            break;
        case State::ready:
            GUI::PrinterWebView::d5x_reload_if_offline();
            finish();
            break;
        case State::done:
            if (m_probe->timed_out)
                notify(tr("The digital twin could not be started."));
            finish();
            break;
        default: break;
        }
    }

private:
    void finish()
    {
        Stop();
        if (m_probe && (m_probe->state == State::absent || m_probe->state == State::probing))
            m_probe->state = State::done; // lets a waiting worker end
        m_probe.reset();
    }

    std::shared_ptr<Probe> m_probe;
};

} // namespace

void ensure_twin_running()
{
#ifdef _WIN32
    if (GUI::wxGetApp().is_closing() || !printer_is_local_twin())
        return;
    // never deleted: a timer must not be destroyed after wxWidgets has shut down
    static Watcher *watcher = new Watcher();
    watcher->begin();
#endif
}

} // namespace gui
} // namespace hub
} // namespace D5X
} // namespace Slic3r
