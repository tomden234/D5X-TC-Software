// D5X: OrcaSlicer painting <-> D5X colour library (AP4). License: AGPL-3.0.
#include "PaintingBridge.hpp"

#include "libslic3r/Config.hpp"
#include "libslic3r/FilamentMixer.hpp"
#include "libslic3r/Model.hpp"
#include "libslic3r/PrintConfig.hpp"
#include "libslic3r/TriangleSelector.hpp"

#include <algorithm>
#include <cmath>
#include <map>
#include <memory>
#include <set>

namespace Slic3r { namespace D5X { namespace Color {

namespace {

constexpr int kMaxState = int(EnforcerBlockerType::ExtruderMax);

int state_to_label(EnforcerBlockerType st, int base) { return st == EnforcerBlockerType::NONE ? base : int(st); }

} // namespace

PaintedScene extract_painting(const std::vector<const ModelObject *> &objects)
{
    PaintedScene scene;
    std::set<int> bases;
    for (size_t oi = 0; oi < objects.size(); ++oi) {
        const ModelObject *obj = objects[oi];
        if (!obj || obj->instances.empty()) continue;
        const Transform3d inst = obj->instances.front()->get_transformation().get_matrix();
        for (size_t vi = 0; vi < obj->volumes.size(); ++vi) {
            const ModelVolume *vol = obj->volumes[vi];
            if (!vol->is_model_part()) continue;
            const int base = vol->extruder_id() > 0 ? vol->extruder_id() : 1;
            bases.insert(base);
            const Transform3d trafo = inst * vol->get_matrix();

            TriangleSelector sel(vol->mesh());
            const auto &data = vol->mmu_segmentation_facets.get_data();
            if (!data.bitstream.empty()) sel.deserialize(data, false);

            std::vector<EnforcerBlockerType> states;
            states.push_back(EnforcerBlockerType::NONE);
            for (int s = 1; s <= kMaxState; ++s)
                if (sel.has_facets(EnforcerBlockerType(s))) states.push_back(EnforcerBlockerType(s));

            // All calls share the vertex array of the whole mesh; copy it once.
            const int vbase = int(scene.mesh.vertices.size());
            bool vertices_copied = false;
            std::vector<stl_vertex> local;
            for (EnforcerBlockerType st : states) {
                std::vector<int> src;
                const indexed_triangle_set its = sel.get_facets_strict(st, &src);
                // Documented to be the same array for every state; should a later call ever return more
                // vertices (same prefix), the extra ones are appended.
                const size_t have = vertices_copied ? local.size() : 0;
                for (size_t k = have; k < its.vertices.size(); ++k) {
                    const Vec3d w = trafo * its.vertices[k].cast<double>();
                    scene.mesh.vertices.push_back({ float(w.x()), float(w.y()), float(w.z()) });
                    local.push_back(its.vertices[k]);
                }
                vertices_copied = true;
                for (size_t t = 0; t < its.indices.size(); ++t) {
                    const auto &f = its.indices[t];
                    scene.mesh.faces.push_back({ vbase + f[0], vbase + f[1], vbase + f[2] });
                    scene.mesh.labels.push_back(state_to_label(st, base));
                    FaceOrigin o;
                    o.object = int(oi);
                    o.volume = int(vi);
                    o.source = t < src.size() ? src[t] : -1;
                    const Vec3f c = (local[size_t(f[0])] + local[size_t(f[1])] + local[size_t(f[2])]) / 3.f;
                    o.local_centroid = { c.x(), c.y(), c.z() };
                    scene.origin.push_back(o);
                }
            }
        }
    }
    scene.base_labels.assign(bases.begin(), bases.end());
    return scene;
}

int apply_filament_map(const std::vector<ModelObject *> &objects, const std::vector<int> &map)
{
    auto mapped = [&](int id) { return (id > 0 && size_t(id) < map.size() && map[size_t(id)] > 0) ? map[size_t(id)] : id; };
    int changed = 0;
    for (ModelObject *obj : objects) {
        if (!obj) continue;
        // Object filament (inherited by volumes without their own).
        if (const ConfigOption *opt = obj->config.option("extruder"); opt && opt->getInt() > 0) {
            const int to = mapped(opt->getInt());
            if (to != opt->getInt()) obj->config.set("extruder", to);
        }
        for (ModelVolume *vol : obj->volumes) {
            if (!vol->is_model_part()) continue;
            bool vol_changed = false;
            if (const ConfigOption *opt = vol->config.option("extruder"); opt && opt->getInt() > 0) {
                const int to = mapped(opt->getInt());
                if (to != opt->getInt()) { vol->config.set("extruder", to); vol_changed = true; }
            }
            const auto &data = vol->mmu_segmentation_facets.get_data();
            if (!data.bitstream.empty()) {
                EnforcerBlockerStateMap sm;
                for (size_t s = 0; s < sm.size(); ++s) sm[s] = EnforcerBlockerType(s);
                bool any = false;
                for (int s = 1; s <= kMaxState; ++s) {
                    const int to = mapped(s);
                    if (to != s && to >= 1 && to <= kMaxState) { sm[size_t(s)] = EnforcerBlockerType(to); any = true; }
                }
                if (any) {
                    TriangleSelector sel(vol->mesh());
                    sel.deserialize(data, false);
                    sel.remap_triangle_state(sm);
                    vol->mmu_segmentation_facets.set(sel);
                    vol_changed = true;
                }
            }
            if (vol_changed) ++changed;
        }
    }
    return changed;
}

int apply_merge_steps(const std::vector<ModelObject *> &objects, const PaintedScene &scene, const std::vector<MergeStep> &steps)
{
    // One selector per touched volume, kept across the steps (order matters: later steps see earlier ones).
    std::map<std::pair<int, int>, std::unique_ptr<TriangleSelector>> selectors;
    int applied = 0;
    for (const MergeStep &st : steps) {
        if (st.seed_face < 0 || size_t(st.seed_face) >= scene.origin.size()) continue;
        const FaceOrigin &o = scene.origin[size_t(st.seed_face)];
        if (o.object < 0 || size_t(o.object) >= objects.size() || !objects[size_t(o.object)] || o.source < 0) continue;
        ModelObject *obj = objects[size_t(o.object)];
        if (o.volume < 0 || size_t(o.volume) >= obj->volumes.size()) continue;
        ModelVolume *vol = obj->volumes[size_t(o.volume)];
        auto key = std::make_pair(o.object, o.volume);
        auto it = selectors.find(key);
        if (it == selectors.end()) {
            auto sel = std::make_unique<TriangleSelector>(vol->mesh());
            const auto &data = vol->mmu_segmentation_facets.get_data();
            if (!data.bitstream.empty()) sel->deserialize(data, false);
            it = selectors.emplace(key, std::move(sel)).first;
        }
        TriangleSelector &sel = *it->second;
        const int base = vol->extruder_id() > 0 ? vol->extruder_id() : 1;
        const int to   = st.to_label;
        if (to < 1 || to > kMaxState) continue;
        const Vec3f hit(o.local_centroid[0], o.local_centroid[1], o.local_centroid[2]);
        sel.bucket_fill_select_triangles(hit, o.source, TriangleSelector::ClippingPlane(), -1.f, true, true);
        sel.seed_fill_apply_on_triangles(to == base ? EnforcerBlockerType::NONE : EnforcerBlockerType(to));
        ++applied;
    }
    for (auto &[key, sel] : selectors) {
        sel->seed_fill_unselect_all_triangles();
        objects[size_t(key.first)]->volumes[size_t(key.second)]->mmu_segmentation_facets.set(*sel);
    }
    return applied;
}

std::vector<int> used_filaments(const std::vector<const ModelObject *> &objects)
{
    std::set<int> used;
    for (const ModelObject *obj : objects) {
        if (!obj) continue;
        for (const ModelVolume *vol : obj->volumes) {
            if (!vol->is_model_part()) continue;
            const int base = vol->extruder_id() > 0 ? vol->extruder_id() : 1;
            const auto &data = vol->mmu_segmentation_facets.get_data();
            // Only painted or split triangles are serialized; a triangle that is missing has the base filament.
            bool has_none = data.bitstream.empty() || data.triangles_to_split.size() < vol->mesh().facets_count();
            if (!data.bitstream.empty())
                for (EnforcerBlockerType st : TriangleSelector::extract_used_facet_states(data)) {
                    if (st == EnforcerBlockerType::NONE) has_none = true;
                    else used.insert(int(st));
                }
            if (has_none) used.insert(base);
        }
    }
    return std::vector<int>(used.begin(), used.end());
}

bool load_mix_recipes(const Model &model, MixRecipeDocument &doc, std::string &error)
{
    error.clear();
    if (!model.model_info) return false;
    auto it = model.model_info->metadata_items.find(kMixRecipesMetadataKey);
    if (it == model.model_info->metadata_items.end() || it->second.empty()) return false;
    return mix_recipes_from_json(it->second, doc, error);
}

void store_mix_recipes(Model &model, const MixRecipeDocument &doc)
{
    if (doc.recipes.empty()) {
        if (model.model_info) model.model_info->metadata_items.erase(kMixRecipesMetadataKey);
        return;
    }
    if (!model.model_info) model.model_info = std::make_shared<ModelInfo>();
    // Compact JSON: the value is XML-escaped into one <metadata> element by bbs_3mf.cpp.
    model.model_info->metadata_items[kMixRecipesMetadataKey] = mix_recipes_to_json(doc, -1);
}

std::vector<int> ratios_to_weights(const std::vector<double> &ratios, int max_total)
{
    double sum = 0.;
    for (double r : ratios) sum += std::max(0., r);
    if (ratios.empty() || sum <= 0.) return std::vector<int>(ratios.size(), 1);
    const int n = int(ratios.size());
    for (int total = n; total <= max_total; ++total) {
        std::vector<int> w;
        bool ok = true;
        int s = 0;
        for (double r : ratios) {
            const int wi = std::max(1, int(std::lround(r / sum * total)));
            w.push_back(wi);
            s += wi;
        }
        if (s != total) continue;
        for (size_t i = 0; i < w.size(); ++i)
            if (std::abs(double(w[i]) / total - ratios[i] / sum) > 0.01) ok = false;
        if (ok) return w;
    }
    std::vector<int> w;
    for (double r : ratios) w.push_back(std::max(1, int(std::lround(r / sum * 100.))));
    return w;
}

std::vector<MixRecipe> recipes_from_config(const DynamicPrintConfig &cfg, const std::vector<Rgb8> &filament_colors)
{
    std::vector<MixRecipe> out;
    const auto *is_mixed = cfg.option<ConfigOptionBools>("filament_is_mixed");
    const auto *comps    = cfg.option<ConfigOptionStrings>("filament_mixed_components");
    const auto *ratios   = cfg.option<ConfigOptionStrings>("filament_mixed_sublayer_ratios");
    if (!is_mixed || !comps) return out;
    int n = 0;
    for (size_t i = 0; i < is_mixed->values.size(); ++i) {
        if (!is_mixed->values[i] || i >= comps->values.size()) continue;
        ++n;
        MixRecipe r;
        r.id = "M" + std::to_string(n);
        r.orca_filament_id = int(i) + 1;
        const std::vector<unsigned int> c = parse_mixed_components(comps->values[i]);
        const std::vector<double> rr = parse_mixed_ratios(ratios && i < ratios->values.size() ? ratios->values[i] : std::string(), c.size());
        const std::vector<int> w = ratios_to_weights(rr);
        for (size_t k = 0; k < c.size(); ++k) r.components.push_back({ int(c[k]) - 1, k < w.size() ? w[k] : 1 });
        if (i < filament_colors.size()) r.predicted = filament_colors[i];
        out.push_back(r);
    }
    return out;
}

MixedMap mixed_map_from_recipes(const std::vector<MixRecipe> &recipes, bool sublayers)
{
    MixedMap mm;
    for (const MixRecipe &r : recipes) {
        if (r.orca_filament_id <= 0) continue;
        MixedLabel ml;
        for (const MixComponent &c : r.components) ml.components.push_back(c.tool + 1);
        for (int t : layer_period(r.components)) ml.pattern.push_back(t + 1);
        ml.sublayers = sublayers;
        mm[r.orca_filament_id] = ml;
    }
    return mm;
}

}}} // namespace Slic3r::D5X::Color
