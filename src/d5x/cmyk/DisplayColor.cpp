// D5XSlicer (D5X-TC) - AP12, see DisplayColor.hpp.
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
#include "DisplayColor.hpp"

#include "MixModel.hpp"

#include <utility>

namespace Slic3r { namespace D5X { namespace Cmyk {

std::string display_color(const std::vector<std::string> &hex_colors, const std::vector<int> &weights)
{
    if (hex_colors.size() != weights.size())
        return {};
    FilamentSet set;
    set.filaments.clear();
    std::vector<std::pair<int, double>> fractions;
    for (size_t i = 0; i < hex_colors.size(); ++i) {
        if (weights[i] <= 0)
            continue;
        Rgb rgb;
        if (!parse_hex(hex_colors[i], rgb))
            return {};
        const std::string hex = to_hex(rgb);
        int tool = -1;
        for (const Filament &f : set.filaments)
            if (f.color_hex == hex)
                tool = f.tool;
        if (tool < 0) {
            Filament f;
            f.tool      = int(set.filaments.size());
            f.color_hex = hex;
            tool        = f.tool;
            set.filaments.push_back(f);
        }
        fractions.emplace_back(tool, double(weights[i]));
    }
    if (set.filaments.empty())
        return {};
    if (set.filaments.size() == 1)
        return set.filaments.front().color_hex;
    return to_hex(linear_to_srgb(mix_wall_linear(set, fractions)));
}

}}} // namespace Slic3r::D5X::Cmyk
