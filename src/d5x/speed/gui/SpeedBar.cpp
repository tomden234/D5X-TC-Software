// D5XSlicer (DTC) - speed bar of the sidebar, see SpeedBar.hpp.
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
#include "SpeedBar.hpp"

#include "d5x/ToolDockIds.hpp"
#include "d5x/speed/SpeedModes.hpp"
#include "d5x/speed/TimeEstimate.hpp"
#include "d5x/theme/gui/SidebarLayout.hpp"

#include "libslic3r/GCode/GCodeProcessor.hpp"
#include "libslic3r/Model.hpp"
#include "libslic3r/PresetBundle.hpp"
#include "libslic3r/PrintConfig.hpp"
#include "libslic3r/Utils.hpp"
#include "slic3r/GUI/GUI_App.hpp"
#include "slic3r/GUI/I18N.hpp"
#include "slic3r/GUI/PartPlate.hpp"
#include "slic3r/GUI/Plater.hpp"
#include "slic3r/GUI/Tab.hpp"
#include "slic3r/GUI/Widgets/Button.hpp"
#include "slic3r/GUI/Widgets/Label.hpp"
#include "slic3r/GUI/Widgets/StateColor.hpp"

#include <boost/nowide/fstream.hpp>

#include <wx/dcbuffer.h>
#include <wx/panel.h>
#include <wx/sizer.h>
#include <wx/stattext.h>
#include <wx/timer.h>
#include <wx/tokenzr.h>

#include <algorithm>
#include <cmath>
#include <functional>
#include <memory>
#include <set>
#include <sstream>
#include <string>

