// D5X: see ImportColoursDialog.hpp.
// Copyright (c) 2026 DTC project. License: AGPL-3.0.
#include "ImportColoursDialog.hpp"

#include "d5x/ToolDockIds.hpp"
#include "d5x/color/ImportColours.hpp"

#include "libslic3r/AppConfig.hpp"
#include "libslic3r/Model.hpp"
#include "libslic3r/PresetBundle.hpp"
#include "libslic3r/PrintConfig.hpp"
#include "libslic3r/TriangleSelector.hpp"
#include "slic3r/GUI/GUI_App.hpp"
#include "slic3r/GUI/I18N.hpp"
#include "slic3r/GUI/NotificationManager.hpp"
#include "slic3r/GUI/Plater.hpp"
#include "slic3r/GUI/Widgets/StateColor.hpp"
#include "slic3r/GUI/format.hpp"

#include <wx/button.h>
#include <wx/dialog.h>
#include <wx/radiobut.h>
#include <wx/sizer.h>
#include <wx/stattext.h>

#include <algorithm>
#include <cmath>
#include <map>
#include <set>
#include <string>
#include <vector>

namespace Slic3r { namespace D5X { namespace Color {

namespace {

wxString mm(double v) { return wxString::FromDouble(v, 2); }

// Filaments (zero-based) the objects of the model use: of objects, of parts and in the colour painting.
std::vector<int> used_filaments(const Model &model)
{
    std::set<int> ids;
    for (const ModelObject *o : model.objects) {
        if (o->config.has("extruder"))
            ids.insert(o->config.extruder());
        for (const ModelVolume *v : o->volumes) {
            if (v->config.has("extruder"))
                ids.insert(v->config.extruder());
            for (int e : v->get_extruders())
                ids.insert(e);
        }
    }
    std::vector<int> out;
    for (int id : ids)
        if (id >= 1 && std::size_t(id) < std::tuple_size<EnforcerBlockerStateMap>::value)
            out.push_back(id - 1);
    return out;
}

struct Question : wxDialog
{
    wxRadioButton *all_heads = nullptr, *standard_heads = nullptr, *ours = nullptr, *theirs = nullptr;
    wxStaticText  *result = nullptr;
    std::size_t    colours = 0, heads_all = 0, heads_standard = 0;

