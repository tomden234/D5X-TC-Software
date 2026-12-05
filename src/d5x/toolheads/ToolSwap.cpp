// D5XSlicer (D5X-TC) - toolheads tab: exchange two tools, see ToolSwap.hpp.
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
#include "ToolSwap.hpp"

#include "libslic3r/FilamentMixer.hpp"
#include "libslic3r/Model.hpp"
#include "libslic3r/PrintConfig.hpp"
#include "libslic3r/TriangleSelector.hpp"

#include <algorithm>
#include <utility>

namespace Slic3r { namespace D5X { namespace Toolheads {

const std::vector<std::string> &filament_keys()
{
    static const std::vector<std::string> keys = {
        "outer_wall_filament_id",        "inner_wall_filament_id",  "sparse_infill_filament_id",
        "internal_solid_filament_id",    "top_surface_filament_id", "bottom_surface_filament_id",
        "support_filament",              "support_interface_filament", "wipe_tower_filament"};
    return keys;
}

namespace {

bool swap_config(ModelConfig &config, const std::string &key, int a, int b)
{
    const ConfigOption *opt = config.option(key);
    if (opt == nullptr)
        return false;
    const int id = opt->getInt();
    if (id <= 0 || swapped(id, a, b) == id)
        return false;
    config.set(key, swapped(id, a, b));
    return true;
}

} // namespace

std::vector<size_t> swap_model_filaments(Model &model, int a, int b)
{
    std::vector<size_t> changed_objects;
    if (a <= 0 || b <= 0 || a == b)
        return changed_objects;

    EnforcerBlockerStateMap states;
    for (size_t s = 0; s < states.size(); ++s)
        states[s] = EnforcerBlockerType(s);
    if (size_t(a) < states.size() && size_t(b) < states.size())
        std::swap(states[size_t(a)], states[size_t(b)]);

    for (size_t i = 0; i < model.objects.size(); ++i) {
        ModelObject *object  = model.objects[i];
        bool         changed = false;

        // An object without its own entry prints with filament 1.
        const ConfigOption *own = object->config.option("extruder");
        const int           id  = own != nullptr && own->getInt() > 0 ? own->getInt() : 1;
        if (swapped(id, a, b) != id) {
            object->config.set("extruder", swapped(id, a, b));
            changed = true;
        }
        for (const std::string &key : filament_keys())
            changed |= swap_config(object->config, key, a, b);

        for (ModelVolume *volume : object->volumes) {
            changed |= swap_config(volume->config, "extruder", a, b); // without entry: as the object
            for (const std::string &key : filament_keys())
                changed |= swap_config(volume->config, key, a, b);
            if (!volume->mmu_segmentation_facets.empty()) {
                const uint64_t before = volume->mmu_segmentation_facets.timestamp();
                volume->mmu_segmentation_facets.remap_states(*volume, states);
                changed |= volume->mmu_segmentation_facets.timestamp() != before;
            }
        }

        for (auto &range : object->layer_config_ranges) {
            changed |= swap_config(range.second, "extruder", a, b);
            for (const std::string &key : filament_keys())
                changed |= swap_config(range.second, key, a, b);
        }
        if (changed)
            changed_objects.push_back(i);
    }

    for (auto &[plate, info] : model.plates_custom_gcodes)
        for (CustomGCode::Item &item : info.gcodes)
            if (item.extruder > 0)
                item.extruder = swapped(item.extruder, a, b);

    return changed_objects;
}

bool swap_entries(ConfigOption *option, size_t i, size_t j)
{
    auto *vector = dynamic_cast<ConfigOptionVectorBase *>(option);
    if (vector == nullptr || i >= vector->size() || j >= vector->size() || i == j)
        return false;
    const std::unique_ptr<ConfigOption> copy(option->clone());
    vector->set_at(copy.get(), i, j);
    vector->set_at(copy.get(), j, i);
    return true;
}

std::string swap_mixed_components(const std::string &components, int a, int b)
{
    std::vector<unsigned int> ids = parse_mixed_components(components);
    bool                      any = false;
    for (unsigned int &id : ids) {
        const unsigned int to = unsigned(swapped(int(id), a, b));
        any |= to != id;
        id = to;
    }
    return any ? format_mixed_components(ids) : components;
}

void swap_project_filaments(DynamicPrintConfig &project, size_t filament_count, int a, int b)
{
    if (a <= 0 || b <= 0 || a == b || size_t(a) > filament_count || size_t(b) > filament_count)
        return;
    const size_t i = size_t(a - 1), j = size_t(b - 1);
    for (const char *key : {"filament_colour", "filament_multi_colour", "filament_colour_type"})
        if (project.has(key))
            swap_entries(project.optptr(key), i, j);

    // One n x n matrix per nozzle.
    if (auto *matrix = project.option<ConfigOptionFloats>("flush_volumes_matrix")) {
        const size_t n = filament_count, block = n * n;
        if (block > 0 && !matrix->values.empty() && matrix->values.size() % block == 0) {
            auto &v = matrix->values;
            for (size_t base = 0; base < v.size(); base += block) {
                for (size_t c = 0; c < n; ++c)
                    std::swap(v[base + i * n + c], v[base + j * n + c]);
                for (size_t r = 0; r < n; ++r)
                    std::swap(v[base + r * n + i], v[base + r * n + j]);
            }
        }
    }
    if (auto *vec = project.option<ConfigOptionFloats>("flush_volumes_vector"); vec && vec->values.size() == 2 * filament_count)
        for (size_t k = 0; k < 2; ++k)
            std::swap(vec->values[2 * i + k], vec->values[2 * j + k]);

    if (auto *mixed = project.option<ConfigOptionStrings>("filament_mixed_components"))
        for (std::string &components : mixed->values)
            if (!components.empty())
                components = swap_mixed_components(components, a, b);
}

}}} // namespace Slic3r::D5X::Toolheads