namespace Slic3r { namespace D5X { namespace speed {

namespace {

const Limits &machine_description_limits()
{
    static const Limits limits = [] {
        boost::nowide::ifstream in(resources_dir() + "/d5x/machine/d5x_machine.json");
        std::stringstream       text;
        if (in)
            text << in.rdbuf();
        return limits_from_machine_json(text.str());
    }();
    return limits;
}

double first_value(const DynamicPrintConfig &config, const char *key)
{
    const auto *v = dynamic_cast<const ConfigOptionVector<double> *>(config.option(key));
    return v != nullptr && !v->values.empty() ? v->values.front() : 0.0;
}

Limits current_limits()
{
    const DynamicPrintConfig &printer = GUI::wxGetApp().preset_bundle->printers.get_edited_preset().config;
    // the printing limits of the machine description belong to the DTC only
    const auto *model = dynamic_cast<const ConfigOptionString *>(printer.option("printer_model"));
    const Limits base = model != nullptr && D5X::is_printer_model(model->value) ? machine_description_limits() : Limits{};
    MachineLimits machine;
    machine.speed_x         = first_value(printer, "machine_max_speed_x");
    machine.speed_y         = first_value(printer, "machine_max_speed_y");
    machine.accel_extruding = first_value(printer, "machine_max_acceleration_extruding");
    machine.accel_travel    = first_value(printer, "machine_max_acceleration_travel");
    return restrict_limits(base, machine);
}

// The value of one setting in `mode`, from its option in the saved preset. Percentages stay: they
// follow the value they refer to.
std::unique_ptr<ConfigOption> in_mode(const ConfigOption &saved, Kind kind, Mode mode, const Limits &limits)
{
    std::unique_ptr<ConfigOption> option(saved.clone());
    if (auto *floats = dynamic_cast<ConfigOptionVector<double> *>(option.get())) {
        for (double &v : floats->values)
            v = scale(v, kind, mode, limits);
    } else if (auto *mixed = dynamic_cast<ConfigOptionVector<FloatOrPercent> *>(option.get())) {
        for (FloatOrPercent &v : mixed->values)
            if (!v.percent)
                v.value = scale(v.value, kind, mode, limits);
    } else if (auto *one = dynamic_cast<ConfigOptionFloatOrPercent *>(option.get())) {
        if (!one->percent)
            one->value = scale(one->value, kind, mode, limits);
    } else if (option->type() == coFloat) {
        auto *value  = static_cast<ConfigOptionFloat *>(option.get());
        value->value = scale(value->value, kind, mode, limits);
    }
    return option;
}

// The mode whose values the edited preset holds, or -1 (speeds changed by hand).
int current_mode()
{
    const PresetBundle *bundle = GUI::wxGetApp().preset_bundle;
    if (bundle == nullptr)
        return -1;
    const DynamicPrintConfig &saved  = bundle->prints.get_selected_preset().config;
    const DynamicPrintConfig &edited = bundle->prints.get_edited_preset().config;
    const Limits              limits = current_limits();
    // Standard first: when limits make two modes equal, the saved preset is the better name for it.
    for (const Mode mode : {Mode::standard, Mode::silent, Mode::sport}) { // Turbo is not offered (Tom 2026-12-19)
        bool same = true;
        for (const Key &key : keys()) {
            const ConfigOption *s = saved.option(key.name), *e = edited.option(key.name);
            if (s != nullptr && e != nullptr && in_mode(*s, key.kind, mode, limits)->serialize() != e->serialize()) {
                same = false;
                break;
            }
        }
        if (same)
            return int(mode);
    }
    return -1;
}

void apply_mode(Mode mode)
{
    GUI::Tab *tab = GUI::wxGetApp().get_tab(Preset::TYPE_PRINT);
    if (tab == nullptr || tab->get_config() == nullptr)
        return;
    const DynamicPrintConfig &saved  = GUI::wxGetApp().preset_bundle->prints.get_selected_preset().config;
    const Limits              limits = current_limits();
    DynamicPrintConfig        config = *tab->get_config();
    for (const Key &key : keys()) {
        const ConfigOption *s = saved.option(key.name);
        if (s != nullptr && config.has(key.name))
            config.set_key_value(key.name, in_mode(*s, key.kind, mode, limits).release());
    }
    // the same path as an edit by hand: changed values are marked and can be reset one by one
    tab->load_config(config);
}

void open_speed_page()
{
    // the speed settings are not shown in the simple view
    if (GUI::wxGetApp().get_mode() == comSimple)
        GUI::wxGetApp().save_mode(comAdvanced);
    GUI::wxGetApp().sidebar().jump_to_option("outer_wall_speed", Preset::TYPE_PRINT, L"Speed");
}

// ---- settings of the roles in every mode -------------------------------------------------------

// Absolute value of a speed or acceleration option, 0 for percentages and unknown options.
double absolute(const ConfigOption &option)
{
    if (const auto *floats = dynamic_cast<const ConfigOptionVector<double> *>(&option))
        return floats->values.empty() ? 0 : floats->values.front();
    if (const auto *mixed = dynamic_cast<const ConfigOptionVector<FloatOrPercent> *>(&option))
        return mixed->values.empty() || mixed->values.front().percent ? 0 : mixed->values.front().value;
    if (const auto *one = dynamic_cast<const ConfigOptionFloatOrPercent *>(&option))
        return one->percent ? 0 : one->value;
    return option.type() == coFloat ? static_cast<const ConfigOptionFloat &>(option).value : 0;
}

PerMode setting_per_mode(const char *name, const Limits &limits)
{
    PerMode                   out{};
    const DynamicPrintConfig &saved = GUI::wxGetApp().preset_bundle->prints.get_selected_preset().config;
    const ConfigOption       *s     = saved.option(name);
    if (s == nullptr)
        return out;
    for (const Key &key : keys())
        if (std::string(key.name) == name) {
            for (int m = 0; m < MODE_COUNT; ++m)
                out[m] = absolute(*in_mode(*s, key.kind, Mode(m), limits));
            break;
        }
    return out;
}

RoleSettings role_settings()
{
    struct Names
    {
        Role        role;
        const char *speed, *accel;
    };
    static const Names names[] = {
        {Role::outer_wall, "outer_wall_speed", "outer_wall_acceleration"},
        {Role::inner_wall, "inner_wall_speed", "inner_wall_acceleration"},
        {Role::sparse_infill, "sparse_infill_speed", "sparse_infill_acceleration"},
        {Role::solid_infill, "internal_solid_infill_speed", "internal_solid_infill_acceleration"},
        {Role::top_surface, "top_surface_speed", "top_surface_acceleration"},
        {Role::gap_infill, "gap_infill_speed", "default_acceleration"},
        {Role::support, "support_speed", "default_acceleration"},
        {Role::support_interface, "support_interface_speed", "default_acceleration"},
        {Role::travel, "travel_speed", "travel_acceleration"},
    };
    const Limits  limits = current_limits();
    const PerMode common = setting_per_mode("default_acceleration", limits);
    RoleSettings  out;
    for (const Names &n : names) {
        out.speed[int(n.role)] = setting_per_mode(n.speed, limits);
        PerMode accel          = setting_per_mode(n.accel, limits);
        for (int m = 0; m < MODE_COUNT; ++m)
            if (!(accel[m] > 0)) // not set or a percentage: follows the default acceleration
                accel[m] = common[m];
        out.accel[int(n.role)] = accel;
    }
    return out;
}

Role role_of(const GCodeProcessorResult::MoveVertex &move)
{
    if (move.type == EMoveType::Travel)
        return Role::travel;
    if (move.type != EMoveType::Extrude)
        return Role::fixed;
    switch (move.extrusion_role) {
    case erExternalPerimeter: return Role::outer_wall;
    case erPerimeter: return Role::inner_wall;
    case erInternalInfill: return Role::sparse_infill;
    case erSolidInfill:
    case erBottomSurface: return Role::solid_infill;
    case erTopSolidInfill: return Role::top_surface;
    case erGapFill: return Role::gap_infill;
    case erSupportMaterial:
    case erSupportTransition: return Role::support;
    case erSupportMaterialInterface: return Role::support_interface;
    default: return Role::fixed; // bridges, overhangs, skirt, brim, prime tower, ...
    }
}

double entry(const DynamicPrintConfig &config, const char *key, size_t i)
{
    const auto *v = dynamic_cast<const ConfigOptionVector<double> *>(config.option(key));
    return v == nullptr || v->values.empty() ? 0.0 : v->values[i < v->values.size() ? i : 0];
}

Estimate estimate_from(const GCodeProcessorResult &result, Mode sliced)
{
    const DynamicPrintConfig full  = GUI::wxGetApp().preset_bundle->full_config();
    const auto              *cools = full.option<ConfigOptionBools>("slow_down_for_layer_cooling");
    Estimator                estimator(role_settings(), sliced);
    double                   length = 0;
    for (size_t i = 1; i < result.moves.size(); ++i) {
        const auto &move = result.moves[i];
        // the preview splits long moves; the part with the time closes them
        length += (move.position - result.moves[i - 1].position).norm();
        const double time = move.time[0];
        if (!(time > 0)) {
            if (move.type != EMoveType::Extrude && move.type != EMoveType::Travel)
                length = 0;
            continue;
        }
        const size_t tool = move.extruder_id;
        MoveSample   s;
        s.role           = role_of(move);
        s.layer          = move.layer_id;
        s.time           = time;
        s.length         = length;
        s.speed          = move.feedrate;
        s.accel          = move.acceleration;
        s.mm3_per_mm     = s.role == Role::travel ? 0 : move.mm3_per_mm;
        s.max_volumetric = entry(full, "filament_max_volumetric_speed", tool);
        const bool cooling = cools != nullptr && !cools->values.empty() && cools->values[tool < cools->values.size() ? tool : 0] != 0;
        s.min_layer_time = cooling ? entry(full, "slow_down_layer_time", tool) : 0;
        estimator.add(s);
        length = 0;
    }
    return estimator.finish(result.print_statistics.modes[0].time);
}

double line_width(const DynamicPrintConfig &print, const char *key, double nozzle)
{
    for (const char *k : {key, "line_width"})
        if (const auto *o = print.option<ConfigOptionFloatOrPercent>(k); o != nullptr && o->value > 0)
            return o->get_abs_value(nozzle);
    return 1.125 * nozzle;
}

// Before slicing: flow hint from the settings of the filament that prints the infill.
FlowHint settings_flow_hint(double &max_volumetric)
{
    const PresetBundle       &bundle = *GUI::wxGetApp().preset_bundle;
    const DynamicPrintConfig &print  = bundle.prints.get_edited_preset().config;
    int                       tool   = 0;
    if (const ConfigOption *o = print.option("sparse_infill_filament_id"); o != nullptr && o->getInt() > 0)
        tool = o->getInt() - 1;
    else if (GUI::PartPlate *plate = GUI::wxGetApp().plater()->get_partplate_list().get_curr_plate()) {
        const std::vector<int> used = plate->get_extruders(true);
        if (!used.empty())
            tool = std::max(0, used.front() - 1);
    }
    if (size_t(tool) >= bundle.filament_presets.size())
        return FlowHint::none;
    const Preset *filament = bundle.filaments.find_preset(bundle.filament_presets[size_t(tool)], false);
    if (filament == nullptr)
        return FlowHint::none;
    max_volumetric      = entry(filament->config, "filament_max_volumetric_speed", 0);
    const double nozzle = entry(bundle.printers.get_edited_preset().config, "nozzle_diameter", size_t(tool));
    const auto  *height = print.option<ConfigOptionFloat>("layer_height");
    const double layer  = height != nullptr ? height->value : 0;
    return flow_hint(role_settings(), line_area(line_width(print, "sparse_infill_line_width", nozzle), layer),
                     line_area(line_width(print, "inner_wall_line_width", nozzle), layer), max_volumetric);
}

// Everything the times depend on, except the settings a mode changes.
size_t scene_signature()
{
    std::ostringstream s;
    GUI::Plater       &plater = *GUI::wxGetApp().plater();
    PresetBundle      &bundle = *GUI::wxGetApp().preset_bundle;
    GUI::PartPlate    *plate  = plater.get_partplate_list().get_curr_plate();
    s << plater.get_partplate_list().get_curr_plate_index();
    const Model &model = GUI::wxGetApp().model();
    for (size_t i = 0; i < model.objects.size(); ++i) {
        const ModelObject *o = model.objects[i];
        for (size_t k = 0; k < o->instances.size(); ++k) {
            if (plate == nullptr || !plate->contain_instance(int(i), int(k)))
                continue;
            const auto &m = o->instances[k]->get_matrix().matrix();
            s << '|' << o->id().id;
            for (int r = 0; r < 3; ++r)
                for (int c = 0; c < 4; ++c)
                    s << ',' << std::llround(m(r, c) * 1000.);
            for (const std::string &key : o->config.keys())
                s << ';' << key << '=' << o->config.opt_serialize(key);
            for (const ModelVolume *v : o->volumes) {
                s << ';' << v->id().id << ':' << v->mesh().its.indices.size() << ':' << v->mmu_segmentation_facets.timestamp();
                for (const std::string &key : v->config.keys())
                    s << ';' << key << '=' << v->config.opt_serialize(key);
            }
        }
    }
    std::set<std::string>     skip  = {"different_settings_to_system", "inherits_group"};
    const DynamicPrintConfig &saved = bundle.prints.get_selected_preset().config;
    for (const Key &key : keys()) {
        skip.insert(key.name);
        if (const ConfigOption *o = saved.option(key.name)) // the base of the modes does count
            s << '/' << o->serialize();
    }
    const DynamicPrintConfig full = bundle.full_config();
    for (const std::string &key : full.keys())
        if (skip.count(key) == 0)
            s << '/' << full.opt_serialize(key);
    return std::hash<std::string>()(s.str());
}

// ---- widgets ------------------------------------------------------------------------------------

constexpr int INFO_LINES = 4;
constexpr int SHOWN_MODES = 3; // Silent, Standard, Sport; the maths still knows Turbo, the bar does not offer it

wxString duration(double seconds) { return wxString::FromUTF8(format_duration(seconds)); }

class SpeedPanel : public wxPanel
{
public:
    explicit SpeedPanel(wxWindow *parent) : wxPanel(parent, wxID_ANY), m_timer(this)
    {
        SetBackgroundColour(*wxWHITE);
        GUI::wxGetApp().UpdateDarkUI(this);

        auto *title = new wxStaticText(this, wxID_ANY, _L("Print tempo"));
        title->SetFont(::Label::Head_13);
        title->SetForegroundColour(wxColour("#262E30"));
        GUI::wxGetApp().UpdateDarkUI(title);

        m_details = new ::Button(this, _L("Details"));
        m_details->SetStyle(ButtonStyle::Regular, ButtonType::Compact);
        m_details->SetToolTip(_L("Open all speed settings"));
        m_details->Bind(wxEVT_BUTTON, [](wxCommandEvent &) { GUI::wxGetApp().CallAfter([] { open_speed_page(); }); });

        m_tiles = new wxPanel(this, wxID_ANY);
        m_tiles->SetBackgroundStyle(wxBG_STYLE_PAINT);
        m_tiles->SetCursor(wxCursor(wxCURSOR_HAND));
        m_tiles->Bind(wxEVT_PAINT, [this](wxPaintEvent &) { paint_tiles(); });
        m_tiles->Bind(wxEVT_SIZE, [this](wxSizeEvent &e) { m_tiles->Refresh(); refit(); e.Skip(); });
        m_tiles->Bind(wxEVT_LEFT_UP, [this](wxMouseEvent &e) {
            if (!m_tiles->GetClientRect().Contains(e.GetPosition()))
                return;
            apply_mode(Mode(tile_at(e.GetX(), e.GetY())));
            update();
        });
        m_tiles->Bind(wxEVT_MOTION, [this](wxMouseEvent &e) {
            const int i = tile_at(e.GetX(), e.GetY());
            if (i != m_hover) {
                m_hover = i;
                m_tiles->SetToolTip(tooltip(i));
            }
            e.Skip();
        });
        m_tiles->Bind(wxEVT_LEAVE_WINDOW, [this](wxMouseEvent &e) { m_hover = -1; e.Skip(); });

        m_info = new wxPanel(this, wxID_ANY);
        m_info->SetBackgroundStyle(wxBG_STYLE_PAINT);
        m_info->Bind(wxEVT_PAINT, [this](wxPaintEvent &) { paint_info(); });
        m_info->Bind(wxEVT_SIZE, [this](wxSizeEvent &e) { m_info->Refresh(); refit(); e.Skip(); });

        auto *head = new wxBoxSizer(wxHORIZONTAL);
        head->Add(title, 1, wxALIGN_CENTER_VERTICAL);
        head->Add(m_details, 0, wxALIGN_CENTER_VERTICAL | wxLEFT, FromDIP(8));
        auto *rows = new wxBoxSizer(wxVERTICAL);
        rows->Add(head, 0, wxEXPAND);
        rows->Add(m_tiles, 0, wxEXPAND | wxTOP, FromDIP(6));
        rows->Add(m_info, 0, wxEXPAND | wxTOP, FromDIP(4));
        SetSizer(rows);
        size_widgets();

        Bind(wxEVT_TIMER, [this](wxTimerEvent &) { update(); }, m_timer.GetId());
        m_timer.Start(500);
    }

