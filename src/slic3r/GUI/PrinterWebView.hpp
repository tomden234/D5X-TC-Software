#ifndef slic3r_PrinterWebView_hpp_
#define slic3r_PrinterWebView_hpp_


#include "wx/artprov.h"
#include "wx/cmdline.h"
#include "wx/notifmsg.h"
#include "wx/settings.h"
#include <wx/setup.h>
#include <wx/event.h>
#include <wx/webview.h>
#include <wx/string.h>

#if wxUSE_WEBVIEW_EDGE
#include "wx/msw/webview_edge.h"
#endif

#include "wx/webviewarchivehandler.h"
#include "wx/webviewfshandler.h"
#include "wx/numdlg.h"
#include "wx/infobar.h"
#include "wx/filesys.h"
#include "wx/fs_arc.h"
#include "wx/fs_mem.h"
#include "wx/stdpaths.h"
#include <wx/panel.h>
#include <wx/tbarbase.h>
#include "wx/textctrl.h"
#include <wx/timer.h>
#include <memory>
#include "Lazy.hpp"
#include "libslic3r/PrintConfig.hpp"


namespace Slic3r {
namespace GUI {

class PrinterWebViewHandler;


class PrinterWebView : public wxPanel, public LazyInstance<PrinterWebView> {
public:
    PrinterWebView(wxWindow *parent);
    virtual ~PrinterWebView();

    void load_url(wxString& url, wxString apikey = "");
    void UpdateState();
    void OnClose(wxCloseEvent& evt);
    void OnError(wxWebViewEvent& evt);
    void OnLoaded(wxWebViewEvent& evt);
    void OnNewWindow(wxWebViewEvent& evt);
    void OnScriptMessage(wxWebViewEvent& evt);
    void reload();
    void update_mode();

    bool Show(bool show = true) override;

#ifdef D5X_ENABLE
    // D5X: hands one raw 3D mouse HID report to the device page while it is on screen, as
    // window.d5xSpaceMouse([tx,ty,tz],[rx,ry,rz]) (the D5X twin page steers its 3D view with it;
    // WebView2 offers no WebHID device chooser). Returns true when the page took it.
    static bool d5x_forward_spacemouse(const unsigned char *data, int length);
    // D5X: loads the printer page again if it has not loaded yet (the twin has just been started).
    static void d5x_reload_if_offline();
#endif

private:
    friend class PrinterWebViewHandler;

    void SendAPIKey();
    void create_browser();
    void reset_browser();

    wxWebView* m_browser;
    long m_zoomFactor;
    wxString m_apikey;
    bool m_apikey_sent;
    // Last url passed to load_url(), reloaded after reset_browser().
    wxString m_url;
    wxString m_url_deferred;
    // Host type the page was loaded for; it selects the handler, so a change needs a reload.
    PrintHostType m_host_type{htOctoPrint};
    // True once the page for m_url has finished loading in m_browser.
    bool m_url_loaded{false};
    std::unique_ptr<PrinterWebViewHandler> m_handler;
    bool m_reset_on_show{false};
#ifdef D5X_ENABLE
    // D5X: the printer page is loaded again every few seconds while the printer is offline,
    // so the device tab connects by itself once the printer (or the twin's phantom printer) is up.
    wxTimer m_d5x_retry;
    bool    m_d5x_retry_bound{false};
#endif

    // DECLARE_EVENT_TABLE()
};

} // GUI
} // Slic3r

#endif /* slic3r_Tab_hpp_ */
