// "Bambu" tab: what the connected Bambu Lab printer (X2D, H2D, ...) reports: nozzles and the filament in its AMS units.
// Read-only, repainted once a second from the device manager; shows a hint while no printer is connected.
#include "PrinterHubPanel.hpp"

#include "slic3r/GUI/DeviceCore/DevFilaSystem.h"
#include "slic3r/GUI/DeviceCore/DevNozzleSystem.h"
#include "slic3r/GUI/DeviceCore/DevManager.h"
#include "slic3r/GUI/DeviceManager.hpp"
#include "slic3r/GUI/MainFrame.hpp"
#include "slic3r/GUI/ConnectPrinter.hpp"
#include "slic3r/GUI/GUI_App.hpp"
#include "slic3r/GUI/I18N.hpp"
#include "slic3r/GUI/Notebook.hpp"

#include <wx/dcbuffer.h>
#include <wx/panel.h>
#include <wx/timer.h>

#include <vector>

namespace Slic3r { namespace D5X { namespace hub { namespace gui {
namespace {

struct Tray { wxString label, type; wxColour col; int remain; bool filled; };
struct Unit { wxString name; std::vector<Tray> trays; };
struct Snapshot
{
    bool                                  has_obj = false, connected = false;
    wxString                              name;
    std::vector<std::pair<wxString, wxString>> nozzles; // position, description
    std::vector<Unit>                     units;
    bool operator==(const Snapshot &o) const
    {
        if (has_obj != o.has_obj || connected != o.connected || name != o.name || nozzles != o.nozzles || units.size() != o.units.size())
            return false;
        for (size_t i = 0; i < units.size(); ++i) {
            if (units[i].name != o.units[i].name || units[i].trays.size() != o.units[i].trays.size())
                return false;
            for (size_t j = 0; j < units[i].trays.size(); ++j) {
                const Tray &a = units[i].trays[j], &b = o.units[i].trays[j];
                if (a.label != b.label || a.type != b.type || a.col != b.col || a.remain != b.remain || a.filled != b.filled)
                    return false;
            }
        }
        return true;
    }
};

Snapshot read_printer()
{
    Snapshot s;
    GUI::GUI_App &app = GUI::wxGetApp();
    DeviceManager *dev = app.getDeviceManager();
    MachineObject *obj = dev ? dev->get_selected_machine() : nullptr;
    if (obj == nullptr)
        return s;
    s.has_obj   = true;
    s.connected = obj->is_online() && obj->is_connected();
    s.name      = wxString::FromUTF8(obj->get_dev_name());
    if (DevNozzleSystem *ns = obj->GetNozzleSystem()) {
        const auto &ext = ns->GetExtNozzles();
        for (const auto &kv : ext) {
            const DevNozzle &n = kv.second;
            wxString pos = ext.size() > 1 ? (n.AtLeftExtruder() ? _L("Left nozzle") : _L("Right nozzle")) : _L("Nozzle");
            s.nozzles.emplace_back(pos, n.GetNozzleDiameter() > 0 ? n.GetNozzleDiameterStr() + " · " + n.GetNozzleTypeStr() + " · " + n.GetNozzleFlowTypeStr() : _L("not read yet"));
        }
    }
    if (auto fs = obj->GetFilaSystem()) {
        int idx = 0;
        for (auto &kv : fs->GetAmsList()) {
            DevAms *ams = kv.second;
            if (ams == nullptr)
                continue;
            Unit u;
            u.name = wxString::Format("AMS %d", ++idx);
            for (auto &tk : ams->GetTrays()) {
                const DevAmsTray *t = tk.second;
                if (t == nullptr)
                    continue;
                u.trays.push_back({wxString::FromUTF8(tk.first), wxString::FromUTF8(t->m_fila_type), t->wx_color, t->remain, t->is_exists && !t->is_slot_placeholder});
            }
            s.units.push_back(std::move(u));
        }
    }
    return s;
}

class BambuInfoPanel : public wxPanel
{
public:
    explicit BambuInfoPanel(wxWindow *parent) : wxPanel(parent, wxID_ANY), m_timer(this)
    {
        SetBackgroundStyle(wxBG_STYLE_PAINT);
        Bind(wxEVT_PAINT, [this](wxPaintEvent &) { paint(); });
        Bind(wxEVT_ERASE_BACKGROUND, [](wxEraseEvent &) {});
        Bind(wxEVT_SIZE, [this](wxSizeEvent &e) { Refresh(false); e.Skip(); });
        Bind(wxEVT_TIMER, [this](wxTimerEvent &) {
            Snapshot s = read_printer();
            if (!(s == m_snap)) { m_snap = std::move(s); Refresh(false); }
        });
        Bind(wxEVT_LEFT_UP, [this](wxMouseEvent &e) {
            if (m_snap.has_obj && !m_snap.connected && m_btn.Contains(e.GetPosition()))
                CallAfter([] {
                    DeviceManager *dev = GUI::wxGetApp().getDeviceManager();
                    MachineObject *obj = dev ? dev->get_selected_machine() : nullptr;
                    if (obj == nullptr)
                        return;
                    GUI::ConnectPrinterDialog dlg(GUI::wxGetApp().mainframe, wxID_ANY, _L("Input access code"));
                    dlg.set_machine_object(obj); // Tom types the code himself
                    dlg.ShowModal();
                });
        });
        m_timer.Start(1000);
    }

private:
    wxRect   m_btn;
    wxTimer  m_timer;
    Snapshot m_snap;

