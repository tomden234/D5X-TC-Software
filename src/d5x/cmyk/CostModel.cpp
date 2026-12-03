// D5XSlicer (D5X-TC) - AP12 time and waste of tool changes (see CostModel.hpp).
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
#include "CostModel.hpp"

#include <algorithm>
#include <cmath>

namespace Slic3r { namespace D5X { namespace Cmyk {

CostEstimate estimate_cost(int tool_changes, const CostParameters &p)
{
    CostEstimate e;
    e.changes = std::max(tool_changes, 0);
    e.change_time_s = e.changes * p.tool_change_s;
    e.prime_time_s = e.changes * p.prime_wipe_s;
    e.total_time_s = e.change_time_s + e.prime_time_s;
    e.waste_g = e.changes * p.purge_mg_per_change / 1000.;
    e.waste_eur = e.waste_g / 1000. * p.filament_eur_per_kg;
    return e;
}

CostEstimate estimate_cost_for_height(double height_mm, double layer_height_mm, double changes_per_layer,
                                      const CostParameters &p)
{
    if (layer_height_mm <= 0.)
        return estimate_cost(0, p);
    const double layers = std::ceil(height_mm / layer_height_mm - 1e-9);
    return estimate_cost(int(std::lround(layers * changes_per_layer)), p);
}

}}} // namespace Slic3r::D5X::Cmyk
