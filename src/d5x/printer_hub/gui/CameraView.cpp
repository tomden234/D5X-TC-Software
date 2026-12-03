// D5XSlicer (D5X-TC) - printer hub (AP2): one camera picture from Moonraker's webcam list.
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
#include "CameraView.hpp"
#include "HubText.hpp"

#include "slic3r/GUI/Widgets/WebView.hpp"

#include <wx/sizer.h>
#include <wx/stattext.h>
#include <wx/webview.h>

namespace Slic3r {
namespace D5X {
namespace hub {
namespace gui {

CameraView::CameraView(wxWindow *parent, const wxString &placeholder_title) : wxPanel(parent, wxID_ANY)
{
    SetBackgroundColour(wxColour(28, 30, 32));
    auto *s = new wxBoxSizer(wxVERTICAL);
    m_title = new wxStaticText(this, wxID_ANY, placeholder_title);
    m_title->SetForegroundColour(*wxWHITE);
    m_title->SetFont(m_title->GetFont().Bold());
    m_info = new wxStaticText(this, wxID_ANY, tr("No camera"));
    m_info->SetForegroundColour(wxColour(200, 200, 200));
    s->Add(m_title, 0, wxALL, 6);
    s->Add(m_info, 1, wxALL | wxEXPAND, 6);
    SetSizer(s);
    SetMinSize(FromDIP(wxSize(240, 160)));
}

bool CameraView::is_mjpeg(const std::string &service)
{
    return service.empty() || service.find("mjpeg") != std::string::npos || service == "ustreamer" || service == "uv4l-mjpeg";
}

std::string CameraView::html_for(const Webcam &cam, const std::string &url)
{
    std::string transform;
    if (cam.rotation != 0)
        transform += "rotate(" + std::to_string(cam.rotation) + "deg) ";
    if (cam.flip_horizontal)
        transform += "scaleX(-1) ";
    if (cam.flip_vertical)
        transform += "scaleY(-1) ";
    // The URL comes from the printer's webcam list; quotes are escaped so it cannot leave the attribute.
    std::string safe;
    for (char c : url) {
        if (c == '"')
            safe += "%22";
        else if (c == '<')
            safe += "%3C";
        else if (c == '>')
            safe += "%3E";
        else
            safe += c;
    }
    return "<!doctype html><html><head><meta charset=\"utf-8\"><style>html,body{margin:0;height:100%;background:#1c1e20;"
           "overflow:hidden}img{width:100%;height:100%;object-fit:contain;transform:" +
           (transform.empty() ? std::string("none") : transform) + "}</style></head><body><img src=\"" + safe +
           "\" alt=\"\"></body></html>";
}

void CameraView::show_camera(const Webcam &cam, const std::string &url)
{
    const std::string key = cam.name + "|" + url + "|" + cam.service;
    m_title->SetLabel(wxString::FromUTF8(cam.name.empty() ? std::string("Camera") : cam.name));
    if (key == m_current)
        return;
    m_current = key;
    if (m_web == nullptr) {
        m_web = WebView::CreateWebView(this, "about:blank");
        if (m_web != nullptr) {
            GetSizer()->Replace(m_info, m_web);
            m_info->Hide();
            Layout();
        }
    }
    if (m_web == nullptr) {
        m_info->SetLabel(tr("Web view not available. Stream:") + "\n" + wxString::FromUTF8(url));
        return;
    }
    if (is_mjpeg(cam.service))
        m_web->SetPage(wxString::FromUTF8(html_for(cam, url)), "");
    else
        WebView::LoadUrl(m_web, wxString::FromUTF8(url));
}

void CameraView::clear(const wxString &reason)
{
    m_current.clear();
    if (m_web != nullptr)
        m_web->SetPage("<html><body style=\"background:#1c1e20;color:#c8c8c8;font-family:sans-serif;font-size:13px\">" +
                           reason + "</body></html>",
                       "");
    m_info->SetLabel(reason);
}

} // namespace gui
} // namespace hub
} // namespace D5X
} // namespace Slic3r