    void paint()
    {
        wxAutoBufferedPaintDC dc(this);
        const bool     dark = GUI::wxGetApp().dark_mode();
        const wxColour bg = dark ? wxColour(0x16, 0x1d, 0x1f) : wxColour(0xf2, 0xf4, 0xf4), card = dark ? wxColour(0x2d, 0x36, 0x39) : *wxWHITE,
                       fg = dark ? wxColour(225, 232, 232) : wxColour(30, 40, 40), sub = dark ? wxColour(160, 175, 175) : wxColour(100, 112, 112), teal(0, 150, 136);
        dc.SetBackground(wxBrush(bg));
        dc.Clear();
        const int m = FromDIP(16), w = GetClientSize().x - 2 * m;
        int       y = m;
        dc.SetFont(GetFont().Scaled(1.4).Bold());
        dc.SetTextForeground(fg);
        m_btn = wxRect();
        if (!m_snap.connected) {
            dc.DrawText(m_snap.has_obj ? m_snap.name + " – " + _L("not connected") : _L("No Bambu Lab printer connected"), m, y);
            dc.SetFont(GetFont());
            dc.SetTextForeground(sub);
            dc.DrawText(m_snap.has_obj ? _L("The access code is missing. Without it the slicer cannot read nozzles or AMS.") :
                                          _L("Pick a Bambu Lab printer in the printer list. Nozzles and AMS appear here."), m, y + FromDIP(34));
            if (m_snap.has_obj) {
                m_btn = wxRect(m, y + FromDIP(70), FromDIP(220), FromDIP(40));
                dc.SetPen(*wxTRANSPARENT_PEN);
                dc.SetBrush(wxBrush(teal));
                dc.DrawRoundedRectangle(m_btn, FromDIP(6));
                dc.SetFont(GetFont().Bold());
                dc.SetTextForeground(*wxWHITE);
                const wxString t = _L("Enter access code");
                const wxSize   ts = dc.GetTextExtent(t);
                dc.DrawText(t, m_btn.x + (m_btn.width - ts.x) / 2, m_btn.y + (m_btn.height - ts.y) / 2);
            }
            return;
        }
        dc.DrawText(m_snap.name, m, y);
        y += FromDIP(44);
        auto section = [&](const wxString &t) {
            dc.SetFont(GetFont().Bold());
            dc.SetTextForeground(sub);
            dc.DrawText(t, m, y);
            y += FromDIP(24);
        };
        section(_L("Nozzles"));
        for (const auto &n : m_snap.nozzles) {
            const wxRect r(m, y, w, FromDIP(38));
            dc.SetPen(wxPen(wxColour(70, 82, 85), 1));
            dc.SetBrush(wxBrush(card));
            dc.DrawRoundedRectangle(r, FromDIP(6));
            dc.SetFont(GetFont().Bold());
            dc.SetTextForeground(fg);
            dc.DrawText(n.first, r.x + FromDIP(12), r.y + FromDIP(10));
            dc.SetFont(GetFont());
            dc.DrawText(n.second, r.x + FromDIP(150), r.y + FromDIP(10));
            y += FromDIP(44);
        }
        if (m_snap.nozzles.empty()) {
            dc.SetFont(GetFont());
            dc.SetTextForeground(sub);
            dc.DrawText(_L("not read yet"), m, y);
            y += FromDIP(30);
        }
        y += FromDIP(10);
        for (const Unit &u : m_snap.units) {
            section(u.name);
            const int n = int(u.trays.size()), gap = FromDIP(8), cw = std::max(FromDIP(60), (w - gap * (std::max(n, 1) - 1)) / std::max(n, 1)), ch = FromDIP(54);
            for (int i = 0; i < n; ++i) {
                const Tray &t = u.trays[size_t(i)];
                const wxRect r(m + i * (cw + gap), y, cw, ch);
                dc.SetPen(wxPen(wxColour(70, 82, 85), 1));
                dc.SetBrush(wxBrush(t.filled ? t.col : card));
                dc.DrawRoundedRectangle(r, FromDIP(8));
                dc.SetFont(GetFont().Bold());
                const bool light = t.filled && (t.col.Red() * 299 + t.col.Green() * 587 + t.col.Blue() * 114) > 140000;
                dc.SetTextForeground(t.filled ? (light ? *wxBLACK : *wxWHITE) : sub);
                dc.DrawText(t.filled ? t.type : _L("empty"), r.x + FromDIP(10), r.y + FromDIP(8));
                dc.SetFont(GetFont().Smaller());
                if (t.filled)
                    dc.DrawText(wxString::Format("%d %%", t.remain), r.x + FromDIP(10), r.y + FromDIP(30));
            }
            y += ch + FromDIP(18);
        }
        if (m_snap.units.empty()) {
            dc.SetFont(GetFont());
            dc.SetTextForeground(sub);
            dc.DrawText(_L("No AMS detected"), m, y);
        }
    }
};

} // namespace

void add_bambu_info_tab(::Notebook *book)
{
    if (book == nullptr)
        return;
    book->InsertPage(book->PositionAfter({"d5x_draw", "monitor_web", "monitor", "preview"}), "d5x_bambu_info", new BambuInfoPanel(book), _L("Bambu"), "d5x_tab_hub");
}

}}}} // namespace Slic3r::D5X::hub::gui
