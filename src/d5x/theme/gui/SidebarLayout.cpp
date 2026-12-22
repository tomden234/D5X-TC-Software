// D5XSlicer (DTC) - AP3 sidebar layout, see SidebarLayout.hpp.
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
#include "SidebarLayout.hpp"

#include "libslic3r/AppConfig.hpp"
#include "slic3r/GUI/GUI_App.hpp"
#include "slic3r/GUI/I18N.hpp"
#include "slic3r/GUI/MainFrame.hpp"
#include "slic3r/GUI/Notebook.hpp"
#include "slic3r/GUI/NotificationManager.hpp"
#include "slic3r/GUI/Tab.hpp"
#include "slic3r/GUI/ConfigWizardTypes.hpp"
#include "slic3r/GUI/DeviceCore/DevManager.h"
#include "slic3r/GUI/DeviceManager.hpp"
#include "slic3r/GUI/GLCanvas3D.hpp"
#include "slic3r/GUI/GUI_ObjectList.hpp"
#include "slic3r/GUI/Selection.hpp"
#include "libslic3r/PresetBundle.hpp"
#include "slic3r/GUI/ParamsPanel.hpp"
#include "slic3r/GUI/Plater.hpp"
#include "slic3r/GUI/Widgets/StateColor.hpp"
#include "slic3r/GUI/wxExtensions.hpp"

#include "d5x/MachineFeatures.hpp"
#include "d5x/ToolDockIds.hpp"
#include "d5x/theme/UiScale.hpp"
#include "d5x/theme/gui/ColorMode.hpp"
#include "d5x/theme/gui/SegmentedControl.hpp"
#include "d5x/toolheads/NozzleFit.hpp"
#include "d5x/toolheads/gui/NozzleFitCheck.hpp"

#include <wx/dcclient.h>
#include <wx/button.h>
#include <boost/log/trivial.hpp>
#include <wx/popupwin.h>
#include <wx/dcmemory.h>
#include <array>
#include <wx/glcanvas.h>
#include <cmath>
#include <sstream>
#include <wx/dcbuffer.h>
#include <wx/menu.h>
#include <wx/timer.h>
#include <wx/msgdlg.h>
#include <wx/panel.h>
#include <wx/scrolwin.h>
#include <wx/sizer.h>
#include <wx/utils.h>

#include <algorithm>
#include <cstdlib>
#include <functional>
#include <map>
#include <memory>
#include <string>
#include <vector>

namespace Slic3r { namespace D5X { namespace Theme {

namespace {

// Sizes in device independent pixels: distance window edge - card, card - content, card radius.
constexpr int EDGE = 6, INSET = 4, RADIUS = 4;
// Slicer extruder 1..8 sit in dock T0-T3 and T6-T9 (T4 empty, T5 pen), so the label is the dock number.
inline int dock_of(int extruder_idx) { return extruder_idx < 4 ? extruder_idx : extruder_idx + 2; }
const char   *APP_BACKGROUND = "#EFF1F0"; // token bg_app, translated for the dark theme by the theme table

void draw_card(wxWindow *win, wxDC &dc, const wxRect &rect)
{
    const wxColour panel = StateColor::darkModeColorFor(*wxWHITE);
    dc.SetPen(*wxTRANSPARENT_PEN);
    dc.SetBrush(wxBrush(panel));
    dc.DrawRoundedRectangle(rect, win->FromDIP(RADIUS));
}

void clear(wxDC &dc)
{
    dc.SetBackground(wxBrush(StateColor::darkModeColorFor(wxColour(APP_BACKGROUND))));
    dc.Clear();
}

void make_cards(wxPanel *scrolled, wxSizer *sizer, const std::vector<wxWindow *> &titles)
{
    const int margin = scrolled->FromDIP(EDGE + INSET);
    // side margins; a vertical border that already exists keeps its sides
    for (wxSizerItem *item : sizer->GetChildren()) {
        int flag = item->GetFlag();
        if (item->GetBorder() == 0)
            flag &= ~(wxTOP | wxBOTTOM);
        item->SetFlag(flag | wxLEFT | wxRIGHT);
        item->SetBorder(margin);
    }
    for (size_t i = titles.size(); i-- > 0;) {
        size_t pos = 0;
        for (wxSizerItem *item : sizer->GetChildren()) {
            if (item->GetWindow() == titles[i])
                break;
            ++pos;
        }
        if (pos < sizer->GetItemCount())
            sizer->InsertSpacer(pos, scrolled->FromDIP(EDGE + INSET + (i > 0 ? INSET : 0)));
    }
    sizer->AddSpacer(scrolled->FromDIP(EDGE + INSET));

    scrolled->SetBackgroundColour(wxColour(APP_BACKGROUND));
    GUI::wxGetApp().UpdateDarkUI(scrolled);
    scrolled->Bind(wxEVT_PAINT, [scrolled, titles](wxPaintEvent &) {
        wxPaintDC dc(scrolled);
        clear(dc);
        const int edge = scrolled->FromDIP(EDGE), inset = scrolled->FromDIP(INSET);
        const wxSize size = scrolled->GetClientSize();
        for (size_t i = 0; i < titles.size(); ++i) {
            const int top    = titles[i]->GetPosition().y - inset;
            const int bottom = i + 1 < titles.size() ? titles[i + 1]->GetPosition().y - inset - edge : size.y - edge;
            if (bottom > top)
                draw_card(scrolled, dc, wxRect(edge, top, size.x - 2 * edge, bottom - top));
        }
    });
    scrolled->Bind(wxEVT_SIZE, [scrolled](wxSizeEvent &e) { scrolled->Refresh(); e.Skip(); });
    for (wxWindow *title : titles) // a section was folded or grew
        title->Bind(wxEVT_MOVE, [scrolled](wxMoveEvent &e) { scrolled->Refresh(); e.Skip(); });
}

// ---------------------------------------------------------------------------------------------------
// Size of the user interface
// ---------------------------------------------------------------------------------------------------

int chosen_scale() { return D5X::ui_scale_percent_from(GUI::wxGetApp().app_config->get(D5X::UI_SCALE_KEY)); }

wxString scale_message(int percent)
{
    return wxString::Format(_L("Interface size %d %%: applies after a restart of the program."), percent);
}

void choose_scale(int percent)
{
    GUI::wxGetApp().app_config->set(D5X::UI_SCALE_KEY, std::to_string(percent));
    GUI::wxGetApp().app_config->save();
}

void popup_scale_menu(wxWindow *anchor)
{
    wxMenu    menu;
    const int current = chosen_scale();
    for (const int percent : D5X::UI_SCALES) {
        const int id = wxWindow::NewControlId();
        menu.AppendRadioItem(id, wxString::Format("%d %%", percent))->Check(percent == current);
        menu.Bind(wxEVT_MENU, [percent](wxCommandEvent &) {
            choose_scale(percent);
            if (percent != D5X::ui_scale_percent())
                wxMessageBox(scale_message(percent), _L("Interface size"), wxOK | wxICON_INFORMATION, GUI::wxGetApp().GetTopWindow());
        }, id);
    }
    menu.AppendSeparator();
    menu.Append(wxID_ANY, _L("Applies after a restart (Ctrl + / Ctrl -)"))->Enable(false);
    anchor->PopupMenu(&menu);
}

// Ctrl + and Ctrl - step through the sizes; Orca uses '+' and '-' only without Ctrl.
void bind_scale_keys(wxWindow *frame)
{
    frame->Bind(wxEVT_CHAR_HOOK, [](wxKeyEvent &e) {
        const int code      = e.GetKeyCode();
        const int direction = code == '+' || code == '=' || code == WXK_NUMPAD_ADD ? 1 :
                              code == '-' || code == WXK_NUMPAD_SUBTRACT           ? -1 :
                                                                                     0;
        // AltGr arrives as Ctrl + Alt
        if (direction == 0 || !e.ControlDown() || e.AltDown()) {
            e.Skip();
            return;
        }
        const int percent = D5X::ui_scale_step(chosen_scale(), direction);
        choose_scale(percent);
        if (GUI::Plater *plater = GUI::wxGetApp().plater())
            plater->get_notification_manager()->push_notification(std::string(scale_message(percent).utf8_str()));
    });
}

// Row of the tool heads T0..Tn of the selected printer as small cards (name, nozzle, filament colour). A click selects
// one card; its details (main nozzle, add-on) show on the fixed line below, so the layout never changes (no flicker).
class ToolRow : public wxPanel
{
public:
    explicit ToolRow(wxWindow *parent) : wxPanel(parent, wxID_ANY), m_timer(this)
    {
        SetBackgroundStyle(wxBG_STYLE_PAINT);
        SetMinSize(FromDIP(wxSize(60, 124))); // group heading, cards with the layer height, detail line
        Bind(wxEVT_PAINT, [this](wxPaintEvent &) { paint(); });
        Bind(wxEVT_ERASE_BACKGROUND, [](wxEraseEvent &) {});
        Bind(wxEVT_TIMER, [this](wxTimerEvent &) { poll(); });
        Bind(wxEVT_LEFT_DOWN, [this](wxMouseEvent &e) {
            m_down = index_at(e.GetPosition());
            m_down_pos = e.GetPosition();
            m_dragging = false;
            if (m_down >= 0)
                CaptureMouse();
        });
        Bind(wxEVT_MOTION, [this](wxMouseEvent &e) {
            if (m_down >= 0 && e.LeftIsDown() && (std::abs(e.GetX() - m_down_pos.x) + std::abs(e.GetY() - m_down_pos.y)) > FromDIP(8)) {
                m_dragging = true;
                SetCursor(pen_cursor(m_down));
            }
        });
        Bind(wxEVT_MOUSE_CAPTURE_LOST, [this](wxMouseCaptureLostEvent &) { m_down = -1; m_dragging = false; });
        Bind(wxEVT_LEFT_UP, [this](wxMouseEvent &e) {
            if (HasCapture())
                ReleaseMouse();
            SetCursor(wxNullCursor);
            const int idx = m_down;
            m_down = -1;
            if (idx < 0)
                return;
            if (m_dragging) {
                m_dragging = false;
                drop_on_object(idx, ClientToScreen(e.GetPosition()));
            } else {
                m_sel = idx;
                Refresh(false);
                Toolheads::follow_nozzle(GUI::wxGetApp().plater(), idx); // the process shown below belongs to the clicked nozzle
                CallAfter([this, idx] { process_menu(idx); });          // after the change that follow_nozzle() has queued
            }
        });
        m_timer.Start(1000);
        poll();
    }

private:
    wxTimer                m_timer;
    std::vector<wxColour>  m_cols;
    std::vector<double>    m_noz;
    std::vector<std::string> m_mat;
    std::vector<Toolheads::SlotLayer> m_layers; // layer height per head: of the process stored for its nozzle, and of the one in use
    int                    m_sel = 0, m_down = -1;
    wxPoint                m_down_pos;
    bool                   m_dragging = false;

