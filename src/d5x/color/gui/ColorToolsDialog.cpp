// D5X: colour tools dialog (AP4). License: AGPL-3.0.
#include "ColorToolsDialog.hpp"

#include "d5x/ToolDockIds.hpp"
#include "d5x/cmyk/DisplayColor.hpp"
#include "d5x/color/ColorReduction.hpp"

#include "libslic3r/AppConfig.hpp"
#include "libslic3r/Model.hpp"
#include "libslic3r/PresetBundle.hpp"
#include "libslic3r/PrintConfig.hpp"
#include "slic3r/GUI/GLCanvas3D.hpp"
#include "slic3r/GUI/GUI_App.hpp"
#include "slic3r/GUI/GUI_ObjectList.hpp"
#include "slic3r/GUI/Gizmos/GLGizmosManager.hpp"
#include "slic3r/GUI/I18N.hpp"
#include "slic3r/GUI/Plater.hpp"
#include "slic3r/GUI/Selection.hpp"
#include "slic3r/GUI/Widgets/StateColor.hpp"

#include <wx/button.h>
#include <wx/checkbox.h>
#include <wx/choice.h>
#include <wx/choicdlg.h>
#include <wx/colordlg.h>
#include <wx/dcbuffer.h>
#include <wx/dcmemory.h>
#include <wx/filedlg.h>
#include <wx/imaglist.h>
#include <wx/listctrl.h>
#include <wx/msgdlg.h>
#include <wx/panel.h>
#include <wx/sizer.h>
#include <wx/slider.h>
#include <wx/spinctrl.h>
#include <wx/statbox.h>
#include <wx/stattext.h>
#include <wx/textdlg.h>
#include <wx/timer.h>

#ifdef _WIN32
#include <windows.h>
#endif

#include <boost/nowide/fstream.hpp>

#include <algorithm>
#include <cmath>
#include <cstdlib>
#include <map>
#include <memory>
#include <set>
#include <string>

