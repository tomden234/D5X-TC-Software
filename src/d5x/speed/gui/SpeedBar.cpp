// D5XSlicer (D5X-TC) - speed bar of the sidebar, see SpeedBar.hpp.
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
#include "SpeedBar.hpp"

#include "d5x/speed/SpeedModes.hpp"
#include "d5x/theme/gui/SegmentedControl.hpp"

#include "libslic3r/PresetBundle.hpp"
#include "libslic3r/PrintConfig.hpp"
#include "libslic3r/Utils.hpp"
#include "slic3r/GUI/GUI_App.hpp"
#include "slic3r/GUI/I18N.hpp"
#include "slic3r/GUI/Plater.hpp"
#include "slic3r/GUI/Tab.hpp"
#include "slic3r/GUI/Widgets/Button.hpp"
#include "slic3r/GUI/Widgets/Label.hpp"
#include "slic3r/GUI/Widgets/StateColor.hpp"

#include <boost/nowide/fstream.hpp>

#include <wx/panel.h>
#include <wx/sizer.h>
#include <wx/stattext.h>

#include <memory>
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
    // the printing limits of the machine description belong to the D5X-TC only
    const auto *model = dynamic_cast<const ConfigOptionString *>(printer.option("printer_model"));
    const Limits base = model != nullptr && model->value.rfind("D5X", 0) == 0 ? machine_description_limits() : Limits{};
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
    for (const Mode mode : {Mode::standard, Mode::silent, Mode::sport, Mode::turbo}) {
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

} // namespace

SpeedBar make_speed_bar(wxWindow *parent)
{
    auto *panel = new wxPanel(parent, wxID_ANY);
    panel->SetBackgroundColour(*wxWHITE);
    GUI::wxGetApp().UpdateDarkUI(panel);

    auto *title = new wxStaticText(panel, wxID_ANY, _L("Print tempo"));
    title->SetFont(::Label::Head_13);
    title->SetForegroundColour(wxColour("#262E30"));
    GUI::wxGetApp().UpdateDarkUI(title);

    auto *modes = new Theme::SegmentedControl(panel, {_L("Silent"), _L("Standard"), _L("Sport"), _L("Turbo")},
                                              [](int i) { apply_mode(Mode(i)); });
    modes->set_tooltips({_L("Print quieter and gentler: 60 % speed, 50 % acceleration of the saved preset"),
                         _L("The speeds of the saved preset"),
                         _L("Faster: 125 % speed, 120 % acceleration, within the limits of the printer"),
                         _L("Fastest: 150 % speed, 140 % acceleration, within the limits of the printer")});

    auto *details = new ::Button(panel, _L("Details"));
    details->SetStyle(ButtonStyle::Regular, ButtonType::Compact);
    details->SetToolTip(_L("Open all speed settings"));
    details->Bind(wxEVT_BUTTON, [](wxCommandEvent &) { GUI::wxGetApp().CallAfter([] { open_speed_page(); }); });

    auto *row = new wxBoxSizer(wxHORIZONTAL);
    row->Add(title, 0, wxALIGN_CENTER_VERTICAL | wxRIGHT, panel->FromDIP(8));
    row->Add(modes, 1, wxALIGN_CENTER_VERTICAL);
    row->Add(details, 0, wxALIGN_CENTER_VERTICAL | wxLEFT, panel->FromDIP(8));
    panel->SetSizer(row);

    panel->Bind(wxEVT_IDLE, [panel, modes](wxIdleEvent &e) {
        e.Skip();
        if (panel->IsShownOnScreen())
            modes->set_selection(current_mode());
    });

    return {panel, [modes, details, panel] {
                modes->rescale();
                details->Rescale();
                panel->Layout();
            }};
}

}}} // namespace Slic3r::D5X::speed