    void poll()
    {
        std::vector<wxColour> cols;
        std::vector<double>   noz;
        std::vector<std::string> mat;
        if (GUI::wxGetApp().preset_bundle) {
            auto &pb = *GUI::wxGetApp().preset_bundle;
            for (const std::string &fn : pb.filament_presets)
                if (const Slic3r::Preset *fp = pb.filaments.find_preset(fn, false))
                    if (const auto *ty = fp->config.opt<Slic3r::ConfigOptionStrings>("filament_type"); ty && !ty->values.empty())
                        mat.push_back(ty->values.front());
                    else
                        mat.push_back("");
                else
                    mat.push_back("");
            const auto &cfg = GUI::wxGetApp().preset_bundle->printers.get_edited_preset().config;
            if (const auto *d = cfg.opt<Slic3r::ConfigOptionFloats>("nozzle_diameter"))
                noz = d->values;
            if (GUI::wxGetApp().plater())
                for (const std::string &c : GUI::wxGetApp().plater()->get_extruder_colors_from_plater_config())
                    cols.push_back(c.size() >= 7 && c[0] == '#' ? wxColour(c) : wxColour(160, 160, 160));
        }
        const std::vector<Toolheads::SlotLayer> layers = Toolheads::slot_layers(GUI::wxGetApp().plater());
        const bool layers_new = layers.size() != m_layers.size() ||
                                !std::equal(layers.begin(), layers.end(), m_layers.begin(),
                                            [](const Toolheads::SlotLayer &a, const Toolheads::SlotLayer &b) { return a.stored == b.stored && a.now == b.now; });
        if (cols != m_cols || noz != m_noz || mat != m_mat || layers_new) {
            m_mat    = mat;
            m_cols   = cols;
            m_noz    = noz;
            m_layers = layers;
            GetParent()->Layout();
            if (m_sel >= int(m_noz.size()))
                m_sel = -1;
            Refresh(false);
        }
    }

    // While a head is dragged the mouse pointer becomes a pen in the head's filament colour, labelled with its number.
    wxCursor pen_cursor(int idx) const
    {
        const wxColour col = (size_t(idx) < m_cols.size()) ? m_cols[size_t(idx)] : wxColour(0, 174, 66);
        const int      N = 40;
        wxImage        img(N, N);
        img.InitAlpha();
        auto seg = [](double px, double py, double ax, double ay, double bx, double by) { // distance to a segment
            const double vx = bx - ax, vy = by - ay, k = std::clamp(((px - ax) * vx + (py - ay) * vy) / (vx * vx + vy * vy), 0.0, 1.0);
            return std::hypot(px - (ax + k * vx), py - (ay + k * vy));
        };
        for (int y = 0; y < N; ++y)
            for (int x = 0; x < N; ++x) {
                const double px = x + 0.5, py = y + 0.5;
                const double body = seg(px, py, 14, 26, 33, 7) - 4.5; // barrel
                const double cap  = seg(px, py, 33, 7, 34, 6) - 4.5;
                const double tip  = seg(px, py, 6, 34, 13, 27) - 2.2; // nib
                const double d    = std::min({body, cap, tip});
                double       a = std::clamp(0.5 - (d - 1.4), 0.0, 1.0);       // outline included
                double       f = std::clamp(0.5 - d, 0.0, 1.0);               // inner fill
                const bool   in_nib = tip < body && tip < 0.5;
                unsigned char r = 255, g = 255, b = 255;
                if (f > 0) {
                    const double m = in_nib ? 0.45 : 1.0;                    // nib darker
                    const double shade = (body < 0 && seg(px, py, 14, 26, 33, 7) > 0 ? 1.0 : 1.0);
                    (void) shade;
                    r = (unsigned char) (255 * (1 - f) + col.Red() * m * f);
                    g = (unsigned char) (255 * (1 - f) + col.Green() * m * f);
                    b = (unsigned char) (255 * (1 - f) + col.Blue() * m * f);
                }
                img.SetRGB(x, y, r, g, b);
                img.SetAlpha(x, y, (unsigned char) (a * 255));
            }
        img.SetOption(wxIMAGE_OPTION_CUR_HOTSPOT_X, 5);
        img.SetOption(wxIMAGE_OPTION_CUR_HOTSPOT_Y, 35);
        return wxCursor(img);
    }

    static constexpr double NOZZLES[5] = {0.25, 0.4, 0.5, 0.6, 1.0};
    // Tom's picks of 2026-12-20: the cards stand in groups by nozzle size, each with a heading and a frame in the
    // colour of the size (blue fine, green standard, orange coarse); the dot of a head has a ring in that colour and
    // is grey while the head has no colour of its own; under the nozzle size stands the layer height the head prints.
    struct Group
    {
        size_t first, count;
        long   size; // nozzle diameter in 1/100 mm
    };
    std::vector<Group> groups() const
    {
        std::vector<Group> g;
        for (size_t i = 0; i < m_noz.size(); ++i) {
            const long s = std::lround(m_noz[i] * 100.);
            if (g.empty() || g.back().size != s)
                g.push_back({i, 1, s});
            else
                ++g.back().count;
        }
        return g;
    }
    long standard_size() const // the size most heads carry
    {
        long best = 0;
        int  most = 0;
        for (const Group &g : groups()) {
            int n = 0;
            for (double d : m_noz)
                n += std::lround(d * 100.) == g.size ? 1 : 0;
            if (n > most) {
                most = n;
                best = g.size;
            }
        }
        return best;
    }
    wxColour size_colour(long size) const
    {
        const long standard = standard_size();
        return size < standard ? wxColour(74, 144, 226) : size > standard ? wxColour(240, 140, 58) : wxColour(0, 160, 64);
    }
    static wxString size_text(long size) // 25 -> "0,25", 50 -> "0,5", 100 -> "1,0"
    {
        return size % 10 == 0 ? wxString::Format("%.1f", size / 100.) : wxString::Format("%.2f", size / 100.);
    }
    int head_h() const { return FromDIP(28); }
    int card_h() const { return FromDIP(68); }
    void layout(std::vector<wxRect> &cards, std::vector<wxRect> *frames = nullptr) const
    {
        const std::vector<Group> gs = groups();
        const int                n  = int(m_noz.size());
        if (n == 0)
            return;
        const int pad = FromDIP(3), group_gap = FromDIP(4), card_gap = FromDIP(3);
        const int fixed = int(gs.size()) * 2 * pad + (int(gs.size()) - 1) * group_gap + (n - int(gs.size())) * card_gap;
        const int cw    = std::max(FromDIP(16), (GetClientSize().x - fixed) / n);
        int       x     = 0;
        for (const Group &g : gs) {
            const int w = 2 * pad + int(g.count) * cw + (int(g.count) - 1) * card_gap;
            if (frames)
                frames->push_back(wxRect(x, 0, w, head_h() + card_h() + 2 * pad));
            for (size_t k = 0; k < g.count; ++k)
                cards.push_back(wxRect(x + pad + int(k) * (cw + card_gap), head_h() + pad, cw, card_h()));
            x += w + group_gap;
        }
    }
    wxRect card_rect(size_t i) const
    {
        std::vector<wxRect> cards;
        layout(cards);
        return i < cards.size() ? cards[i] : wxRect();
    }
    wxRect pill_rect(int j) const
    {
        const int gap = FromDIP(5), pw = std::max(1, (GetClientSize().x - gap * 4) / 5);
        return wxRect(j * (pw + gap), FromDIP(140), pw, FromDIP(26));
    }