    Question(wxWindow *parent, std::size_t colours_, const std::vector<double> &nozzles, const std::vector<int> &standard, bool has_colours)
        : wxDialog(parent, wxID_ANY, _L("Colours of the model"), wxDefaultPosition, wxDefaultSize, wxDEFAULT_DIALOG_STYLE)
        , colours(colours_), heads_all(nozzles.size()), heads_standard(standard.size())
    {
        SetBackgroundColour(StateColor::darkModeColorFor(*wxWHITE));
        const double   standard_mm = nozzles[std::size_t(standard.front())];
        std::set<long> other;
        for (double d : nozzles)
            if (std::lround(d * 100.) != std::lround(standard_mm * 100.))
                other.insert(std::lround(d * 100.));
        wxString others;
        for (long o : other)
            others += (others.empty() ? wxString() : wxString(", ")) + mm(o / 100.) + " mm";

        auto *rows = new wxBoxSizer(wxVERTICAL);
        // TRN %1% number of colours, %2% number of heads, %3% nozzle diameter in mm
        auto *intro = new wxStaticText(this, wxID_ANY, GUI::format_wxstr(_L("The model has %1% colours. The DTC (5X) has %2% heads with the %3% mm nozzle."),
                                                                         colours, heads_standard, mm(standard_mm)));
        rows->Add(intro, 0, wxALL, FromDIP(12));

        auto *heads_title = new wxStaticText(this, wxID_ANY, _L("Heads"));
        heads_title->SetFont(heads_title->GetFont().Bold());
        rows->Add(heads_title, 0, wxLEFT | wxRIGHT, FromDIP(12));
        // TRN %1% nozzle diameters ("0.25 mm, 1.00 mm"), %2% number of heads
        all_heads = new wxRadioButton(this, wxID_ANY, GUI::format_wxstr(_L("Also use the heads with %1%: up to %2% colours"), others, heads_all),
                                      wxDefaultPosition, wxDefaultSize, wxRB_GROUP);
        // TRN %1% number of heads, %2% nozzle diameter in mm
        standard_heads = new wxRadioButton(this, wxID_ANY, GUI::format_wxstr(_L("Only the %1% heads with the %2% mm nozzle"), heads_standard, mm(standard_mm)));
        rows->Add(all_heads, 0, wxLEFT | wxRIGHT | wxTOP, FromDIP(12));
        rows->Add(standard_heads, 0, wxLEFT | wxRIGHT | wxTOP, FromDIP(12));

        auto *colours_title = new wxStaticText(this, wxID_ANY, _L("Colours"));
        colours_title->SetFont(colours_title->GetFont().Bold());
        rows->Add(colours_title, 0, wxLEFT | wxRIGHT | wxTOP, FromDIP(12));
        ours   = new wxRadioButton(this, wxID_ANY, _L("Our colours: the heads keep the colours set in the slicer"), wxDefaultPosition, wxDefaultSize, wxRB_GROUP);
        theirs = new wxRadioButton(this, wxID_ANY, _L("Colours of the model: the heads take the colours of the model"));
        rows->Add(ours, 0, wxLEFT | wxRIGHT | wxTOP, FromDIP(12));
        rows->Add(theirs, 0, wxLEFT | wxRIGHT | wxTOP, FromDIP(12));
        if (!has_colours) { // the file names no colours
            ours->SetValue(true);
            theirs->Enable(false);
        }

        result = new wxStaticText(this, wxID_ANY, wxEmptyString);
        rows->Add(result, 0, wxALL, FromDIP(12));
        auto *ok = new wxButton(this, wxID_OK, _L("OK"));
        ok->SetDefault();
        rows->Add(ok, 0, wxALIGN_RIGHT | wxLEFT | wxRIGHT | wxBOTTOM, FromDIP(12));

        const AppConfig *cfg = GUI::wxGetApp().app_config;
        if (cfg != nullptr && cfg->get("d5x_import_heads") == "standard")
            standard_heads->SetValue(true);
        else
            all_heads->SetValue(true);
        if (cfg != nullptr && cfg->get("d5x_import_colours") == "model" && has_colours)
            theirs->SetValue(true);
        else
            ours->SetValue(true);
        for (wxRadioButton *b : {all_heads, standard_heads})
            b->Bind(wxEVT_RADIOBUTTON, [this](wxCommandEvent &) { update(); });
        update();
        SetSizerAndFit(rows);
        GUI::wxGetApp().UpdateDlgDarkUI(this);
        CentreOnParent();
    }