    ~SpeedPanel() override { m_timer.Stop(); }

    void rescale()
    {
        m_details->Rescale();
        size_widgets();
        Layout();
        m_tiles->Refresh();
        m_info->Refresh();
    }

private:
    int text_height(const wxFont &font) const
    {
        int w = 0, h = 0;
        GetTextExtent(wxString("Xg"), &w, &h, nullptr, nullptr, &font);
        return h;
    }

    // Tom 21.12.: everything in the sidebar follows its width. The tiles go into two or three rows when a name no
    // longer fits next to the others (before: the third tile was cut off at the right), the hints wrap and the panel
    // grows by the lines they need (before: four lines, the rest was lost).
    int tile_row_height() const { return text_height(::Label::Head_13) + text_height(::Label::Body_12) + FromDIP(16); }

    int tile_columns(int width) const
    {
        wxClientDC dc(m_tiles);
        dc.SetFont(::Label::Head_13);
        const wxString names[] = {_L("Silent"), _L("Standard"), _L("Sport")};
        int need = 0;
        for (const wxString &n : names)
            need = std::max(need, dc.GetTextExtent(n).x);
        need += FromDIP(12);
        const int gap = FromDIP(6);
        for (int cols = SHOWN_MODES; cols > 1; --cols)
            if ((width + gap) / cols - gap >= need)
                return cols;
        return 1;
    }

