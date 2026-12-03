// D5XSlicer (D5X-TC) - AP12 recipes -> OrcaSlicer mixed filament slots (see OrcaMixedSlots.hpp).
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
#include "OrcaMixedSlots.hpp"

#include <cstdio>
#include <sstream>

namespace Slic3r { namespace D5X { namespace Cmyk {

std::string OrcaMixedConfig::get(const std::string &key) const
{
    for (const auto &[k, v] : options)
        if (k == key)
            return v;
    return {};
}

std::string orca_ratio_text(const Recipe &recipe)
{
    std::ostringstream ss;
    const int n = recipe.cycle();
    for (size_t i = 0; i < recipe.components.size(); ++i) {
        char buf[32];
        std::snprintf(buf, sizeof(buf), "%.4f", n > 0 ? double(recipe.components[i].weight) / double(n) : 0.);
        if (i)
            ss << ',';
        ss << buf;
    }
    return ss.str();
}

std::string orca_component_text(const Recipe &recipe)
{
    std::ostringstream ss;
    for (size_t i = 0; i < recipe.components.size(); ++i) {
        if (i)
            ss << ',';
        ss << recipe.components[i].tool + 1;
    }
    return ss.str();
}

OrcaMixedConfig to_orca_mixed_config(const std::vector<Recipe> &slots, const std::vector<std::string> &physical_colours,
                                     const std::vector<std::string> &slot_colours, bool sublayers)
{
    OrcaMixedConfig cfg;
    cfg.physical_count = int(physical_colours.size());
    cfg.slot_count = int(slots.size());
    const size_t total = physical_colours.size() + slots.size();

    std::ostringstream is_mixed, comps, ratios, grad, grad_range, grad_curve, per_part, colours;
    for (size_t i = 0; i < total; ++i) {
        const bool mixed = i >= physical_colours.size();
        const char *sep_b = i ? "," : "";
        const char *sep_s = i ? ";" : "";
        is_mixed << sep_b << (mixed ? 1 : 0);
        grad << sep_b << 0;
        per_part << sep_b << 0;
        comps << sep_s;
        ratios << sep_s;
        grad_range << sep_s;
        grad_curve << sep_s;
        colours << sep_s;
        if (mixed) {
            const Recipe &r = slots[i - physical_colours.size()];
            comps << orca_component_text(r);
            ratios << orca_ratio_text(r);
            const size_t si = i - physical_colours.size();
            colours << (si < slot_colours.size() ? slot_colours[si] : std::string("#808080"));
        } else {
            colours << physical_colours[i];
        }
    }
    cfg.options = {
        {"filament_colour", colours.str()},
        {"filament_is_mixed", is_mixed.str()},
        {"filament_mixed_components", comps.str()},
        {"filament_mixed_sublayer_ratios", ratios.str()},
        {"filament_mixed_gradient", grad.str()},
        {"filament_mixed_gradient_range", grad_range.str()},
        {"filament_mixed_gradient_curve", grad_curve.str()},
        {"filament_mixed_gradient_per_part", per_part.str()},
        {"enable_mixed_color_sublayer", sublayers ? "1" : "0"},
    };
    return cfg;
}

}}} // namespace Slic3r::D5X::Cmyk