    void update()
    {
        const std::size_t heads = all_heads->GetValue() ? heads_all : heads_standard;
        if (colours > heads)
            // TRN %1% number of colours, %2% number of heads
            result->SetLabel(GUI::format_wxstr(_L("%1% colours get no head of their own: each is printed with the most similar colour of the model (%2% heads)."),
                                               colours - heads, heads));
        else
            result->SetLabel(_L("Every colour gets a head of its own."));
    }
};

} // namespace

bool import_model_colours(wxWindow *parent, Model &model, const std::vector<std::string> &file_colours)
{
    PresetBundle *bundle = GUI::wxGetApp().preset_bundle;
    if (bundle == nullptr)
        return false;
    const DynamicPrintConfig &printer = bundle->printers.get_edited_preset().config;
    if (!printer.has("printer_model") || !D5X::is_printer_model(printer.opt_string("printer_model")))
        return false;
    const auto *diameters = printer.option<ConfigOptionFloats>("nozzle_diameter");
    if (diameters == nullptr || diameters->values.empty())
        return false;
    const std::vector<double> &nozzles  = diameters->values;
    const std::vector<int>     standard = standard_slots(nozzles);
    const std::vector<int>     used     = used_filaments(model);
    if (standard.empty() || used.empty())
        return false;
    if (used.size() <= standard.size()) {
        // Tom 2026-12-20: new content goes to the 0.5 mm heads, the 0.25 mm and the 1.0 mm head only when chosen. Up to
        // six colours all fit there, so nothing is asked: the colours go to the 0.5 mm heads in the order of the file,
        // the heads keep their colours, and a notification says so.
        const ImportPlan plan = plan_import(used, {}, standard, {}, true);
        bool             moves = false;
        for (const auto &[from, to] : plan.slot_of)
            moves = moves || from != to;
        if (!moves)
            return false;
        remap_model_filament_slots(model, plan.slot_of);
        const wxString text = GUI::format_wxstr(_L("The %1% colours of the model were put on the heads with the %2% mm nozzle."), used.size(),
                                                mm(nozzles[std::size_t(standard.front())]));
        GUI::wxGetApp().CallAfter([text] {
            if (GUI::Plater *plater = GUI::wxGetApp().plater())
                plater->get_notification_manager()->push_notification(std::string(text.utf8_str()));
        });
        return true;
    }

    std::vector<Rgb8> theirs; // colours of the file, as far as they can be read
    for (const std::string &text : file_colours) {
        Rgb8 c;
        if (!parse_hex(text, c))
            break;
        theirs.push_back(c);
    }
    const bool has_colours = !theirs.empty() && std::size_t(used.back()) < theirs.size();
    if (!has_colours)
        theirs.clear();

    Question question(parent, used.size(), nozzles, standard, has_colours);
    question.ShowModal(); // closing the window takes the choice that is shown
    const bool all_heads = question.all_heads->GetValue();
    const bool keep_ours = question.ours->GetValue();
    if (AppConfig *cfg = GUI::wxGetApp().app_config) {
        cfg->set("d5x_import_heads", all_heads ? "all" : "standard");
        if (has_colours)
            cfg->set("d5x_import_colours", keep_ours ? "ours" : "model");
    }

    DynamicPrintConfig &project = bundle->project_config;
    std::vector<Rgb8>   ours(nozzles.size());
    if (const auto *colours = project.option<ConfigOptionStrings>("filament_colour"))
        for (std::size_t i = 0; i < ours.size() && i < colours->values.size(); ++i)
            parse_hex(colours->values[i], ours[i]);

    const ImportPlan plan = plan_import(used, theirs, all_heads ? all_slots(nozzles) : standard, ours, keep_ours);
    if (plan.slot_of.empty())
        return false;
    remap_model_filament_slots(model, plan.slot_of);

    if (!keep_ours && !plan.model_colour.empty()) {
        // as PlaterPresetComboBox::sync_colour_config() does it for one head
        auto *colour = static_cast<ConfigOptionStrings *>(project.option("filament_colour")->clone());
        auto *multi  = project.has("filament_multi_colour") ? static_cast<ConfigOptionStrings *>(project.option("filament_multi_colour")->clone()) : nullptr;
        auto *type   = project.has("filament_colour_type") ? static_cast<ConfigOptionStrings *>(project.option("filament_colour_type")->clone()) : nullptr;
        for (const auto &[slot, rgb] : plan.model_colour) {
            const std::size_t i   = std::size_t(slot);
            const std::string hex = to_hex(rgb);
            if (i < colour->values.size())
                colour->values[i] = hex;
            if (multi != nullptr && i < multi->values.size())
                multi->values[i] = hex;
            if (type != nullptr && i < type->values.size())
                type->values[i] = "1";
        }
        DynamicPrintConfig changed;
        changed.set_key_value("filament_colour", colour);
        if (multi != nullptr)
            changed.set_key_value("filament_multi_colour", multi);
        if (type != nullptr)
            changed.set_key_value("filament_colour_type", type);
        project.apply(changed);
        bundle->export_selections(*GUI::wxGetApp().app_config);
        // the lists and the 3D view follow once the file is loaded (this runs in the middle of the import)
        GUI::wxGetApp().CallAfter([changed] {
            if (GUI::Plater *plater = GUI::wxGetApp().plater()) {
                plater->update_project_dirty_from_presets();
                plater->sidebar().update_presets(Preset::TYPE_FILAMENT);
                plater->on_config_change(changed);
            }
        });
    }
    return true;
}

}}} // namespace Slic3r::D5X::Color