    int info_height(int width) const
    {
        wxClientDC dc(m_info);
        dc.SetFont(::Label::Body_12);
        const int lines = wrapped_lines(dc, m_status, width) + wrapped_lines(dc, m_hint, width);
        return std::max(INFO_LINES, lines) * text_height(::Label::Body_12);
    }

    void size_widgets()
    {
        const int width = m_tiles->GetClientSize().x;
        m_columns       = width > 0 ? tile_columns(width) : SHOWN_MODES;
        const int rows  = (SHOWN_MODES + m_columns - 1) / m_columns;
        m_tiles->SetMinSize(wxSize(FromDIP(60), rows * tile_row_height() + (rows - 1) * FromDIP(6)));
        const int info_width = m_info->GetClientSize().x;
        m_info->SetMinSize(wxSize(FromDIP(60), info_width > 0 ? info_height(info_width) : INFO_LINES * text_height(::Label::Body_12)));
    }

    // After a size change: new rows or lines need a new layout of the card (once, after the event).
    void refit()
    {
        const wxSize tiles = m_tiles->GetMinSize(), info = m_info->GetMinSize();
        size_widgets();
        if (tiles != m_tiles->GetMinSize() || info != m_info->GetMinSize())
            CallAfter([this] {
                for (wxWindow *w = this; w != nullptr; w = w->GetParent()) {
                    w->InvalidateBestSize();
                    if (w->IsTopLevel())
                        break;
                }
                GetParent()->Layout();
                for (wxWindow *w = GetParent(); w != nullptr; w = w->GetParent()) { // the sidebar page grows with it
                    D5X::Theme::refit_sidebar(w);
                    if (w->IsTopLevel())
                        break;
                }
            });
    }