    // A click on a card: the processes that fit its nozzle, the one in use ticked, and below the entry that stores the
    // process in use as the standard for this nozzle size (Tom's picks "Menue an der Karte" and "Stern/als Standard").
    void process_menu(int idx)
    {
        Slic3r::PresetBundle *bundle = GUI::wxGetApp().preset_bundle;
        if (bundle == nullptr || idx < 0 || size_t(idx) >= m_noz.size())
            return;
        const double                   nozzle  = m_noz[size_t(idx)];
        std::vector<std::string>       names   = Toolheads::processes_for_nozzle_size(nozzle);
        const std::string              current = bundle->prints.get_edited_preset().name;
        const std::string              stored  = Toolheads::process_for_nozzle(*GUI::wxGetApp().app_config, nozzle);
        if (names.empty())
            return;
        // on top the standard of this nozzle size, then the processes written for it, then the others that fit
        // (built from integers: the profile names carry a point, the German locale would write a comma)
        const long        hundredths = std::lround(nozzle * 100.);
        const std::string tag = std::to_string(hundredths / 100) + "." + std::to_string(hundredths % 100 / 10) +
                                (hundredths % 10 != 0 ? std::to_string(hundredths % 10) : std::string()) + " nozzle";
        auto rank = [&](const std::string &n) { return n == stored ? 0 : n.find(tag) != std::string::npos ? 1 : 2; };
        std::stable_sort(names.begin(), names.end(), [&](const std::string &a, const std::string &b) { return rank(a) < rank(b); });
        wxMenu menu;
        for (size_t i = 0; i < names.size(); ++i) {
            wxString label = wxString::FromUTF8(names[i]);
            label.Replace(" @DTC (5X)", "");
            if (names[i] == stored)
                label = wxString::FromUTF8("\xE2\x98\x85 ") + label; // star: the standard of this nozzle size
            menu.AppendCheckItem(2000 + int(i), label)->Check(names[i] == current);
        }
        menu.AppendSeparator();
        const bool storable = current != stored && std::find(names.begin(), names.end(), current) != names.end();
        // TRN %s nozzle diameter in mm
        menu.Append(1999, wxString::Format(_L("Remember as standard for %s mm"), size_text(std::lround(nozzle * 100.))))->Enable(storable);
        const wxRect c   = card_rect(size_t(idx));
        const int    sel = GetPopupMenuSelectionFromUser(menu, wxPoint(c.x, c.GetBottom()));
        if (sel == 1999) {
            GUI::wxGetApp().app_config->set(Toolheads::nozzle_key(nozzle), current);
            m_layers.clear(); // the star and the layer heights follow at the next poll
        } else if (sel >= 2000 && size_t(sel - 2000) < names.size() && names[size_t(sel - 2000)] != current) {
            if (GUI::Tab *tab = GUI::wxGetApp().get_tab(Slic3r::Preset::TYPE_PRINT))
                tab->select_preset(names[size_t(sel - 2000)]);
        }
    }
    int index_at(const wxPoint &p) const
    {
        for (size_t i = 0; i < m_noz.size(); ++i)
            if (card_rect(i).Contains(p))
                return int(i);
        return -1;
    }
    int pill_at(const wxPoint &p) const
    {
        if (m_sel < 0 || m_noz.empty())
            return -1;
        for (int j = 0; j < 5; ++j)
            if (pill_rect(j).Contains(p))
                return j;
        return -1;
    }

    void set_nozzle(int idx, double d)
    {
        if (idx < 0 || size_t(idx) >= m_noz.size())
            return;
        CallAfter([idx, d] {
            auto &cfg = GUI::wxGetApp().preset_bundle->printers.get_edited_preset().config;
            if (auto *o = cfg.opt<Slic3r::ConfigOptionFloats>("nozzle_diameter", true); o && size_t(idx) < o->values.size()) {
                o->values[size_t(idx)] = d;
                if (GUI::Tab *tab = GUI::wxGetApp().get_tab(Slic3r::Preset::TYPE_PRINTER)) {
                    tab->update_dirty();
                    tab->reload_config();
                }
            }
        });
    }

    // Dropping tool Tn on a part gives the whole part that filament (Tom's pick A). The part under the cursor is found
    // by sending the 3D canvas a mouse move and a click at the drop point, then setting the extruder of the selection.
    void drop_on_object(int tool, const wxPoint &screen)
    {
        GUI::Plater *plater = GUI::wxGetApp().plater();
        if (plater == nullptr || plater->canvas3D() == nullptr)
            return;
        wxWindow *cv = plater->canvas3D()->get_wxglcanvas();
        const wxPoint p = cv->ScreenToClient(screen);
        if (!wxRect(cv->GetClientSize()).Contains(p))
            return;
        auto send = [cv, p](wxEventType type) {
            wxMouseEvent ev(type);
            ev.SetPosition(p);
            ev.SetEventObject(cv);
            if (type == wxEVT_LEFT_DOWN) ev.SetLeftDown(true);
            cv->GetEventHandler()->ProcessEvent(ev);
        };
        send(wxEVT_MOTION);
        cv->Refresh();
        wxTheApp->CallAfter([=] {
            wxTimer *t = new wxTimer();
            t->Bind(wxEVT_TIMER, [=](wxTimerEvent &) {
                send(wxEVT_LEFT_DOWN);
                send(wxEVT_LEFT_UP);
                wxTimer *t2 = new wxTimer();
                t2->Bind(wxEVT_TIMER, [=](wxTimerEvent &) {
                    const bool sel = !GUI::wxGetApp().plater()->canvas3D()->get_selection().is_empty();
                    BOOST_LOG_TRIVIAL(info) << "D5X drop tool T" << tool << " on part, selection " << (sel ? "yes" : "empty");
                    const int oi = GUI::wxGetApp().plater()->canvas3D()->get_selection().get_object_idx();
                    if (sel && oi >= 0 && size_t(oi) < GUI::wxGetApp().plater()->model().objects.size()) {
                        Slic3r::ModelObject *mo = GUI::wxGetApp().plater()->model().objects[size_t(oi)];
                        mo->config.set_key_value("extruder", new Slic3r::ConfigOptionInt(tool + 1));
                        for (Slic3r::ModelVolume *v : mo->volumes)
                            if (v->config.has("extruder"))
                                v->config.erase("extruder"); // the part follows the object
                        GUI::wxGetApp().obj_list()->update_filament_values_for_items(GUI::wxGetApp().plater()->get_extruder_colors_from_plater_config().size());
                        GUI::wxGetApp().plater()->update();
                        GUI::wxGetApp().plater()->canvas3D()->reload_scene(true, true);
                        GUI::wxGetApp().plater()->canvas3D()->update_volumes_colors_by_extruder();
                        GUI::wxGetApp().plater()->canvas3D()->set_as_dirty();
                        GUI::wxGetApp().plater()->update_project_dirty_from_presets();
                        for (const Slic3r::GLVolume *gv : GUI::wxGetApp().plater()->canvas3D()->get_volumes().volumes)
                            if (gv && gv->object_idx() == oi)
                                BOOST_LOG_TRIVIAL(info) << "D5X drop: volume extruder_id " << gv->extruder_id << " color " << gv->color.r() << "," << gv->color.g() << "," << gv->color.b() << " printable " << gv->printable << " disabled " << gv->disabled << " outside " << gv->is_outside << " neutral " << gv->force_neutral_color << " native " << gv->force_native_color;
                        BOOST_LOG_TRIVIAL(info) << "D5X drop: object " << oi << " now uses filament " << (tool + 1);
                        Toolheads::follow_nozzle(GUI::wxGetApp().plater());
                    }
                    delete t2;
                });
                t2->StartOnce(500);
                delete t;
            });
            t->StartOnce(200);
        });
    }

    void paint()
    {
        wxAutoBufferedPaintDC dc(this);
        dc.SetBackground(wxBrush(StateColor::darkModeColorFor(wxColour(APP_BACKGROUND))));
        dc.Clear();
        const size_t n = m_noz.size();
        if (n == 0)
            return;
        const bool     dark = GUI::wxGetApp().dark_mode();
        const wxColour fg = dark ? wxColour(240, 240, 240) : wxColour(30, 40, 40), sub = dark ? wxColour(154, 154, 160) : wxColour(100, 112, 112),
                       accent = dark ? wxColour(0, 174, 66) : wxColour(0, 122, 48), good = dark ? wxColour(61, 220, 122) : wxColour(0, 122, 48),
                       other(240, 140, 58);
        std::vector<wxRect> cards, frames;
        layout(cards, &frames);
        const std::vector<Group> gs       = groups();
        const long               standard = standard_size();
        for (size_t g = 0; g < gs.size() && g < frames.size(); ++g) {
            const wxColour colour = size_colour(gs[g].size);
            dc.SetPen(wxPen(colour, 1));
            dc.SetBrush(*wxTRANSPARENT_BRUSH);
            dc.DrawRoundedRectangle(frames[g], FromDIP(5));
            dc.SetFont(GetFont().Smaller().Bold());
            dc.SetTextForeground(colour);
            const wxString size = size_text(gs[g].size);
            const wxString kind = gs[g].size < standard ? _L("fine") : gs[g].size > standard ? _L("coarse") : _L("Standard");
            const int      room = frames[g].width - FromDIP(8), line = dc.GetTextExtent("Ag").y;
            if (dc.GetTextExtent(size + " " + kind).x <= room)
                dc.DrawText(size + " " + kind, frames[g].x + FromDIP(5), (head_h() - line) / 2 + FromDIP(2));
            else { // one card wide: two lines
                dc.DrawText(size, frames[g].x + FromDIP(5), FromDIP(2));
                dc.DrawText(wxControl::Ellipsize(kind, dc, wxELLIPSIZE_END, room), frames[g].x + FromDIP(5), FromDIP(2) + line - FromDIP(1));
            }
        }
        for (size_t i = 0; i < n && i < cards.size(); ++i) {
            const wxRect c    = cards[i];
            const bool   sel  = int(i) == m_sel;
            const long   size = std::lround(m_noz[i] * 100.);
            dc.SetPen(wxPen(sel ? accent : wxColour(69, 69, 74), sel ? 2 : 1));
            dc.SetBrush(wxBrush(sel ? (dark ? wxColour(0x3e, 0x3e, 0x44) : wxColour(225, 240, 238)) : (dark ? wxColour(0x32, 0x32, 0x36) : wxColour(250, 252, 252))));
            dc.DrawRoundedRectangle(c, FromDIP(3));
            // the filament colour (grey while none is chosen) in a ring that tells the nozzle size
            dc.SetPen(wxPen(size_colour(size), FromDIP(2)));
            dc.SetBrush(wxBrush(i < m_cols.size() ? m_cols[i] : wxColour(158, 158, 158)));
            dc.DrawCircle(c.x + c.width / 2, c.y + FromDIP(14), FromDIP(8));
            dc.SetFont(GetFont().Smaller().Bold());
            dc.SetTextForeground(fg);
            const wxString t = wxString::Format("T%d", dock_of(int(i)));
            dc.DrawText(t, c.x + (c.width - dc.GetTextExtent(t).x) / 2, c.y + FromDIP(25));
            dc.SetFont(GetFont().Smaller());
            dc.SetTextForeground(sub);
            const wxString nz = wxString::Format("%.2g", m_noz[i]);
            dc.DrawText(nz, c.x + (c.width - dc.GetTextExtent(nz).x) / 2, c.y + FromDIP(38));
            if (i < m_layers.size() && (m_layers[i].stored > 0. || m_layers[i].now > 0.)) {
                // green: the layer height of the process stored for this nozzle; orange: an object prints with this
                // head and the selected process has another layer height
                const bool     differs = m_layers[i].now > 0. && std::abs(m_layers[i].now - m_layers[i].stored) > 1e-6;
                const wxString lh      = wxString::Format("%.2f", differs ? m_layers[i].now : m_layers[i].stored);
                dc.SetTextForeground(differs ? other : good);
                dc.DrawText(lh, c.x + (c.width - dc.GetTextExtent(lh).x) / 2, c.y + FromDIP(51));
            }
        }
        if (m_sel >= 0 && size_t(m_sel) < n && !frames.empty()) {
            dc.SetFont(GetFont().Smaller());
            dc.SetTextForeground(sub);
            wxString line = wxString::Format("T%d", dock_of(m_sel)) + wxString::FromUTF8(" \xC2\xB7 \xC3\x98 ") + wxString::Format("%.2g mm", m_noz[size_t(m_sel)]);
            if (size_t(m_sel) < m_mat.size() && !m_mat[size_t(m_sel)].empty())
                line += wxString::FromUTF8(" \xC2\xB7 ") + wxString::FromUTF8(m_mat[size_t(m_sel)]);
            if (size_t(m_sel) < m_layers.size() && m_layers[size_t(m_sel)].stored > 0.) {
                const Toolheads::SlotLayer &l = m_layers[size_t(m_sel)];
                line += wxString::FromUTF8(" \xC2\xB7 ") + _L("Layer") + wxString::Format(" %.2f mm", l.now > 0. ? l.now : l.stored);
            }
            line += "   |   " + _L("Add-on") + ": " + _L("none connected");
            dc.DrawText(wxControl::Ellipsize(line, dc, wxELLIPSIZE_END, GetClientSize().x - FromDIP(4)), FromDIP(2), frames.front().GetBottom() + FromDIP(5));
        }
    }
};

// Owner-drawn card (printer, plate): double-buffered, repaints only when its text changes, so it does not flicker.
class ChoiceCard : public wxPanel
{
public:
    ChoiceCard(wxWindow *parent, std::function<wxString()> text, std::function<void(wxWindow *)> popup, bool dot = false)
        : wxPanel(parent, wxID_ANY), m_text(std::move(text)), m_popup(std::move(popup)), m_timer(this), m_dot(dot)
    {
        SetBackgroundStyle(wxBG_STYLE_PAINT);
        SetMinSize(FromDIP(wxSize(60, 30)));
        SetCursor(wxCursor(wxCURSOR_HAND));
        Bind(wxEVT_PAINT, [this](wxPaintEvent &) { paint(); });
        Bind(wxEVT_ERASE_BACKGROUND, [](wxEraseEvent &) {});
        Bind(wxEVT_LEFT_UP, [this](wxMouseEvent &) { m_popup(this); });
        Bind(wxEVT_TIMER, [this](wxTimerEvent &) { poll(); });
        m_timer.Start(1000);
        poll();
    }

private:
    std::function<wxString()>        m_text;
    std::function<void(wxWindow *)>  m_popup;
    wxTimer                          m_timer;
    wxString                         m_shown;
    bool                             m_dot;

