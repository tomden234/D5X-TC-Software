// D5XSlicer (D5X-TC) - printer hub (AP2): one camera picture from Moonraker's webcam list.
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
//
// MJPEG streams (mjpegstreamer, ustreamer, camera-streamer MJPEG) are shown as <img> in a web view;
// WebRTC/HLS/iframe services load their own page. Obico reads the same streams on the printer's
// mini PC (R1-F15, both cameras); the slicer only displays them.
#pragma once

#include "d5x/printer_hub/HubCore.hpp"

#include <wx/panel.h>

class wxStaticText;
class wxWebView;

namespace Slic3r {
namespace D5X {
namespace hub {
namespace gui {

class CameraView : public wxPanel
{
public:
    CameraView(wxWindow *parent, const wxString &placeholder_title);

    // Shows `cam` (stream URL already resolved). Same camera/URL again = no reload.
    void show_camera(const Webcam &cam, const std::string &stream_url);
    void clear(const wxString &reason);

    static std::string html_for(const Webcam &cam, const std::string &stream_url);
    static bool        is_mjpeg(const std::string &service);

private:
    wxStaticText *m_title{nullptr};
    wxStaticText *m_info{nullptr};
    wxWebView    *m_web{nullptr};
    std::string   m_current;
};

} // namespace gui
} // namespace hub
} // namespace D5X
} // namespace Slic3r
