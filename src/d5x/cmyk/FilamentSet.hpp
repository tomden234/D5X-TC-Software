// D5XSlicer (D5X-TC) - AP12 CMYK-like colour printing with thin alternating layers.
// Filament set ("Filamentsatz"): the physical filaments on the tools T0..T7 together with the
// parameters of the layer mixing model. Stored per set as JSON (see CmykJson.hpp,
// resources/d5x/cmyk/filamentsatz.schema.json).
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
#pragma once

#include "ColorSpace.hpp"

#include <string>
#include <vector>

namespace Slic3r { namespace D5X { namespace Cmyk {

// Number of physical tools of the D5X-TC (T0..T7, ANTWORTEN D1-F4).
constexpr int MAX_TOOLS = 8;

struct Filament
{
    int         tool = -1;          // physical tool index 0..7 (T0..T7)
    std::string name;               // e.g. "Cyan"
    std::string material = "PLA";   // Orca filament_type; all components of one mix must match
    std::string color_hex;          // nominal colour (sRGB), e.g. from the spool label or Orca
    bool        has_measured = false;
    Rgb         measured_srgb;      // colour measured on the calibration print (sRGB, D65 white balanced)
    double      td_mm = 2.0;        // thickness that lets 10 % of the light through (top-surface model)
    bool        td_assumed = true;
    double      nozzle_diameter = 0.4;

    // Colour used by the mixing model, linear RGB: measured if calibrated, nominal otherwise.
    Rgb effective_linear() const;
};

// Model of the side-wall colour of a layer mix.
enum class WallModel
{
    YuleNielsen, // plain Yule-Nielsen average
    PrusaFdm     // Yule-Nielsen plus the corrections of prusa-fdm-mixer, fitted to measured prints
};

struct MixParameters
{
    WallModel wall_model = WallModel::PrusaFdm;
    // Yule-Nielsen exponent of the side-wall (stripe) model. 1 = purely additive (partitive) averaging
    // of the stripes, larger = light diffuses through neighbouring stripes, the result gets darker and
    // more "subtractive". 3 is the value Prusa ColorMix uses for Prusament PLA (R1 [Q54]); it is
    // replaced by the calibration print.
    double n = 3.0;
    bool   n_assumed = true;
    double layer_height_mm = 0.10;      // whole-layer alternation: one layer = one stripe
    double min_layer_height_mm = 0.08;  // AP1 profile, 0.4 mm nozzle
    int    top_layers = 5;              // top shell layers that form a visible top surface
};

struct CostParameters
{
    double tool_change_s = 14.0;        // INDX change incl. heating (DYNAMIK_v12, Bondtech [Q91])
    double prime_wipe_s = 3.0;          // prime pellet + silicone wiper at the prime station (assumed)
    double purge_mg_per_change = 13.0;  // prime pellet per change (Prusa INDX, R1 [Q93][Q94])
    double filament_eur_per_kg = 25.0;  // only for the waste cost (assumed)
};

struct CalibrationInfo
{
    std::string date;          // empty = never calibrated
    int         patches = 0;
    double      mean_de00 = -1.;
    double      max_de00 = -1.;
};

struct FilamentSet
{
    std::string           id;
    std::string           name;
    std::vector<Filament> filaments;   // at most one entry per tool
    MixParameters         params;
    CostParameters        costs;
    CalibrationInfo       calibration;

    const Filament *by_tool(int tool) const;
    Filament       *by_tool(int tool);
    std::vector<int> tools() const;    // sorted tool indices present in the set
};

// Built-in default: C, M, Y, K, W on T0..T4 (colours, TD and n are assumptions until calibrated).
FilamentSet default_cmykw_set();
// Default plus red, green, blue on T5..T7 (wider gamut; also assumptions).
FilamentSet default_cmykw_rgb_set();

}}} // namespace Slic3r::D5X::Cmyk