    void poll()
    {
        const wxString t = m_text();
        if (t != m_shown) {
            m_shown = t;
            Refresh(false);
        }
    }

    void paint()
    {
        wxAutoBufferedPaintDC dc(this);
        const bool dark = GUI::wxGetApp().dark_mode();
        dc.SetBackground(wxBrush(StateColor::darkModeColorFor(wxColour(APP_BACKGROUND))));
        dc.Clear();
        const wxSize sz = GetClientSize();
        dc.SetPen(wxPen(wxColour(69, 69, 74), 1));
        dc.SetBrush(wxBrush(dark ? wxColour(0x32, 0x32, 0x36) : wxColour(250, 252, 252)));
        dc.DrawRoundedRectangle(wxRect(0, 0, sz.x, sz.y), FromDIP(4)); // Bambu look: square-ish, not pill
        const int left = m_dot ? FromDIP(26) : FromDIP(14);
        if (m_dot) {
            dc.SetPen(*wxTRANSPARENT_PEN);
            dc.SetBrush(wxBrush(wxColour(67, 160, 71)));
            dc.DrawCircle(FromDIP(16), sz.y / 2, FromDIP(5));
        }
        dc.SetFont(GetFont());
        dc.SetTextForeground(dark ? wxColour(240, 240, 240) : wxColour(30, 40, 40));
        wxString t = m_shown;
        const int avail = sz.x - left - FromDIP(26);
        while (t.length() > 3 && dc.GetTextExtent(t).x > avail)
            t.RemoveLast();
        if (t.length() < m_shown.length())
            t += wxString::FromUTF8("\xE2\x80\xA6");
        dc.DrawText(t, left, (sz.y - dc.GetTextExtent(t).y) / 2);
        { const int cx = sz.x - FromDIP(22), cy = sz.y / 2, d = FromDIP(4); dc.SetPen(wxPen(dc.GetTextForeground(), 2)); dc.DrawLine(cx - d, cy - d / 2, cx, cy + d / 2); dc.DrawLine(cx, cy + d / 2, cx + d, cy - d / 2); }
    }
};

// The printer list (Tom's pick A, 2026-12-14): one card per printer with a status dot and a small cross to delete it,
// and a wide "add printer" button below. Only printers: one DTC entry and the Bambu Lab ones.
class PrinterPopup : public wxPopupTransientWindow
{
public:
    explicit PrinterPopup(wxWindow *anchor) : wxPopupTransientWindow(anchor, wxBORDER_SIMPLE), m_anchor(anchor)
    {
        const Slic3r::PresetCollection &printers = GUI::wxGetApp().preset_bundle->printers;
        m_current = printers.get_selected_preset_name();
        std::string dtc;
        std::vector<std::string> own; // the user's own DTC profiles, each with a card of its own (Tom 2026-12-20)
        for (const Slic3r::Preset &pr : printers()) {
            if (pr.is_default || !pr.is_visible)
                continue;
            const bool is_dtc = pr.name.find("DTC") != std::string::npos || pr.name.find("D5X") != std::string::npos ||
                                (pr.config.has("printer_model") && D5X::is_printer_model(pr.config.opt_string("printer_model")));
            if (is_dtc) {
                if (!pr.is_system)
                    own.push_back(pr.name); // also an old one that was made from "D5X-TC 0.4 nozzle"
                else if (dtc.empty() || pr.name == m_current)
                    dtc = pr.name; // one entry for the system profiles: the selected one, else the first
                continue;
            }
            if (pr.name.find("Bambu") != std::string::npos || pr.name.find("BBL") != std::string::npos || pr.name == m_current) {
                // one entry per printer model: "Bambu Lab X2D 0.4 nozzle" and "... 0.6 nozzle" are the same printer
                std::string model = pr.name;
                if (const size_t k = model.find(" nozzle"); k != std::string::npos && k >= 4)
                    model = model.substr(0, k - 4);
                bool seen = false;
                for (std::string &n : m_names) {
                    std::string nm = n;
                    if (const size_t k = nm.find(" nozzle"); k != std::string::npos && k >= 4)
                        nm = nm.substr(0, k - 4);
                    if (nm == model) {
                        seen = true;
                        if (pr.name == m_current)
                            n = pr.name;
                    }
                }
                if (!seen)
                    m_names.push_back(pr.name);
            }
        }
        m_names.insert(m_names.begin(), own.begin(), own.end());
        if (!dtc.empty())
            m_names.insert(m_names.begin(), dtc);
        m_dtc = dtc;
        m_own = own;
        m_panel = new wxPanel(this);
        m_panel->SetBackgroundStyle(wxBG_STYLE_PAINT);
        const int w = anchor->GetSize().x < FromDIP(260) ? FromDIP(260) : anchor->GetSize().x;
        m_panel->SetMinSize(wxSize(w, int(m_names.size()) * row() + FromDIP(54)));
        auto *sz = new wxBoxSizer(wxVERTICAL);
        sz->Add(m_panel);
        SetSizerAndFit(sz);
        m_panel->Bind(wxEVT_PAINT, [this](wxPaintEvent &) { paint(); });
        m_panel->Bind(wxEVT_ERASE_BACKGROUND, [](wxEraseEvent &) {});
        m_panel->Bind(wxEVT_MOTION, [this](wxMouseEvent &e) {
            const int h = hit(e.GetPosition());
            if (h != m_hover) { m_hover = h; m_panel->Refresh(false); }
        });
        m_panel->Bind(wxEVT_LEFT_UP, [this](wxMouseEvent &e) { click(e.GetPosition()); });
    }

private:
    wxWindow                *m_anchor;
    wxPanel                 *m_panel;
    std::vector<std::string> m_names;
    std::string              m_current, m_dtc;
    std::vector<std::string> m_own;

    bool is_own(const std::string &n) const { return std::find(m_own.begin(), m_own.end(), n) != m_own.end(); }
    int                      m_hover = -100;

    int row() const { return FromDIP(54); }
    wxRect card(size_t i) const { return wxRect(FromDIP(6), FromDIP(6) + int(i) * row(), m_panel->GetClientSize().x - FromDIP(12), row() - FromDIP(6)); }
    wxRect cross(size_t i) const { const wxRect c = card(i); return wxRect(c.GetRight() - FromDIP(26), c.y + FromDIP(6), FromDIP(20), FromDIP(20)); }
    wxRect add_button() const { return wxRect(FromDIP(6), FromDIP(6) + int(m_names.size()) * row() + FromDIP(2), m_panel->GetClientSize().x - FromDIP(12), FromDIP(38)); }
    // card i -> i, cross i -> 100 + i, add button -> -1, nothing -> -100
    int hit(const wxPoint &p) const
    {
        for (size_t i = 0; i < m_names.size(); ++i) {
            if (cross(i).Contains(p)) return 100 + int(i);
            if (card(i).Contains(p)) return int(i);
        }
        return add_button().Contains(p) ? -1 : -100;
    }