    wxRect tile_rect(int i) const
    {
        const wxRect all  = m_tiles->GetClientRect();
        const int    gap  = FromDIP(6);
        const int    cols = std::max(1, m_columns);
        const int    rows = (SHOWN_MODES + cols - 1) / cols;
        const int    col = i % cols, row = i / cols;
        const int    row_h = rows > 0 ? (all.height - (rows - 1) * gap) / rows : all.height;
        const int    left  = (all.width + gap) * col / cols;
        const int    right = (all.width + gap) * (col + 1) / cols - gap;
        return wxRect(left, row * (row_h + gap), right - left, row_h);
    }

    int tile_at(int x, int y) const
    {
        for (int i = 0; i < SHOWN_MODES; ++i)
            if (tile_rect(i).Contains(x, y))
                return i;
        return std::clamp(x * std::max(1, m_columns) / std::max(1, m_tiles->GetClientSize().x), 0, SHOWN_MODES - 1);
    }

    // Seconds of a tile; estimated = not the time of a slice in this mode. < 0: none.
    double tile_time(int i, bool &estimated) const
    {
        estimated = false;
        if (m_real[i] >= 0)
            return m_real[i];
        estimated = true;
        return m_has_estimate ? m_estimate.seconds[i] : -1;
    }

    wxString tooltip(int i) const
    {
        const wxString what[] = {_L("Print quieter and gentler: 60 % speed, 50 % acceleration of the saved preset"),
                                 _L("The speeds of the saved preset"),
                                 _L("Faster: 125 % speed, 120 % acceleration, within the limits of the printer"),
                                 _L("Fastest: 150 % speed, 140 % acceleration, within the limits of the printer")};
        bool         estimated = false;
        const double time      = tile_time(i, estimated);
        if (time < 0)
            return what[i] + "\n\n" + _L("A time appears after slicing.");
        if (!estimated)
            return what[i] + "\n\n" + _L("Time of the slice in this mode.");
        return what[i] + "\n\n" +
               _L("Estimate (approx.) from the last slice: every move is recalculated with the speed and acceleration of "
                  "this mode, never above the volumetric flow of the filament and not shorter than the minimum layer time "
                  "of the cooling. First layer, bridges, overhangs, tool changes and heating keep their time. Slice in this "
                  "mode for the exact time.");
    }

