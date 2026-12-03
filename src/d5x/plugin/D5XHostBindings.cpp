// D5X: Python plugin host extension `orca.host.d5x` (AP5) - see D5XHostBindings.hpp.
// License: AGPL-3.0, same as OrcaSlicer (see LICENSE.txt).
//
// NOT BUILT YET (2026-12-02): written against OrcaSlicer v2.5.3 sources, compiled for the first
// time when the D5X build (D5X_ENABLE=ON) runs. See Software/Slicer/02_ergebnisse/AP5/ERGEBNIS.md.
#include "d5x/plugin/D5XHostBindings.hpp"
#include "d5x/segmentation/SegmentPaint.hpp"

#include "libslic3r/Model.hpp"
#include "slic3r/GUI/3DScene.hpp"
#include "slic3r/GUI/GLCanvas3D.hpp"
#include "slic3r/GUI/Selection.hpp"
#include "slic3r/GUI/GUI_App.hpp"
#include "slic3r/GUI/GUI_ObjectList.hpp"
#include "slic3r/GUI/Plater.hpp"
#include "slic3r/GUI/Gizmos/GLGizmosManager.hpp"
#include "slic3r/plugin/host/PluginHostUi.hpp"

#include <pybind11/stl.h>

#include <stdexcept>
#include <string>
#include <vector>

#include <wx/app.h>

namespace py = pybind11;

namespace Slic3r {
namespace D5X {
namespace {

GUI::Plater& plater_or_throw()
{
    if (wxTheApp == nullptr || GUI::wxGetApp().plater() == nullptr)
        throw std::runtime_error("OrcaSlicer plater is not available");
    return *GUI::wxGetApp().plater();
}

ModelVolume& volume_or_throw(Model& model, int object_index, int volume_index)
{
    if (object_index < 0 || object_index >= int(model.objects.size()))
        throw py::index_error("object_index out of range");
    ModelObject* object = model.objects[size_t(object_index)];
    if (volume_index < 0 || volume_index >= int(object->volumes.size()))
        throw py::index_error("volume_index out of range");
    ModelVolume* volume = object->volumes[size_t(volume_index)];
    if (!volume->is_model_part())
        throw py::value_error("only model parts can be colour painted");
    return *volume;
}

// Selected object/volume in the 3D scene (first selected instance), or None.
py::object selected_object()
{
    int obj_idx = -1, vol_idx = -1;
    // The selection belongs to the UI thread; only plain ints cross back (GIL released there).
    PluginHostUi::run_on_ui_thread([&obj_idx, &vol_idx]() {
        const GUI::Selection& selection = plater_or_throw().get_selection();
        if (selection.is_empty())
            return;
        obj_idx = selection.get_object_idx();
        if (selection.is_single_volume() || selection.is_single_modifier())
            vol_idx = selection.get_first_volume()->volume_idx();
    });
    if (obj_idx < 0)
        return py::none();
    py::dict d;
    d["object_index"] = obj_idx;
    d["volume_index"] = vol_idx; // -1: whole object selected
    return std::move(d);
}

py::dict apply_segment_labels(int object_index, int volume_index, const std::vector<int>& facet_states,
                              bool keep_existing, const std::string& snapshot_name)
{
    SegmentPaintResult result;
    std::string        error;
    // Everything that touches the model and the GUI runs on the UI thread (GIL released there).
    PluginHostUi::run_on_ui_thread([&]() {
        GUI::Plater& plater = plater_or_throw();
        ModelVolume& volume = volume_or_throw(plater.model(), object_index, volume_index);
        error = validate_facet_states(volume, facet_states);
        if (!error.empty())
            return;
        GUI::GLCanvas3D* canvas = plater.canvas3D();
        // An open painting gizmo would write its own (old) selectors back when it closes.
        if (canvas != nullptr)
            canvas->get_gizmos_manager().reset_all_states();
        {
            GUI::Plater::TakeSnapshot snapshot(&plater, snapshot_name);
            result = apply_facet_states(volume, facet_states, keep_existing);
        }
        // Same refresh as TextureDisplacementBakeJob::finalize().
        if (GUI::ObjectList* obj_list = GUI::wxGetApp().obj_list())
            obj_list->update_info_items(size_t(object_index));
        plater.changed_object(*volume.get_object());
    });
    if (!error.empty())
        throw py::value_error(error);
    py::dict d;
    d["triangles"] = result.triangles;
    d["painted"]   = result.painted;
    d["cleared"]   = result.cleared;
    d["kept"]      = result.kept;
    return d;
}

} // namespace

void register_host_bindings(py::module_& host)
{
    auto d5x = host.def_submodule("d5x", "D5XSlicer extensions (D5X-TC). Only present in D5X builds.");
    d5x.def("api_version", []() { return HOST_API_VERSION; }, "Version of the orca.host.d5x API.");
    d5x.def("max_tools", []() { return SEGMENT_MAX_STATE; }, "Number of tools the D5X-TC paints with (T0..T7).");
    d5x.def("selected_object", &selected_object,
            "Selected object as {object_index, volume_index} (volume_index -1 = whole object), or None.");
    d5x.def("apply_segment_labels", &apply_segment_labels, py::arg("object_index"), py::arg("volume_index"),
            py::arg("facet_states"), py::arg("keep_existing") = false,
            py::arg("snapshot_name") = std::string("D5X: Teile erkennen"),
            "Write one paint state per triangle of the volume into its colour painting (undoable).\n"
            "States: -1 keep, 0 not painted (volume filament), 1..8 = T0..T7. Returns counts.");
}

} // namespace D5X
} // namespace Slic3r