    wxString label(const std::string &n) const
    {
        if (n == m_dtc)
            return "DTC (5X)";
        if (is_own(n))
            return wxString::FromUTF8(n); // the name the user gave it
        std::string m = n;
        if (const size_t k = m.find(" nozzle"); k != std::string::npos && k >= 4)
            m = m.substr(0, k - 4);
        return wxString::FromUTF8(m);
    }

    void paint()
    {
        wxAutoBufferedPaintDC dc(m_panel);
        const bool dark = GUI::wxGetApp().dark_mode();
        dc.SetBackground(wxBrush(dark ? wxColour(0x26, 0x26, 0x29) : wxColour(0xef, 0xf1, 0xf0)));
        dc.Clear();
        const wxColour fg = dark ? wxColour(240, 240, 240) : wxColour(30, 40, 40), sub = dark ? wxColour(154, 154, 160) : wxColour(100, 112, 112);
        for (size_t i = 0; i < m_names.size(); ++i) {
            const wxRect c   = card(i);
            const bool   cur = m_names[i] == m_current;
            dc.SetPen(wxPen(cur ? wxColour(0, 174, 66) : wxColour(69, 69, 74), cur ? 2 : 1));
            dc.SetBrush(wxBrush(m_hover == int(i) ? (dark ? wxColour(0x3e, 0x3e, 0x44) : wxColour(235, 242, 242)) : (dark ? wxColour(0x32, 0x32, 0x36) : wxColour(255, 255, 255))));
            dc.DrawRoundedRectangle(c, FromDIP(3));
            dc.SetPen(wxPen(sub, 1));
            dc.SetBrush(*wxTRANSPARENT_BRUSH);
            dc.DrawRoundedRectangle(wxRect(c.x + FromDIP(10), c.y + FromDIP(12), FromDIP(24), FromDIP(24)), FromDIP(4));
            dc.DrawCircle(c.x + FromDIP(22), c.y + FromDIP(24), FromDIP(6));
            dc.SetFont(GetFont().Bold());
            dc.SetTextForeground(fg);
            dc.DrawText(label(m_names[i]), c.x + FromDIP(44), c.y + FromDIP(8));
            dc.SetFont(GetFont().Smaller());
            dc.SetTextForeground(sub);
            const bool dtc = m_names[i] == m_dtc;
            dc.DrawText(dtc ? _L("8 tool heads") : is_own(m_names[i]) ? _L("Own DTC (5X) profile") : wxString("Bambu Lab"), c.x + FromDIP(44),
                        c.y + FromDIP(26));
            dc.SetPen(*wxTRANSPARENT_PEN);
            dc.SetBrush(wxBrush(cur ? wxColour(67, 160, 71) : wxColour(117, 117, 117)));
            dc.DrawCircle(c.GetRight() - FromDIP(40), c.y + FromDIP(24), FromDIP(5));
            const wxRect x = cross(i);
            dc.SetPen(wxPen(m_hover == 100 + int(i) ? wxColour(229, 57, 53) : sub, 2));
            dc.DrawLine(x.x + 5, x.y + 5, x.GetRight() - 4, x.GetBottom() - 4);
            dc.DrawLine(x.GetRight() - 4, x.y + 5, x.x + 5, x.GetBottom() - 4);
        }
        const wxRect a = add_button();
        dc.SetPen(*wxTRANSPARENT_PEN);
        dc.SetBrush(wxBrush(m_hover == -1 ? wxColour(30, 196, 90) : wxColour(0, 174, 66)));
        dc.DrawRoundedRectangle(a, FromDIP(3));
        dc.SetFont(GetFont().Bold());
        dc.SetTextForeground(*wxWHITE);
        const wxString t = wxString::FromUTF8("\xEF\xBC\x8B  ") + _L("Add printer");
        const wxSize   ts = dc.GetTextExtent(t);
        dc.DrawText(t, a.x + (a.width - ts.x) / 2, a.y + (a.height - ts.y) / 2);
    }