    void paint_tiles()
    {
        wxAutoBufferedPaintDC dc(m_tiles);
        dc.SetBackground(wxBrush(StateColor::darkModeColorFor(*wxWHITE)));
        dc.Clear();
        const wxString names[] = {_L("Silent"), _L("Standard"), _L("Sport")};
        const wxColour track   = StateColor::darkModeColorFor(wxColour("#EEEEEE"));
        const wxColour line    = StateColor::darkModeColorFor(wxColour("#CECECE"));
        const wxColour accent  = StateColor::darkModeColorFor(wxColour("#009688"));
        const wxColour text    = StateColor::darkModeColorFor(wxColour("#262E30"));
        for (int i = 0; i < SHOWN_MODES; ++i) {
            const wxRect cell = tile_rect(i);
            const bool   chosen = i == m_mode;
            dc.SetPen(wxPen(chosen ? accent : line, 1));
            dc.SetBrush(wxBrush(chosen ? accent : track));
            dc.DrawRoundedRectangle(cell, FromDIP(8));
            dc.SetTextForeground(chosen ? wxColour(255, 255, 255) : text);

            bool           estimated = false;
            const double   time      = tile_time(i, estimated);
            const wxString value     = time < 0 ? wxString::FromUTF8("\xE2\x80\x93") :
                                       estimated ? wxString::Format(_L("approx. %s"), duration(time)) :
                                                   duration(time);
            const int first = draw_centred(dc, names[i], ::Label::Head_13, cell, cell.y + FromDIP(6));
            draw_centred(dc, value, estimated || time < 0 ? ::Label::Body_12 : ::Label::Head_12, cell, cell.y + FromDIP(8) + first);
        }
    }

