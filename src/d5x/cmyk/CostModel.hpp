// D5XSlicer (D5X-TC) - AP12 CMYK-like colour printing with thin alternating layers.
// Time and waste of tool changes. On the D5X-TC every change docks the tool, picks the next one,
// heats it (~14 s, DYNAMIK_v12 / Bondtech), and primes a pellet (~13 mg, Prusa INDX) at the fixed
// prime station with the silicone wiper (no prime tower, ANTWORTEN R1-F3).
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
#pragma once

#include "FilamentSet.hpp"

namespace Slic3r { namespace D5X { namespace Cmyk {

struct CostEstimate
{
    int    changes = 0;
    double change_time_s = 0.;   // changes * tool_change_s
    double prime_time_s = 0.;    // changes * prime_wipe_s (assumed value)
    double total_time_s = 0.;
    double waste_g = 0.;         // prime pellets
    double waste_eur = 0.;
};

CostEstimate estimate_cost(int tool_changes, const CostParameters &p);

// Rough rule of thumb for planning: changes for an object of the given height when every layer has
// `changes_per_layer` changes on average.
CostEstimate estimate_cost_for_height(double height_mm, double layer_height_mm, double changes_per_layer,
                                      const CostParameters &p);

}}} // namespace Slic3r::D5X::Cmyk