    void click(const wxPoint &p)
    {
        const int h = hit(p);
        if (h == -100)
            return;
        Dismiss();
        wxWindow *anchor = m_anchor;
        if (h == -1) {
            anchor->CallAfter([] {
                // a Bambu Lab printer found on the network: ask for its IP and access code (typed by the user)
                Slic3r::DeviceManager *dev = GUI::wxGetApp().getDeviceManager();
                if (dev != nullptr && dev->get_selected_machine() != nullptr)
                    GUI::wxGetApp().show_modal_ip_address_enter_dialog(false, _L("Connect Bambu Lab printer"));
                else
                    GUI::wxGetApp().run_wizard(GUI::RunReason::RR_USER, GUI::StartPage::SP_PRINTERS);
            });
            return;
        }
        const std::string name = m_names[size_t(h % 100)];
        const bool        remove = h >= 100;
        anchor->CallAfter([name, remove] {
            GUI::Tab *tab = GUI::wxGetApp().get_tab(Slic3r::Preset::TYPE_PRINTER);
            if (tab == nullptr)
                return;
            tab->select_preset(name);
            if (remove)
                tab->delete_preset(); // asks before it deletes
        });
    }
};

void popup_printer_menu(wxWindow *anchor)
{
    auto *popup = new PrinterPopup(anchor);
    const wxPoint pos = anchor->ClientToScreen(wxPoint(0, anchor->GetSize().y));
    popup->Position(pos, wxSize(0, 0));
    popup->Popup();
}

// Plate type (bed surface) of the project. Tom owns two plates: textured PEI and the smooth Bambu SuperTack plate.
struct PlateChoice { int type; const char *label; };
const PlateChoice PLATES[] = {{4, L("Textured PEI")}, {6, L("SuperTack smooth")}};
// Plates the user can add: the other bed types of the slicer. Stored as "d5x_plates" in the app config ("1,2").
const PlateChoice EXTRA_PLATES[] = {{1, L("Cool Plate")}, {2, L("Engineering Plate")}, {3, L("High Temp Plate")}, {5, L("Textured Cool Plate")}};

std::vector<int> user_plates()
{
    std::vector<int> v;
    std::stringstream ss(GUI::wxGetApp().app_config->get("d5x_plates"));
    for (std::string tok; std::getline(ss, tok, ',');)
        if (!tok.empty())
            v.push_back(std::atoi(tok.c_str()));
    return v;
}

void save_user_plates(const std::vector<int> &v)
{
    std::string s;
    for (int i : v)
        s += (s.empty() ? "" : ",") + std::to_string(i);
    GUI::wxGetApp().app_config->set("d5x_plates", s);
}

wxString plate_name(int type)
{
    for (const PlateChoice &p : PLATES)
        if (p.type == type)
            return _L(p.label);
    for (const PlateChoice &p : EXTRA_PLATES)
        if (p.type == type)
            return _L(p.label);
    return _L("Plate");
}

wxString plate_label()
{
    return plate_name(int(GUI::wxGetApp().preset_bundle->project_config.opt_enum<Slic3r::BedType>("curr_bed_type")));
}

void select_plate(int type)
{
    Slic3r::DynamicPrintConfig &cfg = GUI::wxGetApp().preset_bundle->project_config;
    if (int(cfg.opt_enum<Slic3r::BedType>("curr_bed_type")) == type)
        return;
    cfg.set_key_value("curr_bed_type", new Slic3r::ConfigOptionEnum<Slic3r::BedType>(Slic3r::BedType(type)));
    GUI::wxGetApp().plater()->update_project_dirty_from_presets();
    GUI::wxGetApp().plater()->on_config_change(GUI::wxGetApp().preset_bundle->full_config());
}

// The plates of this printer: the two standard ones, those the user added, plus "Add plate" and "Remove plate".
void popup_plate_menu(wxWindow *anchor)
{
    wxMenu menu;
    const int current = int(GUI::wxGetApp().preset_bundle->project_config.opt_enum<Slic3r::BedType>("curr_bed_type"));
    std::vector<int> shown;
    for (const PlateChoice &p : PLATES)
        shown.push_back(p.type);
    const std::vector<int> mine = user_plates();
    for (int t : mine)
        if (std::find(shown.begin(), shown.end(), t) == shown.end())
            shown.push_back(t);
    if (std::find(shown.begin(), shown.end(), current) == shown.end())
        shown.push_back(current);
    for (int type : shown) {
        const int id = wxWindow::NewControlId();
        menu.AppendCheckItem(id, plate_name(type))->Check(type == current);
        menu.Bind(wxEVT_MENU, [type, anchor](wxCommandEvent &) { anchor->CallAfter([type] { select_plate(type); }); }, id);
    }
    menu.AppendSeparator();
    auto *add = new wxMenu;
    for (const PlateChoice &p : EXTRA_PLATES) {
        if (std::find(shown.begin(), shown.end(), p.type) != shown.end())
            continue;
        const int id = wxWindow::NewControlId(), type = p.type;
        add->Append(id, _L(p.label));
        menu.Bind(wxEVT_MENU, [type, anchor](wxCommandEvent &) {
            anchor->CallAfter([type] {
                std::vector<int> v = user_plates();
                v.push_back(type);
                save_user_plates(v);
                select_plate(type);
            });
        }, id);
    }
    menu.AppendSubMenu(add, wxString::FromUTF8("\xEF\xBC\x8B ") + _L("Add plate"))->Enable(add->GetMenuItemCount() > 0);
    auto *rem = new wxMenu;
    for (int type : mine) {
        const int id = wxWindow::NewControlId();
        rem->Append(id, plate_name(type));
        menu.Bind(wxEVT_MENU, [type, anchor](wxCommandEvent &) {
            anchor->CallAfter([type] {
                std::vector<int> v = user_plates();
                v.erase(std::remove(v.begin(), v.end(), type), v.end());
                save_user_plates(v);
            });
        }, id);
    }
    menu.AppendSubMenu(rem, _L("Remove plate"))->Enable(rem->GetMenuItemCount() > 0);
    anchor->PopupMenu(&menu);
}

// The menu behind the gear button of the tab card.
void popup_main_menu(wxWindow *anchor)
{
    wxMenu menu;
    auto   add = [&](const wxString &label, std::function<void()> action) {
        const int id = wxWindow::NewControlId();
        menu.Append(id, label);
        menu.Bind(wxEVT_MENU, [action, anchor](wxCommandEvent &) { anchor->CallAfter(action); }, id);
    };
    {
        // The printer lives here now that the Printer tab is gone: one entry per visible printer preset.
        const Slic3r::PresetCollection &printers = GUI::wxGetApp().preset_bundle->printers;
        auto *sub = new wxMenu;
        const std::string current = printers.get_selected_preset_name();
        for (const Slic3r::Preset &pr : printers()) {
            if (pr.is_default || !pr.is_visible)
                continue;
            const int id = wxWindow::NewControlId();
            wxMenuItem *item = sub->AppendCheckItem(id, wxString::FromUTF8(pr.name));
            item->Check(pr.name == current);
            const std::string name = pr.name;
            menu.Bind(wxEVT_MENU, [name, anchor](wxCommandEvent &) {
                anchor->CallAfter([name] {
                    if (GUI::Tab *tab = GUI::wxGetApp().get_tab(Slic3r::Preset::TYPE_PRINTER))
                        tab->select_preset(name);
                });
            }, id);
        }
        menu.AppendSubMenu(sub, _L("Printer") + ": " + wxString::FromUTF8(current));
        menu.AppendSeparator();
    }
    add(_L("Preferences"), [] { GUI::wxGetApp().open_preferences(); });
    add(_L("Search"), [] { GUI::wxGetApp().sidebar().search(); });
    if (MachineFeatures::current().tilting())
        add(_L("5 Axes"), [] {
            Notebook *tabs = GUI::wxGetApp().mainframe->m_tabpanel;
            if (tabs->FindPageByName("d5x_five_axis") != wxNOT_FOUND)
                GUI::wxGetApp().mainframe->select_tab(wxString("d5x_five_axis"));
        });
    menu.AppendSeparator();
    add(_L("Light or dark"), [anchor] { popup_color_menu(anchor); });
    add(_L("Interface size"), [anchor] { popup_scale_menu(anchor); });
    anchor->PopupMenu(&menu);
}

// ---------------------------------------------------------------------------------------------------
// Adaption to the window size
// ---------------------------------------------------------------------------------------------------

int em() { return GUI::wxGetApp().em_unit(); }

// Heights are stored in tenths of the em unit, so they survive a change of the display or UI scale.
int stored_px(const char *key) { return std::max(0, std::atoi(GUI::wxGetApp().app_config->get(key).c_str())) * em() / 10; }

void store_px(const char *key, int px) { GUI::wxGetApp().app_config->set(key, std::to_string(px * 10 / std::max(1, em()))); }

bool stored_flag(const char *key) { return GUI::wxGetApp().app_config->get(key) == "1"; }

void store_flag(const char *key, bool on)
{
    if (stored_flag(key) != on)
        GUI::wxGetApp().app_config->set(key, std::string(on ? "1" : "0"));
}

// Small "folded / open" arrow in a title row.
class Chevron : public wxPanel
{
public:
    Chevron(wxWindow *parent, std::function<void()> on_click) : wxPanel(parent, wxID_ANY)
    {
        SetMinSize(FromDIP(wxSize(18, 18)));
        SetBackgroundColour(*wxWHITE);
        GUI::wxGetApp().UpdateDarkUI(this);
        SetCursor(wxCursor(wxCURSOR_HAND));
        SetToolTip(_L("Fold or open this section"));
        Bind(wxEVT_LEFT_DOWN, [on_click](wxMouseEvent &) { on_click(); });
        Bind(wxEVT_PAINT, [this](wxPaintEvent &) {
            wxPaintDC dc(this);
            dc.SetPen(wxPen(StateColor::darkModeColorFor(wxColour("#6B6B6B")), FromDIP(2)));
            const wxSize s = GetClientSize();
            const int    x = s.x / 2, y = s.y / 2, a = FromDIP(4), b = FromDIP(2);
            if (m_folded) {
                dc.DrawLine(x - b, y - a, x + b, y);
                dc.DrawLine(x + b, y, x - b, y + a);
            } else {
                dc.DrawLine(x - a, y - b, x, y + b);
                dc.DrawLine(x, y + b, x + a, y - b);
            }
        });
    }
    void set_folded(bool folded)
    {
        if (folded != m_folded) {
            m_folded = folded;
            Refresh();
        }
    }

private:
    bool m_folded{false};
};

// Handle below a list: drag to resize it, double click for the automatic height.
class Grip : public wxPanel
{
public:
    Grip(wxWindow *parent, wxWindow *list, const char *key, std::function<void()> changed)
        : wxPanel(parent, wxID_ANY), m_list(list), m_key(key), m_changed(std::move(changed))
    {
        SetMinSize(wxSize(-1, FromDIP(9)));
        SetBackgroundColour(*wxWHITE);
        GUI::wxGetApp().UpdateDarkUI(this);
        SetCursor(wxCursor(wxCURSOR_SIZENS));
        SetToolTip(_L("Drag to resize the list, double click for the automatic height"));
        Bind(wxEVT_PAINT, [this](wxPaintEvent &) {
            wxPaintDC    dc(this);
            const wxSize s = GetClientSize();
            dc.SetPen(*wxTRANSPARENT_PEN);
            dc.SetBrush(wxBrush(StateColor::darkModeColorFor(wxColour("#CECECE"))));
            dc.DrawRoundedRectangle((s.x - FromDIP(36)) / 2, (s.y - FromDIP(3)) / 2, FromDIP(36), FromDIP(3), FromDIP(1));
        });
        Bind(wxEVT_SIZE, [this](wxSizeEvent &e) { Refresh(); e.Skip(); });
        Bind(wxEVT_LEFT_DOWN, [this](wxMouseEvent &) {
            m_start_y      = wxGetMousePosition().y;
            m_start_height = m_list->GetSize().y;
            if (!HasCapture())
                CaptureMouse();
        });
        Bind(wxEVT_MOTION, [this](wxMouseEvent &) {
            if (!HasCapture())
                return;
            store_px(m_key, std::max(FromDIP(34), m_start_height + wxGetMousePosition().y - m_start_y));
            m_changed();
        });
        Bind(wxEVT_LEFT_UP, [this](wxMouseEvent &) {
            if (HasCapture())
                ReleaseMouse();
        });
        Bind(wxEVT_MOUSE_CAPTURE_LOST, [](wxMouseCaptureLostEvent &) {});
        Bind(wxEVT_LEFT_DCLICK, [this](wxMouseEvent &) {
            store_px(m_key, 0);
            m_changed();
        });
    }

private:
    wxWindow             *m_list;
    const char           *m_key;
    std::function<void()> m_changed;
    int                   m_start_y{0}, m_start_height{0};
};

// The scrolling view around Orca's sidebar panel. It does not scroll to a child that gets the focus.
class Viewport : public wxScrolledWindow
{
public:
    explicit Viewport(wxWindow *parent) : wxScrolledWindow(parent, wxID_ANY, wxDefaultPosition, wxDefaultSize, wxVSCROLL | wxTAB_TRAVERSAL)
    {
        SetScrollRate(0, FromDIP(20));
    }
    bool ShouldScrollToChildOnFocus(wxWindow *) override { return false; }
};

struct Fit
{
    SidebarSections s;
    Viewport       *view     = nullptr;
    wxPanel        *scrolled = nullptr;
    wxSizer        *sizer    = nullptr;
    Grip           *filament_grip = nullptr, *mixed_grip = nullptr;
    Chevron        *mixed_chevron = nullptr;
    SegmentedControl *tabs = nullptr;
    // empty space at the end of the printer and of the filament page, so that a page fills the view
    wxSizerItem    *pad[2]      = {nullptr, nullptr};
    int             tab         = FILAMENT_TAB;
    wxSize          last_client;
    int             last_height = -1;
    int             last_page   = -1;
    bool            running     = false;

    // height of one row of a filament list
    int row() const { return view->FromDIP(34) * D5X::ui_scale_percent() / 100; }

    static int content_height(wxScrolledWindow *list) { return list->GetSizer() ? list->GetSizer()->GetMinSize().y : 0; }

    static bool set_list_height(wxScrolledWindow *list, int h)
    {
        if (list->GetMinSize().y == h && list->GetMaxSize().y == h)
            return false;
        list->SetMaxSize(wxSize(-1, h));
        list->SetMinSize(wxSize(0, h));
        return true;
    }

    wxWindow *title_of(int page) const
    {
        return page == PRINTER_TAB ? s.printer_title : page == FILAMENT_TAB ? s.filament_title : s.process_title;
    }

    // Heights of the three pages without their padding, when the process settings keep their minimum.
    void page_heights(int min_params, int (&h)[3]) const
    {
        h[0] = h[1] = h[2] = 0;
        int page = 0, gap = 0; // gap: spacer in front of a title, it belongs to the next page
        for (wxSizerItem *item : sizer->GetChildren()) {
            if (item == pad[0] || item == pad[1] || !item->IsShown())
                continue;
            if (item->IsSpacer()) {
                h[page] += gap;
                gap = item->CalcMin().y;
                continue;
            }
            for (int next = page + 1; next < 3; ++next)
                if (item->GetWindow() != nullptr && item->GetWindow() == title_of(next))
                    page = next;
            h[page] += gap;
            gap = 0;
            if (item->GetWindow() != nullptr && item->GetWindow() == s.params_panel)
                h[page] += min_params;
            else if (item->GetSizer() != nullptr && item->GetSizer() == s.object_sizer)
                h[page] += 24 * em();
            else
                h[page] += item->CalcMin().y;
        }
        h[page] += gap;
    }