    // One line centred in the cell, in a smaller font when it does not fit. Returns its height.
    int draw_centred(wxDC &dc, const wxString &text, wxFont font, const wxRect &cell, int top)
    {
        dc.SetFont(font);
        wxSize size = dc.GetTextExtent(text);
        while (size.x > cell.width - FromDIP(6) && font.GetPointSize() > 6) {
            font.SetPointSize(font.GetPointSize() - 1);
            dc.SetFont(font);
            size = dc.GetTextExtent(text);
        }
        dc.DrawText(text, cell.x + (cell.width - size.x) / 2, top);
        return size.y;
    }

    // Lines of a paragraph wrapped like draw_wrapped().
    static int wrapped_lines(wxDC &dc, const wxString &text, int width)
    {
        int               lines = 0;
        wxString          row;
        wxStringTokenizer words(text, " ");
        while (words.HasMoreTokens()) {
            const wxString word = words.GetNextToken();
            const wxString next = row.empty() ? word : row + " " + word;
            if (!row.empty() && dc.GetTextExtent(next).x > width) {
                ++lines;
                row = word;
            } else
                row = next;
        }
        return lines + (row.empty() ? 0 : 1);
    }

    // Draws a paragraph wrapped at word boundaries, returns the y below it.
    static int draw_wrapped(wxDC &dc, const wxString &text, int y, int width)
    {
        wxString          row;
        wxStringTokenizer words(text, " ");
        while (words.HasMoreTokens()) {
            const wxString word = words.GetNextToken();
            const wxString next = row.empty() ? word : row + " " + word;
            if (!row.empty() && dc.GetTextExtent(next).x > width) {
                dc.DrawText(row, 0, y);
                y += dc.GetCharHeight();
                row = word;
            } else
                row = next;
        }
        if (!row.empty()) {
            dc.DrawText(row, 0, y);
            y += dc.GetCharHeight();
        }
        return y;
    }

    void paint_info()
    {
        wxAutoBufferedPaintDC dc(m_info);
        dc.SetBackground(wxBrush(StateColor::darkModeColorFor(*wxWHITE)));
        dc.Clear();
        dc.SetFont(::Label::Body_12);
        const int width = m_info->GetClientSize().x;
        dc.SetTextForeground(StateColor::darkModeColorFor(wxColour("#6B6B6B")));
        const int y = draw_wrapped(dc, m_status, 0, width);
        dc.SetTextForeground(GUI::wxGetApp().dark_mode() ? wxColour("#F5A262") : wxColour("#A24C0C"));
        draw_wrapped(dc, m_hint, y, width);
    }