namespace Slic3r { namespace D5X { namespace Color {

namespace {

const wxString kDeltaE = wxString::FromUTF8("\xCE\x94" "E");

wxColour wx_colour(const Rgb8 &c) { return wxColour(c.r, c.g, c.b); }

wxBitmap swatch(const Rgb8 &c, int w = 28, int h = 16)
{
    wxBitmap   bmp(w, h);
    wxMemoryDC dc(bmp);
    dc.SetBackground(*wxWHITE_BRUSH);
    dc.Clear();
    dc.SetPen(wxPen(wxColour(120, 120, 120)));
    dc.SetBrush(wxBrush(wx_colour(c)));
    dc.DrawRectangle(0, 0, w, h);
    dc.SelectObject(wxNullBitmap);
    return bmp;
}

wxString hours_minutes(double seconds)
{
    const long minutes = std::lround(seconds / 60.);
    return wxString::Format("%ld:%02ld h", minutes / 60, minutes % 60);
}

} // namespace

// Tool changes per layer: grey = after the colour assignment only, petrol = after the slider.
class ChangesChart : public wxPanel
{
public:
    explicit ChangesChart(wxWindow *parent) : wxPanel(parent, wxID_ANY, wxDefaultPosition, wxSize(-1, 90))
    {
        SetBackgroundStyle(wxBG_STYLE_PAINT);
        Bind(wxEVT_PAINT, &ChangesChart::on_paint, this);
    }
    void set(const std::vector<int> &before, const std::vector<int> &after)
    {
        m_before = before;
        m_after  = after;
        Refresh();
    }

private:
    void on_paint(wxPaintEvent &)
    {
        wxAutoBufferedPaintDC dc(this);
        const wxSize sz = GetClientSize();
        dc.SetBackground(wxBrush(wxColour(250, 250, 248)));
        dc.Clear();
        dc.SetPen(wxPen(wxColour(200, 200, 200)));
        dc.SetBrush(*wxTRANSPARENT_BRUSH);
        dc.DrawRectangle(0, 0, sz.x, sz.y);
        const size_t n = std::max(m_before.size(), m_after.size());
        if (n == 0 || sz.x < 4 || sz.y < 4) return;
        int vmax = 1;
        for (int v : m_before) vmax = std::max(vmax, v);
        for (int v : m_after) vmax = std::max(vmax, v);
        // One column per pixel: maximum over the layers that fall into it (bottom layer left).
        auto column = [&](const std::vector<int> &v, int x) {
            const size_t a = size_t(double(x) / sz.x * n), b = std::max(a + 1, size_t(double(x + 1) / sz.x * n));
            int m = 0;
            for (size_t k = a; k < b && k < v.size(); ++k) m = std::max(m, v[k]);
            return m;
        };
        const int h = sz.y - 4;
        dc.SetPen(wxPen(wxColour(190, 190, 190)));
        for (int x = 1; x < sz.x - 1; ++x) {
            const int m = column(m_before, x);
            if (m > 0) dc.DrawLine(x, sz.y - 2, x, sz.y - 2 - h * m / vmax);
        }
        dc.SetPen(wxPen(wxColour(31, 122, 140)));
        for (int x = 1; x < sz.x - 1; ++x) {
            const int m = column(m_after, x);
            if (m > 0) dc.DrawLine(x, sz.y - 2, x, sz.y - 2 - h * m / vmax);
        }
        dc.SetTextForeground(wxColour(90, 90, 90));
        dc.DrawText(wxString::Format(_L("Tool changes per layer (max %d)"), vmax), 4, 2);
    }
    std::vector<int> m_before, m_after;
};

ColorToolsDialog::ColorToolsDialog(wxWindow *parent)
    : wxDialog(parent, wxID_ANY, _L("DTC (5X) colour tools"), wxDefaultPosition, wxSize(1180, 720),
               wxDEFAULT_DIALOG_STYLE | wxRESIZE_BORDER)
{
    SetBackgroundColour(StateColor::darkModeColorFor(*wxWHITE));
    load_data();
    build_ui();
    fill_tools();
    fill_sources();
    recompute();
    GUI::wxGetApp().UpdateDlgDarkUI(this); // 1.1 (12-09): buttons and lists follow the theme as well
}

ColorToolsDialog::~ColorToolsDialog()
{
    // The choices of this dialog survive a restart (Tom 2026-12-20: settings have to stay).
    if (AppConfig *cfg = GUI::wxGetApp().app_config; cfg != nullptr && m_use_mixes != nullptr && m_max_tools != nullptr &&
                                                     m_slider != nullptr && m_change_time != nullptr && m_prime_mg != nullptr) {
        cfg->set("d5x_colour_use_mixes", m_use_mixes->GetValue() ? "1" : "0");
        cfg->set("d5x_colour_max_tools", std::to_string(m_max_tools->GetValue()));
        cfg->set("d5x_colour_fidelity", std::to_string(m_slider->GetValue()));
        cfg->set("d5x_colour_change_time_ds", std::to_string(std::lround(m_change_time->GetValue() * 10.))); // tenths of a second
        cfg->set("d5x_colour_prime_mg", std::to_string(m_prime_mg->GetValue()));
    }
    delete m_tool_images;
    delete m_src_images;
}

void ColorToolsDialog::show_dialog(wxWindow *parent)
{
    GUI::Plater *plater = GUI::wxGetApp().plater();
    if (!plater || plater->model().objects.empty()) {
        wxMessageBox(_L("Load a model first."), _L("DTC (5X) colour tools"), wxOK | wxICON_INFORMATION, parent);
        return;
    }
    ColorToolsDialog dlg(parent);
    dlg.ShowModal();
}

namespace {

// Window content as image (Windows: PrintWindow, also for covered windows and the OpenGL canvas).
bool capture_window(wxWindow *w, const std::string &path)
{
    if (!w) return false;
#ifdef _WIN32
    HWND hwnd = (HWND) w->GetHandle();
    RECT rc;
    if (!::GetWindowRect(hwnd, &rc)) return false;
    const int width = rc.right - rc.left, height = rc.bottom - rc.top;
    if (width <= 0 || height <= 0) return false;
    HDC     screen = ::GetDC(nullptr);
    HDC     mem    = ::CreateCompatibleDC(screen);
    HBITMAP hbmp   = ::CreateCompatibleBitmap(screen, width, height);
    HGDIOBJ old    = ::SelectObject(mem, hbmp);
    const BOOL ok  = ::PrintWindow(hwnd, mem, 2 /* PW_RENDERFULLCONTENT */);
    ::SelectObject(mem, old);
    wxBitmap bmp;
    bmp.InitFromHBITMAP((WXHBITMAP) hbmp, width, height, 24);
    const bool saved = ok && bmp.ConvertToImage().SaveFile(wxString::FromUTF8(path), wxBITMAP_TYPE_PNG);
    ::DeleteDC(mem);
    ::ReleaseDC(nullptr, screen);
    return saved; // the wxBitmap owns and frees hbmp
#else
    wxClientDC dc(w);
    const wxSize sz = w->GetClientSize();
    wxBitmap bmp(sz);
    wxMemoryDC mem(bmp);
    mem.Blit(0, 0, sz.x, sz.y, &dc, 0, 0);
    mem.SelectObject(wxNullBitmap);
    return bmp.ConvertToImage().SaveFile(wxString::FromUTF8(path), wxBITMAP_TYPE_PNG);
#endif
}

} // namespace

void ColorToolsDialog::schedule_screenshot(wxWindow *main_frame)
{
    wxString prefix;
    if (!main_frame || !wxGetEnv("D5X_COLOR_TOOLS_SCREENSHOT", &prefix) || prefix.empty()) return;
    auto *timer = new wxTimer();
    auto  start = std::make_shared<int>(0);
    timer->Bind(wxEVT_TIMER, [timer, start, main_frame, prefix](wxTimerEvent &) {
        GUI::Plater *plater = GUI::wxGetApp().plater();
        if (++*start > 180) { timer->Stop(); return; } // give up after 6 minutes
        if (!plater || plater->model().objects.empty() || !main_frame->IsShown()) return;
        timer->Stop();
        main_frame->CallAfter([main_frame, prefix]() {
            ColorToolsDialog dlg(main_frame);
            const std::string p = prefix.ToUTF8().data();
            dlg.CallAfter([&dlg, p]() { dlg.take_screenshots(p); });
            dlg.ShowModal();
        });
    });
    timer->Start(2000);
}

void ColorToolsDialog::take_screenshots(const std::string &prefix)
{
    wxString slider;
    if (wxGetEnv("D5X_COLOR_TOOLS_SLIDER", &slider)) {
        long v = 100;
        if (slider.ToLong(&v)) {
            m_slider->SetValue(int(std::clamp(v, 0L, 100L)));
            m_slider_value->SetLabel(wxString::Format("%d %%", m_slider->GetValue()));
            recompute();
        }
    }
    Refresh();
    Update();
    wxYield();
    capture_window(GetParent(), prefix + "_main.png");
    capture_window(this, prefix + "_dialog.png");
    EndModal(wxID_CLOSE);
}

Rgb8 ColorToolsDialog::filament_color(int id) const
{
    return (id >= 0 && size_t(id) < m_colors.size()) ? m_colors[size_t(id)] : Rgb8(128, 128, 128);
}

std::string ColorToolsDialog::filament_label(int id) const
{
    // Filament n sits in slot n-1; the label is the physical dock (T0-T3, T6-T9; T4 empty, T5 pen).
    if (is_tool(id)) {
        const int dock = dock_for_slot(id - 1);
        return "T" + std::to_string(dock >= 0 ? dock : id - 1);
    }
    for (const MixRecipe &r : m_mixes)
        if (r.orca_filament_id == id) return r.id;
    return "F" + std::to_string(id);
}

std::vector<int> ColorToolsDialog::target_ids() const
{
    std::vector<int> ids;
    for (int t = 1; t <= m_tool_count; ++t) ids.push_back(t);
    for (const MixRecipe &r : m_mixes) ids.push_back(r.orca_filament_id);
    return ids;
}

void ColorToolsDialog::load_data()
{
    GUI::GUI_App &app    = GUI::wxGetApp();
    GUI::Plater  *plater = app.plater();
    Model        &model  = plater->model();

    m_object_idxs.clear();
    for (const auto &[obj_idx, inst] : plater->get_selection().get_content())
        if (obj_idx >= 0 && size_t(obj_idx) < model.objects.size()) m_object_idxs.push_back(obj_idx);
    if (m_object_idxs.empty())
        for (size_t i = 0; i < model.objects.size(); ++i) m_object_idxs.push_back(int(i));
    m_objects.clear();
    for (int i : m_object_idxs) m_objects.push_back(model.objects[size_t(i)]);

    const DynamicPrintConfig &proj = app.preset_bundle->project_config;
    const DynamicPrintConfig  full = app.preset_bundle->full_config();
    m_colors.assign(1, Rgb8(128, 128, 128));
    m_preset_names.assign(1, std::string());
    m_types.assign(1, std::string());
    m_is_mixed.assign(1, false);
    const auto *cols  = proj.option<ConfigOptionStrings>("filament_colour");
    const auto *mixed = proj.option<ConfigOptionBools>("filament_is_mixed");
    const auto *types = full.option<ConfigOptionStrings>("filament_type");
    const size_t n = cols ? cols->values.size() : 0;
    int physical = 0;
    for (size_t i = 0; i < n; ++i) {
        Rgb8 c(128, 128, 128);
        parse_hex(cols->values[i], c);
        m_colors.push_back(c);
        m_preset_names.push_back(i < app.preset_bundle->filament_presets.size() ? app.preset_bundle->filament_presets[i] : std::string());
        m_types.push_back(types && i < types->values.size() ? types->values[i] : std::string());
        const bool is_mixed = mixed && i < mixed->values.size() && mixed->values[i];
        m_is_mixed.push_back(is_mixed);
        if (!is_mixed) ++physical;
    }
    // Physical filaments 1..8 are the tools T0..T7 (AP1: filament n = tool n-1).
    m_tool_count = std::min(physical, kMaxTools);
    m_mixes = recipes_from_config(proj, std::vector<Rgb8>(m_colors.begin() + 1, m_colors.end()));

    m_layer_height       = full.has("layer_height") ? full.opt_float("layer_height") : 0.2;
    m_first_layer_height = full.has("initial_layer_print_height") ? full.opt_float("initial_layer_print_height") : m_layer_height;
    m_sublayers          = full.has("enable_mixed_color_sublayer") && full.opt_bool("enable_mixed_color_sublayer");
    m_base_every_layer   = full.has("mmu_segmented_region_max_width") && full.opt_float("mmu_segmented_region_max_width") > 0.;

    std::string err;
    m_recipe_doc = MixRecipeDocument();
    load_mix_recipes(model, m_recipe_doc, err);
    // Names and targets from the D5X metadata for the OrcaSlicer mixed slots.
    for (MixRecipe &r : m_mixes)
        for (const MixRecipe &d : m_recipe_doc.recipes)
            if (d.orca_filament_id == r.orca_filament_id) {
                r.name = d.name;
                r.has_target = d.has_target;
                r.target = d.target;
                r.delta_e = d.delta_e;
            }

    std::vector<const ModelObject *> cobjs(m_objects.begin(), m_objects.end());
    m_scene = extract_painting(cobjs);
    m_topo  = build_topology(m_scene.mesh);

    // Keep user choices for sources that are still there.
    std::map<int, int> old_targets;
    for (const Source &s : m_sources) old_targets[s.filament] = s.target;
    m_sources.clear();
    const std::vector<double> apl = area_per_label(m_topo, m_scene.mesh.labels);
    for (size_t id = 1; id < apl.size(); ++id) {
        if (apl[id] <= 0.) continue;
        Source s;
        s.filament = int(id);
        s.area     = apl[id];
        const bool valid_target = is_tool(int(id)) || (id < m_is_mixed.size() && m_is_mixed[id]);
        s.target = valid_target ? int(id) : 0;
        auto it = old_targets.find(int(id));
        if (it != old_targets.end() && it->second > 0) s.target = it->second;
        m_sources.push_back(s);
    }
    // Colours without a tool get the nearest tool (CIEDE2000) right away.
    bool missing = false;
    for (const Source &s : m_sources) missing = missing || s.target == 0;
    if (missing && m_tool_count > 0) {
        std::vector<Rgb8> pal;
        const std::vector<int> ids = target_ids();
        for (int id : ids) pal.push_back(filament_color(id));
        for (Source &s : m_sources) {
            if (s.target != 0) continue;
            const ReductionResult r = map_to_palette({ { filament_color(s.filament), s.area } }, pal);
            s.target = r.assignment[0] >= 0 ? ids[size_t(r.assignment[0])] : 1;
        }
    }
}

void ColorToolsDialog::build_ui()
{
    auto *root = new wxBoxSizer(wxVERTICAL);
    m_info = new wxStaticText(this, wxID_ANY, wxEmptyString);
    root->Add(m_info, 0, wxALL | wxEXPAND, 8);

    auto *cols = new wxBoxSizer(wxHORIZONTAL);

    // --- Tools T0..T7 and mixed colours (colour editor, G9)
    auto *tools_box = new wxStaticBoxSizer(wxVERTICAL, this, _L("Tools and mixed colours"));
    m_tools_list = new wxListCtrl(tools_box->GetStaticBox(), wxID_ANY, wxDefaultPosition, wxSize(330, -1), wxLC_REPORT | wxLC_SINGLE_SEL);
    m_tools_list->AppendColumn(_L("Tool"), wxLIST_FORMAT_LEFT, 70);
    m_tools_list->AppendColumn(_L("Filament"), wxLIST_FORMAT_LEFT, 170);
    m_tools_list->AppendColumn(_L("Type"), wxLIST_FORMAT_LEFT, 70);
    tools_box->Add(m_tools_list, 1, wxEXPAND | wxALL, 4);
    auto *add_mix = new wxButton(tools_box->GetStaticBox(), wxID_ANY, _L("Mixed colour from target colour..."));
    add_mix->SetToolTip(_L("Find a blend of 2-3 tools (alternating layers) for a colour and create it as mixed filament"));
    add_mix->Bind(wxEVT_BUTTON, [this](wxCommandEvent &) { on_add_mix(); });
    tools_box->Add(add_mix, 0, wxEXPAND | wxALL, 4);
    auto *export_map = new wxButton(tools_box->GetStaticBox(), wxID_ANY, _L("Export tool map for the printer..."));
    export_map->SetToolTip(_L("Writes which filament is loaded in which tool (d5x.tool_map JSON); sending it to the printer is part of the printer connection"));
    export_map->Bind(wxEVT_BUTTON, [this](wxCommandEvent &) { on_export_tool_map(); });
    tools_box->Add(export_map, 0, wxEXPAND | wxALL, 4);
    cols->Add(tools_box, 0, wxEXPAND | wxALL, 4);

    // --- Colour reduction: model colours -> tools
    auto *src_box = new wxStaticBoxSizer(wxVERTICAL, this, _L("Model colours to tools (CIEDE2000)"));
    m_sources_list = new wxListCtrl(src_box->GetStaticBox(), wxID_ANY, wxDefaultPosition, wxSize(360, -1), wxLC_REPORT | wxLC_SINGLE_SEL);
    m_sources_list->AppendColumn(_L("Colour"), wxLIST_FORMAT_LEFT, 80);
    m_sources_list->AppendColumn(_L("Area"), wxLIST_FORMAT_RIGHT, 60);
    m_sources_list->AppendColumn(_L("Printed with"), wxLIST_FORMAT_LEFT, 120);
    m_sources_list->AppendColumn(kDeltaE, wxLIST_FORMAT_RIGHT, 60);
    src_box->Add(m_sources_list, 1, wxEXPAND | wxALL, 4);
    auto *row = new wxBoxSizer(wxHORIZONTAL);
    row->Add(new wxStaticText(src_box->GetStaticBox(), wxID_ANY, _L("Selected colour:")), 0, wxALIGN_CENTER_VERTICAL | wxRIGHT, 4);
    m_target_choice = new wxChoice(src_box->GetStaticBox(), wxID_ANY);
    m_target_choice->Bind(wxEVT_CHOICE, [this](wxCommandEvent &) { on_target_chosen(); });
    row->Add(m_target_choice, 1, wxEXPAND);
    src_box->Add(row, 0, wxEXPAND | wxALL, 4);
    auto *row2 = new wxBoxSizer(wxHORIZONTAL);
    row2->Add(new wxStaticText(src_box->GetStaticBox(), wxID_ANY, _L("Max. tools")), 0, wxALIGN_CENTER_VERTICAL | wxRIGHT, 4);
    m_max_tools = new wxSpinCtrl(src_box->GetStaticBox(), wxID_ANY, wxEmptyString, wxDefaultPosition, wxSize(60, -1), wxSP_ARROW_KEYS, 1, kMaxTools, kMaxTools);
    row2->Add(m_max_tools, 0, wxRIGHT, 8);
    m_use_mixes = new wxCheckBox(src_box->GetStaticBox(), wxID_ANY, _L("use mixed colours"));
    m_use_mixes->SetValue(true);
    auto *auto_btn = new wxButton(src_box->GetStaticBox(), wxID_ANY, _L("Assign automatically"));
    auto_btn->Bind(wxEVT_BUTTON, [this](wxCommandEvent &) { on_auto_map(); });
    src_box->Add(row2, 0, wxEXPAND | wxALL, 4);
    src_box->Add(m_use_mixes, 0, wxLEFT | wxRIGHT | wxBOTTOM, 4); // own row: the German text is longer
    src_box->Add(auto_btn, 0, wxEXPAND | wxALL, 4); // own row: it was cut off in a narrow column
    m_sources_list->Bind(wxEVT_LIST_ITEM_SELECTED, [this](wxListEvent &e) {
        const long i = e.GetIndex();
        if (i < 0 || size_t(i) >= m_sources.size()) return;
        const std::vector<int> ids = target_ids();
        auto it = std::find(ids.begin(), ids.end(), m_sources[size_t(i)].target);
        m_target_choice->SetSelection(it == ids.end() ? wxNOT_FOUND : int(it - ids.begin()));
    });
    src_box->SetMinSize(wxSize(FromDIP(350), -1));
    cols->Add(src_box, 1, wxEXPAND | wxALL, 4);

    // --- Slider fidelity <-> changes (G7)
    auto *sl_box = new wxStaticBoxSizer(wxVERTICAL, this, _L("Colour fidelity <-> tool changes"));
    auto *sl_row = new wxBoxSizer(wxHORIZONTAL);
    sl_row->Add(new wxStaticText(sl_box->GetStaticBox(), wxID_ANY, _L("fewer changes")), 0, wxALIGN_CENTER_VERTICAL);
    m_slider = new wxSlider(sl_box->GetStaticBox(), wxID_ANY, 100, 0, 100, wxDefaultPosition, wxSize(200, -1));
    sl_row->Add(m_slider, 1, wxEXPAND | wxLEFT | wxRIGHT, 4);
    sl_row->Add(new wxStaticText(sl_box->GetStaticBox(), wxID_ANY, _L("colour fidelity")), 0, wxALIGN_CENTER_VERTICAL);
    sl_box->Add(sl_row, 0, wxEXPAND | wxALL, 4);
    m_slider_value = new wxStaticText(sl_box->GetStaticBox(), wxID_ANY, "100 %");
    sl_box->Add(m_slider_value, 0, wxALIGN_CENTER_HORIZONTAL);
    m_slider->Bind(wxEVT_SLIDER, [this](wxCommandEvent &) { m_slider_value->SetLabel(wxString::Format("%d %%", m_slider->GetValue())); });
    m_slider->Bind(wxEVT_SCROLL_THUMBRELEASE, [this](wxScrollEvent &e) { recompute(); e.Skip(); });
    m_slider->Bind(wxEVT_SCROLL_CHANGED, [this](wxScrollEvent &e) { recompute(); e.Skip(); });
    m_stats = new wxStaticText(sl_box->GetStaticBox(), wxID_ANY, wxEmptyString);
    sl_box->Add(m_stats, 0, wxEXPAND | wxALL, 6);
    m_chart = new ChangesChart(sl_box->GetStaticBox());
    sl_box->Add(m_chart, 0, wxEXPAND | wxALL, 4);
    auto *par = new wxFlexGridSizer(2, 4, 6);
    par->Add(new wxStaticText(sl_box->GetStaticBox(), wxID_ANY, _L("Tool change time (s)")), 0, wxALIGN_CENTER_VERTICAL);
    m_change_time = new wxSpinCtrlDouble(sl_box->GetStaticBox(), wxID_ANY, wxEmptyString, wxDefaultPosition, wxSize(80, -1), wxSP_ARROW_KEYS, 1., 120., 14., 0.5);
    par->Add(m_change_time);
    par->Add(new wxStaticText(sl_box->GetStaticBox(), wxID_ANY, _L("Prime per change (mg)")), 0, wxALIGN_CENTER_VERTICAL);
    m_prime_mg = new wxSpinCtrl(sl_box->GetStaticBox(), wxID_ANY, wxEmptyString, wxDefaultPosition, wxSize(80, -1), wxSP_ARROW_KEYS, 0, 2000, 13);
    par->Add(m_prime_mg);
    sl_box->Add(par, 0, wxALL, 4);
    if (const AppConfig *cfg = GUI::wxGetApp().app_config) { // what the user set the last time, see the destructor
        auto stored = [cfg](const char *key, long low, long high, long &value) {
            const std::string text = cfg->get(key);
            if (text.empty())
                return false;
            value = std::clamp(std::atol(text.c_str()), low, high);
            return true;
        };
        long v = 0;
        if (stored("d5x_colour_use_mixes", 0, 1, v))
            m_use_mixes->SetValue(v != 0);
        if (stored("d5x_colour_max_tools", 1, kMaxTools, v))
            m_max_tools->SetValue(int(v));
        if (stored("d5x_colour_fidelity", 0, 100, v)) {
            m_slider->SetValue(int(v));
            m_slider_value->SetLabel(wxString::Format("%d %%", m_slider->GetValue()));
        }
        if (stored("d5x_colour_change_time_ds", 10, 1200, v))
            m_change_time->SetValue(v / 10.);
        if (stored("d5x_colour_prime_mg", 0, 2000, v))
            m_prime_mg->SetValue(int(v));
    }
    m_change_time->Bind(wxEVT_SPINCTRLDOUBLE, [this](wxSpinDoubleEvent &) { recompute(); });
    m_prime_mg->Bind(wxEVT_SPINCTRL, [this](wxSpinEvent &) { recompute(); });
    auto *hint = new wxStaticText(sl_box->GetStaticBox(), wxID_ANY,
                                  _L("Estimate before slicing: small colour islands are merged into their neighbour colour, "
                                     "cheapest first. 100 % keeps every colour. The sliced G-code has the exact numbers."));
    hint->Wrap(330);
    hint->SetForegroundColour(StateColor::darkModeColorFor(wxColour("#6B6B6B")));
    sl_box->Add(hint, 0, wxALL, 4);
    cols->Add(sl_box, 0, wxEXPAND | wxALL, 4);

    root->Add(cols, 1, wxEXPAND);

    auto *btns = new wxBoxSizer(wxHORIZONTAL);
    btns->AddStretchSpacer();
    auto *apply = new wxButton(this, wxID_APPLY, _L("Apply to painting"));
    apply->SetToolTip(_L("Repaints the model with the tool assignment and the slider setting (undo with Ctrl+Z)"));
    apply->Bind(wxEVT_BUTTON, [this](wxCommandEvent &) { on_apply(); });
    btns->Add(apply, 0, wxRIGHT, 8);
    auto *close = new wxButton(this, wxID_CLOSE, _L("Close"));
    close->Bind(wxEVT_BUTTON, [this](wxCommandEvent &) { EndModal(wxID_CLOSE); });
    btns->Add(close, 0);
    root->Add(btns, 0, wxEXPAND | wxALL, 8);

    SetSizer(root);
    SetMinSize(wxSize(1140, 600));
    Layout();
    CenterOnParent();
}

void ColorToolsDialog::fill_tools()
{
    m_tools_list->DeleteAllItems();
    delete m_tool_images;
    m_tool_images = new wxImageList(28, 16, false);
    m_tools_list->SetImageList(m_tool_images, wxIMAGE_LIST_SMALL);
    long row = 0;
    for (int id = 1; id <= m_tool_count; ++id) {
        const int img = m_tool_images->Add(swatch(filament_color(id)));
        m_tools_list->InsertItem(row, wxString::FromUTF8(filament_label(id)), img);
        m_tools_list->SetItem(row, 1, wxString::FromUTF8(m_preset_names[size_t(id)]));
        m_tools_list->SetItem(row, 2, wxString::FromUTF8(m_types[size_t(id)]));
        ++row;
    }
    for (const MixRecipe &r : m_mixes) {
        const int img = m_tool_images->Add(swatch(filament_color(r.orca_filament_id)));
        m_tools_list->InsertItem(row, wxString::FromUTF8(r.id), img);
        const std::string name = r.name.empty() ? describe_recipe(r) : r.name + " = " + describe_recipe(r);
        m_tools_list->SetItem(row, 1, wxString::FromUTF8(name));
        m_tools_list->SetItem(row, 2, _L("mixed"));
        ++row;
    }
    m_target_choice->Clear();
    for (int id : target_ids()) {
        std::string s = filament_label(id);
        if (is_tool(id) && size_t(id) < m_preset_names.size()) s += "  " + m_preset_names[size_t(id)];
        else
            for (const MixRecipe &r : m_mixes)
                if (r.orca_filament_id == id) s += "  " + (r.name.empty() ? describe_recipe(r) : r.name);
        m_target_choice->Append(wxString::FromUTF8(s));
    }
}

void ColorToolsDialog::fill_sources()
{
    m_sources_list->DeleteAllItems();
    delete m_src_images;
    m_src_images = new wxImageList(28, 16, false);
    m_sources_list->SetImageList(m_src_images, wxIMAGE_LIST_SMALL);
    double total = 0.;
    for (const Source &s : m_sources) total += s.area;
    for (size_t i = 0; i < m_sources.size(); ++i) {
        const Source &s = m_sources[i];
        const int img = m_src_images->Add(swatch(filament_color(s.filament)));
        m_sources_list->InsertItem(long(i), wxString::FromUTF8(filament_label(s.filament)), img);
        m_sources_list->SetItem(long(i), 1, wxString::Format("%.1f %%", total > 0. ? 100. * s.area / total : 0.));
        m_sources_list->SetItem(long(i), 2, wxString::FromUTF8(filament_label(s.target)));
        // Before/after side by side: the colour it is printed with as swatch in the target column.
        m_sources_list->SetItemColumnImage(long(i), 2, m_src_images->Add(swatch(filament_color(s.target))));
        m_sources_list->SetItem(long(i), 3, wxString::Format("%.1f", ciede2000(filament_color(s.filament), filament_color(s.target))));
    }
    std::set<int> used_targets;
    for (const Source &s : m_sources) used_targets.insert(s.target);
    m_info->SetLabel(wxString::Format(_L("%d object(s), %d triangles, %d model colours -> %d tools/mixed colours. "
                                         "Layer height %.2f mm (first layer %.2f mm)."),
                                      int(m_objects.size()), int(m_scene.mesh.face_count()), int(m_sources.size()),
                                      int(used_targets.size()), m_layer_height, m_first_layer_height));
}

PlanSettings ColorToolsDialog::plan_settings() const
{
    PlanSettings ps;
    ps.layers.layer_height       = m_layer_height;
    ps.layers.first_layer_height = m_first_layer_height;
    // OrcaSlicer default (mmu_segmented_region_max_width = 0): painted regions fill the cross-section,
    // the volume filament is only printed where the surface is unpainted.
    ps.presence.base_label = (m_base_every_layer && !m_scene.base_labels.empty()) ? m_scene.base_labels.front() : -1;
    ps.cost.change_time_s  = m_change_time ? m_change_time->GetValue() : 14.;
    ps.cost.prime_mass_g   = (m_prime_mg ? m_prime_mg->GetValue() : 13) / 1000.;
    ps.fidelity_percent    = m_slider ? m_slider->GetValue() : 100;
    ps.mixed               = mixed_map_from_recipes(m_mixes, m_sublayers);
    return ps;
}

void ColorToolsDialog::recompute()
{
    std::vector<int> rmap(m_colors.size(), -1);
    for (const Source &s : m_sources)
        if (s.target > 0 && size_t(s.filament) < rmap.size()) rmap[size_t(s.filament)] = s.target;
    wxBusyCursor busy;
    m_plan = run_plan(m_scene.mesh, m_topo, m_scene.mesh.labels, m_colors, rmap, plan_settings());
    update_stats();
}

void ColorToolsDialog::update_stats()
{
    const ChangeStats &o = m_plan.original, &r = m_plan.reduced, &f = m_plan.final_stats;
    wxString s;
    s += wxString::Format(_L("Tool changes: %d with all model colours, %d after the assignment, %d with the slider"),
                          o.total_changes, r.total_changes, f.total_changes);
    s += "\n" + wxString::Format(_L("Extra time: +%s   Prime: %.1f g   Most tools in one layer: %d"),
                                 hours_minutes(f.time_s), f.prime_g, f.max_tools_in_layer);
    s += "\n" + wxString::Format(_L("Colour islands: %d -> %d   Merged area: %.0f mm2"), m_plan.merge.islands_before,
                                 m_plan.merge.islands_after, m_plan.merge.merged_area);
    s += "\n" + wxString::Format(_L("Colour error (area-weighted %s): %.2f, largest %.1f"), kDeltaE, m_plan.mean_delta_e,
                                 m_plan.max_delta_e);
    m_stats->SetLabel(s);
    m_chart->set(r.changes_per_layer, f.changes_per_layer);
    Layout();
}

void ColorToolsDialog::on_auto_map()
{
    std::vector<int> ids;
    for (int id : target_ids())
        if (is_tool(id) || m_use_mixes->GetValue()) ids.push_back(id);
    std::vector<Rgb8> pal;
    for (int id : ids) pal.push_back(filament_color(id));
    std::vector<WeightedColor> src;
    for (const Source &s : m_sources) src.push_back({ filament_color(s.filament), s.area });
    const ReductionResult res = map_to_palette(src, pal, size_t(m_max_tools->GetValue()));
    for (size_t i = 0; i < m_sources.size(); ++i)
        if (res.assignment[i] >= 0) m_sources[i].target = ids[size_t(res.assignment[i])];
    fill_sources();
    recompute();
}

void ColorToolsDialog::on_target_chosen()
{
    const long i = m_sources_list->GetNextItem(-1, wxLIST_NEXT_ALL, wxLIST_STATE_SELECTED);
    const int  c = m_target_choice->GetSelection();
    const std::vector<int> ids = target_ids();
    if (i < 0 || size_t(i) >= m_sources.size() || c < 0 || size_t(c) >= ids.size()) return;
    m_sources[size_t(i)].target = ids[size_t(c)];
    fill_sources();
    m_sources_list->SetItemState(i, wxLIST_STATE_SELECTED, wxLIST_STATE_SELECTED);
    recompute();
}

// The AP12 wall model, which also sets the colours of Orca's mixed slots.
static MixModel hybrid_model(MixModel model)
{
    model.predictor = [](const std::vector<Rgb8> &colors, const std::vector<double> &weights) {
        std::vector<std::string> hex;
        std::vector<int>         parts;
        for (size_t i = 0; i < colors.size() && i < weights.size(); ++i) {
            hex.push_back(to_hex(colors[i]));
            parts.push_back(int(std::lround(weights[i]))); // recipe weights are whole layer counts
        }
        Rgb8 out;
        parse_hex(Cmyk::display_color(hex, parts), out);
        return out;
    };
    return model;
}

void ColorToolsDialog::store_recipes()
{
    GUI::Plater *plater = GUI::wxGetApp().plater();
    MixRecipeDocument doc = m_recipe_doc;
    doc.recipes.clear();
    doc.recipe_extensions_json.clear();
    doc.tools.clear();
    for (int id = 1; id <= m_tool_count; ++id) doc.tools.push_back({ id - 1, filament_color(id), m_preset_names[size_t(id)], m_types[size_t(id)] });
    for (MixRecipe r : m_mixes) {
        // Keep extensions (e.g. AP12) of a recipe with the same OrcaSlicer slot.
        std::string ext;
        for (size_t k = 0; k < m_recipe_doc.recipes.size(); ++k)
            if (m_recipe_doc.recipes[k].orca_filament_id == r.orca_filament_id && k < m_recipe_doc.recipe_extensions_json.size())
                ext = m_recipe_doc.recipe_extensions_json[k];
        std::vector<Rgb8> tools;
        for (int id = 1; id <= kMaxTools; ++id) tools.push_back(filament_color(id));
        r.predicted = predict_mix(r, tools, hybrid_model(doc.model));
        if (r.has_target) r.delta_e = ciede2000(r.predicted, r.target);
        if (r.components.size() >= 2) {
            doc.recipes.push_back(r);
            doc.recipe_extensions_json.push_back(ext);
        }
    }
    // The exchange format only knows "yule_nielsen"; same note as AP12 writes (CmykJson.cpp).
    if (doc.extensions_json.empty())
        doc.extensions_json = R"({"ap12":{"wall_model":"prusa_fdm"}})";
    store_mix_recipes(plater->model(), doc);
    m_recipe_doc = doc;
}

void ColorToolsDialog::on_apply()
{
    GUI::Plater *plater = GUI::wxGetApp().plater();
    // An open painting gizmo would write its own (old) selectors back when it closes.
    if (GUI::GLCanvas3D *canvas = plater->canvas3D()) canvas->get_gizmos_manager().reset_all_states();
    MergeResult merged;
    {
        GUI::Plater::TakeSnapshot snapshot(plater, "DTC (5X) colour tools");
        std::vector<int> map(m_colors.size(), 0);
        for (const Source &s : m_sources)
            if (s.target > 0 && s.target != s.filament && size_t(s.filament) < map.size()) map[size_t(s.filament)] = s.target;
        apply_filament_map(m_objects, map);
        // Island merge on the reassigned painting, same settings as the preview.
        std::vector<const ModelObject *> cobjs(m_objects.begin(), m_objects.end());
        const PaintedScene scene = extract_painting(cobjs);
        const MeshTopology topo  = build_topology(scene.mesh);
        const PlanSettings ps    = plan_settings();
        MergeOptions mo;
        mo.fidelity_percent    = ps.fidelity_percent;
        mo.adaptive            = ps.adaptive;
        mo.lambda_min          = ps.lambda_min;
        mo.lambda_max          = ps.lambda_max;
        mo.visible_area_mm2    = ps.visible_area_mm2;
        mo.min_island_area_mm2 = ps.min_island_area_mm2;
        mo.layers              = ps.layers;
        mo.presence            = ps.presence;
        if (mo.presence.base_label > 0 && size_t(mo.presence.base_label) < map.size() && map[size_t(mo.presence.base_label)] > 0)
            mo.presence.base_label = map[size_t(mo.presence.base_label)];
        std::vector<Lab> lab;
        for (const Rgb8 &c : m_colors) lab.push_back(to_lab(c));
        merged = merge_islands(scene.mesh, topo, scene.mesh.labels, lab, mo);
        apply_merge_steps(m_objects, scene, merged.steps);
        store_recipes();
    }
    for (int idx : m_object_idxs) {
        if (GUI::ObjectList *obj_list = GUI::wxGetApp().obj_list()) obj_list->update_info_items(size_t(idx));
        plater->changed_object(idx);
    }
    load_data();
    fill_tools();
    fill_sources();
    recompute();
    wxMessageBox(wxString::Format(_L("Applied: %d colour islands merged. Undo with Ctrl+Z."), int(merged.steps.size())),
                 _L("DTC (5X) colour tools"), wxOK | wxICON_INFORMATION, this);
}

void ColorToolsDialog::on_add_mix()
{
    if (m_tool_count < 2) {
        wxMessageBox(_L("Mixed colours need at least two tools."), _L("DTC (5X) colour tools"), wxOK | wxICON_WARNING, this);
        return;
    }
    wxColourData data;
    data.SetChooseFull(true);
    data.SetColour(wxColour(243, 210, 126));
    wxColourDialog cdlg(this, &data);
    if (cdlg.ShowModal() != wxID_OK) return;
    const wxColour wc = cdlg.GetColourData().GetColour();
    const Rgb8 target(wc.Red(), wc.Green(), wc.Blue());

    std::vector<Rgb8> tools;
    std::vector<bool> enabled;
    for (int id = 1; id <= kMaxTools; ++id) {
        tools.push_back(filament_color(id));
        enabled.push_back(id <= m_tool_count);
    }
    FindOptions fo;
    fo.max_results    = 6;
    fo.include_single = false;
    fo.model          = hybrid_model(fo.model);
    const std::vector<MixRecipe> found = find_mix_recipes(target, tools, fo, &enabled);
    if (found.empty()) return;
    wxArrayString choices;
    for (const MixRecipe &r : found)
        choices.Add(wxString::FromUTF8(describe_recipe(r)) +
                    wxString::Format("   %s %.1f   (%s)", kDeltaE, r.delta_e, wxString::FromUTF8(to_hex(r.predicted))));
    wxSingleChoiceDialog sdlg(this, wxString::Format(_L("Blends for %s (predicted, not calibrated):"), wxString::FromUTF8(to_hex(target))),
                              _L("Mixed colour"), choices);
    if (sdlg.ShowModal() != wxID_OK) return;
    MixRecipe r = found[size_t(sdlg.GetSelection())];
    wxTextEntryDialog ndlg(this, _L("Name of the mixed colour:"), _L("Mixed colour"), wxString::FromUTF8(to_hex(target)));
    if (ndlg.ShowModal() != wxID_OK) return;
    r.name = ndlg.GetValue().ToUTF8().data();

    std::vector<unsigned int> comps;
    for (const MixComponent &c : r.components) comps.push_back(unsigned(c.tool + 1));
    const int idx = GUI::wxGetApp().plater()->sidebar().ensure_mixed_filament(comps, orca_percentages(r));
    if (idx < 0) {
        wxMessageBox(_L("The mixed filament could not be created (too many filaments?)."), _L("DTC (5X) colour tools"), wxOK | wxICON_WARNING, this);
        return;
    }
    r.orca_filament_id = idx + 1;
    // Remember name and target in the D5X metadata of the project.
    bool found_doc = false;
    for (MixRecipe &d : m_recipe_doc.recipes)
        if (d.orca_filament_id == r.orca_filament_id) { d = r; found_doc = true; }
    if (!found_doc) {
        m_recipe_doc.recipes.push_back(r);
        m_recipe_doc.recipe_extensions_json.push_back(std::string());
    }
    store_mix_recipes(GUI::wxGetApp().plater()->model(), m_recipe_doc);
    load_data();
    store_recipes(); // ids M1.. and colours as OrcaSlicer numbers them now
    fill_tools();
    fill_sources();
    recompute();
}

void ColorToolsDialog::on_export_tool_map()
{
    GUI::GUI_App &app = GUI::wxGetApp();
    const DynamicPrintConfig full = app.preset_bundle->full_config();
    ToolMap map;
    map.printer_preset = app.preset_bundle->printers.get_edited_preset().name;
    map.printer_model  = full.has("printer_model") ? full.opt_string("printer_model") : std::string();
    std::set<int> used;
    for (const Source &s : m_sources) used.insert(s.target);
    std::set<int> used_tools;
    for (int id : used) {
        if (is_tool(id)) used_tools.insert(id);
        for (const MixRecipe &r : m_mixes)
            if (r.orca_filament_id == id) {
                for (const MixComponent &c : r.components) used_tools.insert(c.tool + 1);
                map.mixes.push_back(r);
            }
    }
    const auto *vendors = full.option<ConfigOptionStrings>("filament_vendor");
    const auto *nozzle  = full.option<ConfigOptionFloats>("nozzle_diameter");
    const auto *temps   = full.option<ConfigOptionInts>("nozzle_temperature");
    for (int t = 0; t < kMaxTools; ++t) {
        ToolMapEntry e;
        e.tool   = t;
        e.loaded = t < m_tool_count;
        if (e.loaded) {
            const size_t id = size_t(t + 1);
            e.filament_preset = m_preset_names[id];
            e.filament_type   = m_types[id];
            e.color           = filament_color(int(id));
            if (vendors && size_t(t) < vendors->values.size()) e.vendor = vendors->values[size_t(t)];
            if (nozzle && !nozzle->values.empty()) e.nozzle_diameter = nozzle->values[std::min(size_t(t), nozzle->values.size() - 1)];
            if (temps && size_t(t) < temps->values.size()) e.nozzle_temperature = temps->values[size_t(t)];
        }
        e.used_in_job = used_tools.count(t + 1) > 0;
        map.tools.push_back(e);
    }
    wxFileDialog fdlg(this, _L("Export tool map"), wxEmptyString, "d5x_tool_map.json", "JSON (*.json)|*.json",
                      wxFD_SAVE | wxFD_OVERWRITE_PROMPT);
    if (fdlg.ShowModal() != wxID_OK) return;
    boost::nowide::ofstream f(fdlg.GetPath().ToUTF8().data(), std::ios::binary);
    f << tool_map_to_json(map) << "\n";
    if (!f) wxMessageBox(_L("Writing the file failed."), _L("DTC (5X) colour tools"), wxOK | wxICON_ERROR, this);
}

}}} // namespace Slic3r::D5X::Color
