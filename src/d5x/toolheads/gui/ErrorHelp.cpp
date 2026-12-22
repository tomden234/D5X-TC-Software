// D5XSlicer (DTC) - slicing errors in plain words with a fix button, see ErrorHelp.hpp.
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
#include "ErrorHelp.hpp"

#include "d5x/toolheads/ErrorFix.hpp"

#include "libslic3r/Flow.hpp"
#include "libslic3r/LocalesUtils.hpp"
#include "libslic3r/Model.hpp"
#include "libslic3r/Print.hpp"
#include "libslic3r/PrintConfig.hpp"
#include "libslic3r/PresetBundle.hpp"
#include "slic3r/GUI/GUI_App.hpp"
#include "slic3r/GUI/GUI_ObjectList.hpp"
#include "slic3r/GUI/I18N.hpp"
#include "slic3r/GUI/Plater.hpp"
#include "slic3r/GUI/Tab.hpp"
#include "slic3r/GUI/format.hpp"

#include <boost/log/trivial.hpp>

#include <algorithm>
#include <cstdio>
#include <limits>
#include <map>
#include <vector>

namespace Slic3r { namespace D5X { namespace Toolheads {

namespace {

using GUI::wxGetApp;

// Print::validate() returns its messages translated; the same msgid translated here is the same text.
bool is(const StringObjectException &e, const char *msgid) { return e.string == GUI::I18N::translate_utf8(msgid); }

// for texts only: writes a decimal comma on a German system, config values need float_to_string_decimal_point()
std::string mm(double v)
{
    char b[32];
    std::snprintf(b, sizeof b, "%.2f", v);
    return b;
}

const ModelObject *model_object_of(const StringObjectException &e)
{
    if (const auto *po = dynamic_cast<const PrintObjectBase *>(e.object))
        return po->model_object();
    if (const auto *mo = dynamic_cast<const ModelObject *>(e.object))
        return mo;
    if (const auto *mi = dynamic_cast<const ModelInstance *>(e.object))
        return mi->get_object();
    return nullptr;
}

int index_of(const ModelObject *mo)
{
    const auto &objects = wxGetApp().model().objects;
    const auto  it      = std::find(objects.begin(), objects.end(), mo);
    return it == objects.end() ? -1 : int(it - objects.begin());
}

// One setting, on the object (only this part changes) or in the process (all parts).
struct Fix
{
    std::string key, value;
    bool        on_object = false;
};

bool apply(const std::vector<Fix> &fixes, ObjectID object_id)
{
    auto &objects = wxGetApp().model().objects;
    int   idx     = -1;
    for (size_t i = 0; i < objects.size(); ++i)
        if (objects[i]->id() == object_id)
            idx = int(i);
    DynamicPrintConfig process;
    bool               object_changed = false;
    {
        GUI::Plater::TakeSnapshot snapshot(wxGetApp().plater(), "DTC (5X) fix slicing error");
        for (const Fix &f : fixes) {
            if (f.on_object && idx >= 0) {
                ModelObject             &o = *objects[size_t(idx)];
                ConfigSubstitutionContext ctx(ForwardCompatibilitySubstitutionRule::Disable);
                o.config.set_deserialize(f.key, f.value, ctx);
                for (ModelVolume *v : o.volumes) // a part's own value would hide the object's
                    v->config.erase(f.key);
                object_changed = true;
            } else
                process.set_deserialize_strict(f.key, f.value);
        }
    }
    if (object_changed) {
        if (GUI::ObjectList *list = wxGetApp().obj_list())
            list->update_info_items(size_t(idx));
        wxGetApp().plater()->changed_object(idx);
    }
    if (!process.empty())
        if (GUI::Tab *tab = wxGetApp().get_tab(Preset::TYPE_PRINT)) {
            tab->load_config(process);
            wxGetApp().plater()->update_project_dirty_from_presets();
        }
    BOOST_LOG_TRIVIAL(info) << "D5X: slicing error fixed by the button (" << fixes.size() << " settings)";
    return true;
}

// filament option of each line width (the feature is printed with that filament's nozzle)
const std::map<std::string, FlowRole> &width_roles()
{
    static const std::map<std::string, FlowRole> roles = {
        {"inner_wall_line_width", frPerimeter},       {"outer_wall_line_width", frExternalPerimeter},
        {"sparse_infill_line_width", frInfill},       {"internal_solid_infill_line_width", frSolidInfill},
        {"top_surface_line_width", frTopSolidInfill}, {"bridge_line_width", frPerimeter}};
    return roles;
}

// the smallest nozzle that prints this feature of the object, or 0
double feature_nozzle(const StringObjectException &e)
{
    const auto *po    = dynamic_cast<const PrintObject *>(e.object);
    const auto  found = width_roles().find(e.opt_key);
    if (po == nullptr || found == width_roles().end())
        return 0.;
    double nozzle = std::numeric_limits<double>::max();
    for (const PrintRegion &region : po->all_regions())
        nozzle = std::min(nozzle, nozzle_diameter_for_filament(po->print()->config(), region.extruder(found->second),
                                                               po->print()->is_BBL_printer()));
    return nozzle == std::numeric_limits<double>::max() ? 0. : nozzle;
}

double smallest_used_nozzle()
{
    const auto *n = wxGetApp().preset_bundle->printers.get_edited_preset().config.option<ConfigOptionFloats>("nozzle_diameter");
    double      s = std::numeric_limits<double>::max();
    if (n != nullptr)
        for (double d : n->values)
            if (d > 0.)
                s = std::min(s, d);
    return s == std::numeric_limits<double>::max() ? 0.4 : s;
}

// what the part is called in the text
std::string part_name(const ModelObject *mo) { return mo != nullptr ? "„" + mo->name + "“" : _u8L("the plate"); }

std::string lines(const std::string &what, const std::string &why, const std::string &todo)
{
    // TRN: plain words of a slicing error: what happened, why, and what the button does.
    return GUI::format(_u8L("%1%\nCause: %2%\nFix: %3%"), what, why, todo);
}

} // namespace

bool explain(const StringObjectException &e, ErrorHelp &out)
{
    if (wxGetApp().preset_bundle == nullptr || wxGetApp().plater() == nullptr)
        return false;
    const ModelObject *mo  = model_object_of(e);
    const ObjectID     oid = mo != nullptr ? mo->id() : ObjectID();
    const auto        *po  = dynamic_cast<const PrintObject *>(e.object);
    std::vector<Fix>   fixes;

    if ((is(e, "Line width too small") || is(e, "Line width too large")) && width_roles().count(e.opt_key) && po != nullptr) {
        const double nozzle = feature_nozzle(e), layer = po->config().layer_height.value;
        if (nozzle <= 0.)
            return false;
        const double width = fixed_line_width(nozzle, layer);
        const bool   thin  = is(e, "Line width too small");
        out.text = lines(thin ? GUI::format(_u8L("The line width \"%1%\" of %2% is too small."), e.opt_key, part_name(mo))
                               : GUI::format(_u8L("The line width \"%1%\" of %2% is too large."), e.opt_key, part_name(mo)),
                         thin ? GUI::format(_u8L("A line must be wider than the layer is high (%1% mm). This part prints with the %2% mm nozzle."),
                                             mm(layer), mm(nozzle))
                               : GUI::format(_u8L("A line may be at most 5 times as wide as its nozzle (%1% mm)."), mm(nozzle)),
                         GUI::format(_u8L("Set %1% mm for this part only."), mm(width)));
        out.link = GUI::format(_u8L("Apply: %1% = %2% mm"), e.opt_key, mm(width));
        fixes.push_back({e.opt_key, float_to_string_decimal_point(width, 2), true});
    } else if (is(e, "Bridge line width must not exceed nozzle diameter")) {
        out.text = lines(GUI::format(_u8L("The bridge line width of %1% is wider than its nozzle."), part_name(mo)),
                         _u8L("A bridge is drawn in the air; a line wider than the nozzle sags."),
                         // xgettext:no-c-format, no-boost-format
                         _u8L("Set the bridge line width to 100 % of the nozzle for this part."));
        // xgettext:no-c-format, no-boost-format
        out.link = _u8L("Apply: bridge line width = 100 %");
        fixes.push_back({"bridge_line_width", "100%", true});
    } else if (is(e, "Layer height cannot exceed nozzle diameter.")) {
        const double nozzle = smallest_used_nozzle();
        const bool   first  = e.opt_key == "initial_layer_print_height";
        const double h      = first ? fixed_first_layer_height(nozzle) : fixed_layer_height(nozzle);
        out.text = lines(first ? GUI::format(_u8L("The first layer is too high for the smallest nozzle in use (at most %1% mm)."), mm(h))
                               : _u8L("The layer height is higher than the smallest nozzle in use."),
                         GUI::format(_u8L("The %1% mm nozzle cannot print a layer this high. Usually a process for a larger nozzle is selected while a part uses the small nozzle."),
                                     mm(nozzle)),
                         GUI::format(_u8L("Set %1% mm in the process."), mm(h)));
        out.link = GUI::format(_u8L("Apply: %1% = %2% mm"), first ? "initial_layer_print_height" : "layer_height", mm(h));
        fixes.push_back({first ? "initial_layer_print_height" : "layer_height", float_to_string_decimal_point(h, 2), false});
    } else if (is(e, "Support enforcers are used but support is not enabled. Please enable support.")) {
        out.text = lines(_u8L("Support enforcers are painted, but support is switched off."),
                         _u8L("Without support the painted areas would print in the air."), _u8L("Switch support on in the process."));
        out.link = _u8L("Apply: switch support on");
        fixes.push_back({"enable_support", "1", false});
    } else if (is(e, "A prime tower is not supported in \u201cBy object\u201d print.")) {
        out.text = lines(_u8L("The prime tower does not work when the parts print one after the other."),
                         _u8L("Print sequence \"By object\" finishes one part before the next; the tower would have to grow with each."),
                         _u8L("Print the parts layer by layer."));
        out.link = _u8L("Apply: print sequence = by layer");
        fixes.push_back({"print_sequence", "by layer", false});
    } else if (is(e, "A prime tower is not supported when adaptive layer height is on. It requires that all objects have the same layer height.")) {
        out.text = lines(_u8L("The prime tower needs the same layers for all parts."), _u8L("Adaptive layer height gives each part its own layers."),
                         _u8L("Switch adaptive layer height off."));
        out.link = _u8L("Apply: adaptive layer height off");
        fixes.push_back({"adaptive_layer_height", "0", mo != nullptr && mo->config.has("adaptive_layer_height")});
    } else if (is(e, "A prime tower requires that all objects have the same layer height.") ||
               is(e, "A prime tower requires that all objects are sliced with the same layer height.")) {
        out.text = lines(_u8L("The parts have different layer heights."), _u8L("The prime tower changes the tool once per layer; every part must have the same layers."),
                         _u8L("Use the layer height of the process for every part (the parts' own layer heights are removed)."));
        out.link = _u8L("Apply: one layer height for all parts");
        out.action = [](wxEvtHandler *) {
            GUI::Plater::TakeSnapshot snapshot(wxGetApp().plater(), "DTC (5X) one layer height");
            auto &objects = wxGetApp().model().objects;
            for (size_t i = 0; i < objects.size(); ++i)
                if (objects[i]->config.erase("layer_height") | objects[i]->config.erase("adaptive_layer_height"))
                    wxGetApp().plater()->changed_object(int(i));
            return true;
        };
        return true;
    } else if (is(e, "Spiral (vase) mode does not work when an object contains more than one material.")) {
        out.text = lines(_u8L("Spiral vase mode cannot change the tool."), _u8L("The part uses more than one filament; the spiral prints one endless line."),
                         _u8L("Switch spiral vase mode off."));
        out.link = _u8L("Apply: spiral vase off");
        fixes.push_back({"spiral_mode", "0", false});
    } else
        return false;

    out.action = [fixes, oid](wxEvtHandler *) { return apply(fixes, oid); };
    return true;
}

}}} // namespace Slic3r::D5X::Toolheads