    void forget()
    {
        m_real         = {-1, -1, -1, -1};
        m_estimate     = Estimate();
        m_has_estimate = false;
        m_custom       = -1;
        m_scene        = 0;
    }

    // Takes over a new slice result and drops the times when the plate or other settings change.
    void update()
    {
        GUI::GUI_App &app = GUI::wxGetApp();
        if (!IsShownOnScreen() || app.preset_bundle == nullptr || app.plater() == nullptr || app.is_recreating_gui())
            return;
        const int       mode  = current_mode();
        GUI::PartPlate *plate = app.plater()->get_partplate_list().get_curr_plate();
        const GCodeProcessorResult *result = plate != nullptr && plate->is_slice_result_valid() ? plate->get_slice_result() : nullptr;
        const double total = result != nullptr ? result->print_statistics.modes[0].time : 0;
        if (result != nullptr && total > 0) {
            std::ostringstream key;
            key << result << ':' << result->id << ':' << result->moves.size() << ':' << total;
            // Only a new result is read: shortly after a mode change the old one still counts as valid.
            if (key.str() != m_result) {
                m_result           = key.str();
                const size_t scene = scene_signature();
                if (scene != m_scene) {
                    forget();
                    m_scene = scene;
                }
                m_custom = -1;
                if (mode < 0)
                    m_custom = total;
                else {
                    m_real[mode]   = total;
                    m_has_estimate = result->moves.size() > 1;
                    if (m_has_estimate)
                        m_estimate = estimate_from(*result, Mode(mode));
                }
            }
        } else {
            m_result.clear();
            if (m_scene != 0 && scene_signature() != m_scene)
                forget();
        }

        const bool known = m_has_estimate || std::any_of(m_real.begin(), m_real.end(), [](double t) { return t >= 0; });
        wxString   status, hint;
        if (m_custom >= 0)
            status = wxString::Format(_L("Last slice with your own speeds: %s. Choose a mode and slice to compare."), duration(m_custom));
        else if (!known)
            status = _L("A time appears after slicing.");
        else
            status = _L("approx. = estimated from the last slice");

        double         max_volumetric = m_estimate.max_volumetric;
        const FlowHint flow           = m_has_estimate ? flow_hint(m_estimate.flow_limited) : settings_flow_hint(max_volumetric);
        if (flow == FlowHint::faster_little) // the hint about Turbo alone went with the Turbo tile
            hint = wxString::Format(_L("Filament flow limits the speed (max. %s mm3/s): Sport gains little with this filament."), wxString::Format("%.0f", max_volumetric));

        std::ostringstream shown;
        shown << mode;
        for (int i = 0; i < SHOWN_MODES; ++i) {
            bool         estimated = false;
            const double time      = tile_time(i, estimated);
            shown << ':' << std::llround(time) << estimated;
        }
        if (shown.str() != m_shown) {
            m_shown = shown.str();
            m_mode  = mode;
            m_hover = -1;
            m_tiles->Refresh();
        }
        if (status != m_status || hint != m_hint) {
            m_status = status;
            m_hint   = hint;
            m_info->SetToolTip(hint.empty() ? status : status + "\n" + hint);
            m_info->Refresh();
            refit();
        }
    }

    wxTimer     m_timer;
    ::Button   *m_details = nullptr;
    wxPanel    *m_tiles   = nullptr;
    wxPanel    *m_info    = nullptr;
    int         m_mode    = -1;
    int         m_hover   = -1;
    int         m_columns = SHOWN_MODES; // tiles side by side (Tom 21.12.: fewer when the sidebar is narrow)
    PerMode     m_real{-1, -1, -1, -1};
    Estimate    m_estimate;
    bool        m_has_estimate = false;
    double      m_custom       = -1;
    size_t      m_scene        = 0;
    std::string m_result, m_shown;
    wxString    m_status, m_hint;
};

} // namespace

int  selected_speed_mode() { return current_mode(); }
void set_speed_mode(int mode) { apply_mode(Mode(mode)); }

SpeedBar make_speed_bar(wxWindow *parent)
{
    auto *panel = new SpeedPanel(parent);
    return {panel, [panel] { panel->rescale(); }};
}

}}} // namespace Slic3r::D5X::speed