    // Position of a page inside the scrolled panel.
    int page_top(int page) const
    {
        const wxWindow *title = title_of(page);
        return page == 0 || !title ? 0 : std::max(0, title->GetPosition().y - view->FromDIP(EDGE));
    }

    void place()
    {
        const wxPoint origin = view->CalcScrolledPosition(wxPoint(0, 0));
        const int     y      = origin.y - page_top(tab);
        if (scrolled->GetPosition() != wxPoint(0, y))
            scrolled->Move(0, y, wxSIZE_ALLOW_MINUS_ONE);
    }

    void select(int page)
    {
        if (page == PRINTER_TAB)
            page = FILAMENT_TAB; // no printer page: the printer is fixed
        if (page < 0 || page > PROCESS_TAB || !title_of(page))
            return;
        if (tabs)
            tabs->set_selection(page - 1);
        if (page == tab)
            return;
        tab = page;
        GUI::wxGetApp().app_config->set("d5x_sidebar_tab", std::to_string(page));
        view->Scroll(0, 0);
        last_height = -1;
        run();
    }

    void run()
    {
        if (running || !view->IsShownOnScreen() || view->GetClientSize().x <= 0 || view->GetClientSize().y <= 0)
            return;
        running = true;

        const int height     = view->GetClientSize().y;
        const int min_params = std::clamp(height * 2 / 5, 24 * em(), 32 * em());
        bool      changed    = false;
        if (s.params_panel && s.params_panel->GetMinSize().y != min_params) {
            s.params_panel->SetMinSize(wxSize(-1, min_params));
            changed = true;
        }

        // mixed filaments: folded state
        if (s.mixed_title && s.mixed_list && s.mixed_title->IsShown()) {
            const bool folded = !stored_flag("d5x_mixed_open"); // folded unless the user opened it
            if (s.mixed_list->IsShown() == folded) {
                s.mixed_list->Show(!folded);
                changed = true;
            }
            if (mixed_chevron)
                mixed_chevron->set_folded(folded);
        }

        // heights of both lists: dragged by the user, else a share of the view height
        struct List
        {
            wxScrolledWindow *window;
            Grip             *grip;
            const char       *key;
            double            share;
            int               content;
            int               target;
            bool              automatic;
        };
        List lists[] = {{s.mixed_list, mixed_grip, "d5x_mixed_height", 0.3, 0, 0, true},
                        {s.filament_list, filament_grip, "d5x_filament_height", 0.45, 0, 0, true}};
        for (List &l : lists) {
            if (!l.window)
                continue;
            l.content      = content_height(l.window);
            const int user = stored_px(l.key);
            l.automatic    = user == 0;
            const int cap  = l.automatic ? std::max(2 * row(), int(height * l.share)) :
                                           std::clamp(user, row(), std::max(row(), height * 3 / 5));
            l.target       = std::min(l.content, cap);
        }
        // too tall: lists with automatic height give way (down to two rows) before the filament page scrolls
        const bool area_shown = !s.filament_area || s.filament_area->IsShown();
        if (area_shown) {
            int pages[3];
            page_heights(min_params, pages);
            int needed = pages[FILAMENT_TAB];
            // what the lists will add or remove compared with their present height
            for (const List &l : lists)
                if (l.window && l.window->IsShown())
                    needed += l.target - l.window->GetMinSize().y;
            for (List &l : lists) {
                if (needed <= height || !l.window || !l.automatic || !l.window->IsShown())
                    continue;
                const int smaller = std::max(std::min(l.content, 2 * row()), l.target - (needed - height));
                if (smaller < l.target) {
                    needed -= l.target - smaller;
                    l.target = smaller;
                }
            }
        }
        for (List &l : lists) {
            if (!l.window)
                continue;
            if (set_list_height(l.window, l.target)) {
                l.window->InvalidateBestSize(); // also that of its parents
                changed = true;
            }
            if (l.grip) {
                const bool show = l.window->IsShown() && l.content > row() * 3 / 2;
                if (l.grip->IsShown() != show) {
                    l.grip->Show(show);
                    l.grip->InvalidateBestSize();
                    changed = true;
                }
            }
        }
        int pages[3];
        page_heights(min_params, pages);
        for (int i = 0; i < 2; ++i) {
            const int h = std::max(0, height - pages[i]);
            if (pad[i] && pad[i]->GetSpacer().y != h) {
                pad[i]->AssignSpacer(0, h);
                changed = true;
            }
        }
        const int total  = std::max(height, pages[0]) + std::max(height, pages[1]) + std::max(height, pages[2]);
        const int page   = std::max(height, pages[tab]); // the part that can be scrolled
        wxSize    client = view->GetClientSize();
        if (changed || total != last_height || page != last_page || client != last_client) {
            view->SetVirtualSize(client.x, page);
            client = view->GetClientSize(); // the scroll bar may have come or gone
            view->SetVirtualSize(client.x, page);
            scrolled->SetSize(0, scrolled->GetPosition().y, client.x, total, wxSIZE_ALLOW_MINUS_ONE);
            sizer->Layout();
            if (s.filament_area && s.filament_area->IsShown())
                s.filament_area->Layout();
            for (const List &l : lists)
                if (l.window && l.window->IsShown())
                    l.window->FitInside();
            scrolled->Refresh();
            last_client = client;
            last_height = total;
            last_page   = page;
        }
        place();
        running = false;
    }
};

std::map<wxWindow *, std::weak_ptr<Fit>> &fits()
{
    static std::map<wxWindow *, std::weak_ptr<Fit>> f;
    return f;
}

// Inserts a chevron before the content of a title row.
Chevron *add_chevron(wxWindow *title, std::function<void()> on_click)
{
    if (!title || !title->GetSizer())
        return nullptr;
    auto *chevron = new Chevron(title, std::move(on_click));
    title->GetSizer()->Insert(0, chevron, 0, wxALIGN_CENTER_VERTICAL | wxLEFT, title->FromDIP(2));
    title->Layout();
    return chevron;
}

// Inserts a drag handle below a list in the sizer of its parent.
Grip *add_grip(wxScrolledWindow *list, const char *key, std::function<void()> changed)
{
    if (!list || !list->GetParent()->GetSizer())
        return nullptr;
    wxSizer *sizer = list->GetParent()->GetSizer();
    size_t   pos   = 0;
    for (wxSizerItem *item : sizer->GetChildren()) {
        if (item->GetWindow() == list)
            break;
        ++pos;
    }
    if (pos >= sizer->GetItemCount())
        return nullptr;
    auto *grip = new Grip(list->GetParent(), list, key, std::move(changed));
    grip->Hide();
    sizer->Insert(pos + 1, grip, 0, wxEXPAND);
    return grip;
}

Viewport *make_fit(wxWindow *sidebar, wxPanel *scrolled, wxSizer *scrolled_sizer, const SidebarSections &s)
{
    auto fit      = std::make_shared<Fit>();
    fit->s        = s;
    fit->scrolled = scrolled;
    fit->sizer    = scrolled_sizer;
    fit->view     = new Viewport(sidebar);
    fit->view->SetBackgroundColour(wxColour(APP_BACKGROUND));
    GUI::wxGetApp().UpdateDarkUI(fit->view);
    fit->view->SetMinSize(wxSize(1, 1));
    scrolled->Reparent(fit->view);

    std::weak_ptr<Fit> weak  = fit;
    auto               refit = [weak] {
        if (auto f = weak.lock()) {
            f->last_height = -1;
            f->run();
        }
    };
    fit->filament_grip = add_grip(s.filament_list, "d5x_filament_height", refit);
    fit->mixed_grip    = add_grip(s.mixed_list, "d5x_mixed_height", refit);

    auto fold_mixed       = [refit] {
        store_flag("d5x_mixed_open", !stored_flag("d5x_mixed_open"));
        refit();
    };
    fit->mixed_chevron = add_chevron(s.mixed_title, fold_mixed);
    for (wxWindow *w : {s.mixed_title, s.mixed_label})
        if (w) {
            w->SetCursor(wxCursor(wxCURSOR_HAND));
            w->Bind(wxEVT_LEFT_DOWN, [fold_mixed](wxMouseEvent &) { fold_mixed(); });
        }

    Viewport *view = fit->view;
    // the handlers own the shared pointer: it lives as long as the view
    view->Bind(wxEVT_SIZE, [fit](wxSizeEvent &e) {
        e.Skip();
        fit->view->CallAfter([weak = std::weak_ptr<Fit>(fit)] {
            if (auto f = weak.lock())
                f->run();
        });
    });
    // sections fold and lists grow in many places of Orca's code
    view->Bind(wxEVT_IDLE, [weak](wxIdleEvent &e) {
        e.Skip();
        if (auto f = weak.lock())
            f->run();
    });
    fits()[sidebar] = fit;
    return view;
}

// The tab bar above the pages, on a card of its own.
wxPanel *make_tabs(wxWindow *sidebar, const std::shared_ptr<Fit> &fit)
{
    auto *holder = new wxPanel(sidebar, wxID_ANY);
    holder->SetBackgroundColour(wxColour(APP_BACKGROUND));
    GUI::wxGetApp().UpdateDarkUI(holder);
    std::weak_ptr<Fit> weak = fit;
    auto *tabs = new SegmentedControl(holder, {_L("Filament"), _L("Parameters")}, [weak](int i) {
        if (auto f = weak.lock())
            f->select(i + 1); // the printer page stays but has no tab: the printer is fixed
    });
    tabs->SetMinSize(wxSize(tabs->FromDIP(60), std::max(tabs->FromDIP(32), segments_height(tabs) + tabs->FromDIP(4))));
    auto *sizer = new wxBoxSizer(wxVERTICAL);
    // menu button: what the left rail used to hold
    auto *gear = new ScalableButton(holder, wxID_ANY, "settings", wxEmptyString, wxDefaultSize, wxDefaultPosition,
                                    wxBU_EXACTFIT | wxNO_BORDER, false, 20);
    gear->SetBackgroundColour(*wxWHITE);
    GUI::wxGetApp().UpdateDarkUI(gear);
    gear->SetToolTip(_L("Preferences"));
    gear->SetMinSize(holder->FromDIP(wxSize(32, 32)));
    gear->Bind(wxEVT_BUTTON, [gear](wxCommandEvent &) { popup_main_menu(gear); });
    // printer card and plate card (like the printer section of Bambu Studio): a click lists the printers / the plate types
    auto *printer = new ChoiceCard(holder, [] {
        const std::string n = GUI::wxGetApp().preset_bundle->printers.get_selected_preset_name();
        return (n.find("DTC") != std::string::npos || n.find("D5X") != std::string::npos) ? wxString("DTC (5X)") : wxString::FromUTF8(n);
    }, popup_printer_menu, true);
    auto *plate = new ChoiceCard(holder, plate_label, popup_plate_menu);
    // a plate type that is not one of Tom's two (e.g. the default) becomes the textured PEI plate
    auto *plate_default = new wxTimer(holder);
    holder->Bind(wxEVT_TIMER, [](wxTimerEvent &) {
        if (GUI::wxGetApp().plater() == nullptr)
            return;
        Slic3r::DynamicPrintConfig &cfg = GUI::wxGetApp().preset_bundle->project_config;
        const int bt = int(cfg.opt_enum<Slic3r::BedType>("curr_bed_type"));
        for (const PlateChoice &p : PLATES)
            if (p.type == bt)
                return;
        cfg.set_key_value("curr_bed_type", new Slic3r::ConfigOptionEnum<Slic3r::BedType>(Slic3r::BedType(PLATES[0].type)));
        GUI::wxGetApp().plater()->update_project_dirty_from_presets();
        GUI::wxGetApp().plater()->on_config_change(GUI::wxGetApp().preset_bundle->full_config());
    }, plate_default->GetId());
    plate_default->StartOnce(4000);

    // Tom's nozzles as the default of the DTC (5X), see the dock layout below.
    // Applied once to the edited printer preset when it still carries one nozzle size for all eight heads.
    auto *nozzle_default = new wxTimer(holder);
    holder->Bind(wxEVT_TIMER, [](wxTimerEvent &) {
        if (!GUI::wxGetApp().preset_bundle)
            return;
        auto &pr = GUI::wxGetApp().preset_bundle->printers;
        BOOST_LOG_TRIVIAL(info) << "D5X nozzle default check for " << pr.get_edited_preset().name;
        if (pr.get_edited_preset().name.find("DTC") == std::string::npos && pr.get_edited_preset().name.find("D5X") == std::string::npos)
            return;
        auto &cfg = pr.get_edited_preset().config;
        auto *nd = cfg.opt<Slic3r::ConfigOptionFloats>("nozzle_diameter");
        BOOST_LOG_TRIVIAL(info) << "D5X nozzle default: " << (nd ? nd->values.size() : 0) << " values";
        if (nd == nullptr || nd->values.size() != 8)
            return;
        // Final dock layout (Tom 2026-12-15): T0 0.25, T1-T3 0.5, T4 empty, T5 pen, T6-T8 0.5, T9 1.0.
        // Slicer extruder 1..8 = dock T0-T3, T6-T9. Applied when all heads are equal or still carry an earlier default.
        static const double  NOZ[8] = {0.25, 0.5, 0.5, 0.5, 0.5, 0.5, 0.5, 1.0};
        static const double  MINH[8] = {0.05, 0.1, 0.1, 0.1, 0.1, 0.1, 0.1, 0.2};
        static const double  MAXH[8] = {0.19, 0.375, 0.375, 0.375, 0.375, 0.375, 0.375, 0.75};
        static const double  OLD_A[8] = {0.5, 0.5, 0.5, 0.5, 0.5, 0.5, 0.25, 1.0};
        static const double  OLD_B[8] = {1.0, 0.5, 0.5, 0.5, 0.5, 0.5, 0.5, 0.25};
        bool equal = true, old_a = true, old_b = true;
        for (int i = 0; i < 8; ++i) {
            equal = equal && std::abs(nd->values[size_t(i)] - nd->values.front()) < 1e-6;
            old_a = old_a && std::abs(nd->values[size_t(i)] - OLD_A[i]) < 1e-6;
            old_b = old_b && std::abs(nd->values[size_t(i)] - OLD_B[i]) < 1e-6;
        }
        if (!equal && !old_a && !old_b)
            return; // set by hand: leave it
        for (int i = 0; i < 8; ++i)
            nd->values[size_t(i)] = NOZ[i];
        if (auto *o = cfg.opt<Slic3r::ConfigOptionFloats>("min_layer_height"); o && o->values.size() == 8)
            for (int i = 0; i < 8; ++i) o->values[size_t(i)] = MINH[i];
        if (auto *o = cfg.opt<Slic3r::ConfigOptionFloats>("max_layer_height"); o && o->values.size() == 8)
            for (int i = 0; i < 8; ++i) o->values[size_t(i)] = MAXH[i];
        if (GUI::Tab *tab = GUI::wxGetApp().get_tab(Slic3r::Preset::TYPE_PRINTER)) {
            tab->update_dirty();
            tab->reload_config();
        }
    }, nozzle_default->GetId());
    nozzle_default->StartOnce(6000);
    printer->SetToolTip(_L("Printer"));
    plate->SetToolTip(_L("Plate"));
    auto *cards = new wxBoxSizer(wxHORIZONTAL);
    cards->Add(printer, 3, wxEXPAND);
    cards->Add(plate, 2, wxEXPAND | wxLEFT, holder->FromDIP(6));
    sizer->Add(cards, 0, wxEXPAND | wxLEFT | wxRIGHT | wxTOP, holder->FromDIP(EDGE + INSET));
    sizer->Add(new ToolRow(holder), 0, wxEXPAND | wxLEFT | wxRIGHT | wxTOP, holder->FromDIP(EDGE + INSET));
    auto *row = new wxBoxSizer(wxHORIZONTAL);
    row->Add(tabs, 1, wxEXPAND);
    row->Add(gear, 0, wxALIGN_CENTER_VERTICAL | wxLEFT, holder->FromDIP(6));
    sizer->Add(row, 0, wxEXPAND | wxALL, holder->FromDIP(EDGE + INSET));
    holder->SetSizer(sizer);
    holder->Bind(wxEVT_PAINT, [holder](wxPaintEvent &) {
        wxPaintDC dc(holder);
        clear(dc);
        const int    edge = holder->FromDIP(EDGE);
        const wxSize size = holder->GetClientSize();
        draw_card(holder, dc, wxRect(edge, edge, size.x - 2 * edge, size.y - edge));
    });
    holder->Bind(wxEVT_SIZE, [holder](wxSizeEvent &e) { holder->Refresh(); e.Skip(); });
    fit->tabs = tabs;
    return holder;
}

// Inserts the padding spacers in front of the filament and of the process page.
void add_page_pads(Fit &fit)
{
    for (int i = 0; i < 2; ++i) {
        const wxWindow *title = fit.title_of(i + 1);
        size_t          pos   = 0;
        for (wxSizerItem *item : fit.sizer->GetChildren()) {
            if (title && item->GetWindow() == title)
                break;
            ++pos;
        }
        // in front of the spacer that make_cards() put before the title
        if (pos > 0 && pos < fit.sizer->GetItemCount())
            fit.pad[i] = fit.sizer->InsertSpacer(pos - 1, 0);
    }
}

} // namespace

void show_sidebar_tab(SidebarTab tab)
{
    for (const auto &entry : fits())
        if (auto fit = entry.second.lock())
            fit->select(tab);
}

void unfold_mixed(wxWindow *sidebar)
{
    store_flag("d5x_mixed_open", true);
    refit_sidebar(sidebar);
}

void refit_sidebar(wxWindow *sidebar)
{
    const auto it = fits().find(sidebar);
    if (it != fits().end())
        if (auto fit = it->second.lock()) {
            fit->last_height = -1;
            fit->run();
        }
}

void setup_sidebar(wxWindow *sidebar, wxSizer *sidebar_sizer, wxPanel *scrolled, wxSizer *scrolled_sizer,
                   const SidebarSections &sections)
{
    std::vector<wxWindow *> cards;
    for (wxWindow *title : {sections.printer_title, sections.filament_title, sections.process_title})
        if (title)
            cards.push_back(title);
    make_cards(scrolled, scrolled_sizer, cards);

    sidebar_sizer->Detach(scrolled);
    Viewport *view = make_fit(sidebar, scrolled, scrolled_sizer, sections);
    auto      fit  = fits()[sidebar].lock();
    add_page_pads(*fit);
    auto *column = new wxBoxSizer(wxVERTICAL);
    column->Add(make_tabs(sidebar, fit), 0, wxEXPAND);
    column->Add(view, 1, wxEXPAND);
    auto *row = new wxBoxSizer(wxHORIZONTAL);
    row->Add(column, 1, wxEXPAND);
    sidebar_sizer->Add(row, 1, wxEXPAND);

    const int stored = std::atoi(GUI::wxGetApp().app_config->get("d5x_sidebar_tab").c_str());
    fit->tab = std::clamp(stored, int(FILAMENT_TAB), int(PROCESS_TAB));
    fit->tabs->set_selection(fit->tab - 1);

    watch_system_color_mode(wxGetTopLevelParent(sidebar));
    bind_scale_keys(wxGetTopLevelParent(sidebar));
}

}}} // namespace Slic3r::D5X::Theme
