// D5XSlicer (DTC) - tab "Toolheads", see ToolheadsPanel.hpp.
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
#include "ToolheadsPanel.hpp"
#include "DetailSwitch.hpp"

#include "libslic3r/Utils.hpp"
#include "slic3r/GUI/GUI.hpp"
#include "slic3r/GUI/GUI_App.hpp"
#include "slic3r/GUI/I18N.hpp"
#include "slic3r/GUI/MainFrame.hpp"
#include "slic3r/GUI/NotificationManager.hpp"
#include "slic3r/GUI/Notebook.hpp"
#include "slic3r/GUI/Plater.hpp"
#include "slic3r/GUI/Widgets/WebView.hpp"

#include <boost/filesystem/path.hpp>
#include <boost/log/trivial.hpp>

#include <wx/sizer.h>
#include <wx/weakref.h>
#include <wx/webview.h>

#include <cstdlib>

namespace Slic3r { namespace D5X { namespace Toolheads {

ToolheadsPanel::ToolheadsPanel(wxWindow *parent) : wxPanel(parent, wxID_ANY), m_timer(this)
{
    SetSizer(new wxBoxSizer(wxVERTICAL));
    Bind(wxEVT_TIMER, [this](wxTimerEvent &) { on_tick(); }, m_timer.GetId());
    m_timer.Start(500);
}

ToolheadsPanel::~ToolheadsPanel() { m_timer.Stop(); }

void ToolheadsPanel::auto_detect()
{
    if (!m_bridge)
        m_bridge = std::make_unique<ToolheadsBridge>();
    const std::string key = m_bridge->auto_key();
    if (key.empty())
        return;
    if (key != m_auto_seen) { // wait until the plate stays like this for a moment
        m_auto_seen = key;
        return;
    }
    if (key == m_auto_done)
        return;
    m_auto_done = key;
    const ToolheadsBridge::AutoResult found = m_bridge->auto_analyse();
    GUI::Plater *plater = GUI::wxGetApp().plater();
    if (found.proposals == 0 || plater == nullptr || plater->get_notification_manager() == nullptr)
        return;
    const wxString text = wxString::Format(found.fine_details ? _L("Detail detection: fine details found. Suggestions for nozzles and supports: %d.") :
                                                                _L("Detail detection: suggestions for nozzles and supports: %d."),
                                           found.proposals);
    plater->get_notification_manager()->push_notification(GUI::NotificationType::CustomNotification,
                                                          GUI::NotificationManager::NotificationLevel::HintNotificationLevel,
                                                          text.utf8_string(), _u8L("Show suggestions"), [](wxEvtHandler *) {
                                                              GUI::wxGetApp().CallAfter([] {
                                                                  if (GUI::wxGetApp().mainframe != nullptr)
                                                                      GUI::wxGetApp().mainframe->select_tab(wxString(ToolheadsPanel::TAB_ID));
                                                              });
                                                              return true;
                                                          });
}

void ToolheadsPanel::on_tick()
{
    if (GUI::wxGetApp().is_recreating_gui())
        return;
    // detail detection off (DetailSwitch.hpp): no bridge, no key, no analysis in the UI thread
    if (++m_ticks % 4 == 0 && detail_detection_on()) { // every two seconds
        try {
            auto_detect();
        } catch (const std::exception &e) {
            BOOST_LOG_TRIVIAL(error) << "D5X detail detection: " << e.what();
        }
    }
    if (!IsShownOnScreen())
        return;
    if (m_view == nullptr)
        create_view(); // built on the first visit, not at start-up
    else if (m_page_ready)
        push_state();
}

void ToolheadsPanel::create_view()
{
    const wxString url = GUI::file_url_from_path(boost::filesystem::path(resources_dir()) / "d5x/web/toolheads.html");
    m_view             = WebView::CreateWebView(this, url);
    if (m_view == nullptr)
        return;
    if (!m_bridge)
        m_bridge = std::make_unique<ToolheadsBridge>();
    m_view->Bind(wxEVT_WEBVIEW_SCRIPT_MESSAGE_RECEIVED, &ToolheadsPanel::on_script_message, this);
    GetSizer()->Add(m_view, 1, wxEXPAND);
    Layout();
}

void ToolheadsPanel::on_script_message(wxWebViewEvent &event)
{
    // Handled after the web view's callback returned: commands may open dialogs.
    const std::string     text = event.GetString().utf8_string();
    wxWeakRef<wxWindow>   self(this);
    GUI::wxGetApp().CallAfter([self, this, text] {
        if (self)
            handle(text);
    });
}

void ToolheadsPanel::handle(const std::string &text)
{
    const nlohmann::json message = nlohmann::json::parse(text, nullptr, false);
    if (!m_bridge || !message.is_object() || message.value("d5x", std::string()) != "toolheads")
        return;
    if (message.value("cmd", std::string()) == "ready") {
        m_page_ready = true;
        m_last_state.clear();
    } else
        m_bridge->handle(message);
    push_state();
}

void ToolheadsPanel::push_state()
{
    if (m_view == nullptr || !m_bridge || !m_page_ready)
        return;
    std::string state;
    try {
        const nlohmann::json s = m_bridge->state();
        if (s.empty())
            return;
        state = s.dump(-1, ' ', true, nlohmann::json::error_handler_t::replace);
    } catch (const std::exception &e) {
        BOOST_LOG_TRIVIAL(error) << "D5X toolheads state: " << e.what();
        return;
    }
    if (state == m_last_state)
        return;
    m_last_state = state;
    WebView::RunScript(m_view, wxString::FromUTF8("window.d5xToolheads && window.d5xToolheads.receive(" + state + ");"));
}

void insert_toolheads_tab(::Notebook *book, std::size_t position)
{
    if (book == nullptr || book->FindPageByName(ToolheadsPanel::TAB_ID) != wxNOT_FOUND)
        return;
    auto *panel = new ToolheadsPanel(book);
    book->InsertPage(std::min(position, book->GetPageCount()), ToolheadsPanel::TAB_ID, panel, _L("Toolheads"), "d5x_tab_toolheads");
    // Screenshots/tests: D5X_TOOLHEADS_SELECT=1 selects the tab a few seconds after the start.
    if (const char *select = std::getenv("D5X_TOOLHEADS_SELECT"); select != nullptr && *select == '1') {
        auto *timer = new wxTimer();
        timer->Bind(wxEVT_TIMER, [timer, book](wxTimerEvent &) {
            book->SelectPageByName(ToolheadsPanel::TAB_ID);
            book->CallAfter([timer] { delete timer; });
        });
        timer->StartOnce(5000);
    }
}

}}} // namespace Slic3r::D5X::Toolheads
