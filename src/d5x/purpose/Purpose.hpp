// D5XSlicer (DTC) - 1.3/1.4: nozzle and colour per purpose (A1-A6), support interface with another material (B1-B4).
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
//
// Pure C++17, no libslic3r or wx types: the Toolheads tab and the hooks in Print.cpp use it through the
// Orca option keys named in option_key(). Decisions of Tom (Übergabe JETZT, 2026-12-09):
//   A1 the slicer proposes, Tom confirms or changes it with a click   A2 the six purposes below
//   A3 default heads 1 x 1.0 / 6 x 0.5 / 1 x 0.25 (profile only)        A4 change inside a layer only for time or when forced
//   A5 proposal from 80 % certainty, unsure areas stay neutral          A6 nozzle not fitted: warning + nearest fitting nozzle
//   B1 interface head freely chosen, default PETG                       B2 warning for bad material pairs
//   B3 support and interface bundled per layer                          B4 soluble (PVA/BVOH) later
#pragma once

#include <optional>
#include <string>
#include <vector>

namespace Slic3r { namespace D5X { namespace Purpose {

enum class Kind { OuterWall = 0, InnerWall, Infill, SmallDetail, Support, SupportInterface, Count };

const char *kind_name(Kind k);      // stable code, e.g. "outer_wall"
const char *kind_label_de(Kind k);  // "Außenwand", ...
// Orca option that selects the filament (1-based) for this purpose; SmallDetail has none (it is a part/modifier tool).
const char *option_key(Kind k);

struct Head
{
    int         tool     = 0;     // 0-based T number
    double      nozzle   = 0.5;   // mm
    std::string material = "PLA"; // filament type
    std::string colour   = "#FFFFFF";
    bool        fitted   = true;  // a nozzle is fitted and the head is in its dock
};

// A3: 1 x 1.0 (T0, infill), 6 x 0.5 (T1..T6), 1 x 0.25 (T7, details). Brass nozzles (AP1-F4). Profile default only.
std::vector<Head> default_heads();
// 10 docks (JETZT2 assumption 2026-12-10): T0 pen (not fitted for filament), T1 1.0, T2..T7 0.5, T8 0.25, T9 0.5 reserve.
std::vector<Head> default_heads_10();

// What a purpose would like to print with. material/colour empty = any.
struct Need
{
    Kind        kind       = Kind::OuterWall;
    double      nozzle     = 0.5;
    std::string material;
    std::string colour;
    double      confidence = 1.0;  // 0..1, from the detail detection (rule based purposes: 1)
};

// A6: nearest fitted head for a wanted nozzle; same material/colour when given (colour compared case-insensitively).
// Tie on the nozzle: the larger nozzle wins for walls/infill (faster), the smaller one for details.
std::optional<int> nearest_head(const std::vector<Head> &heads, double nozzle, const std::string &material = {},
                                const std::string &colour = {}, bool prefer_small = false);

enum class State { Proposed, Neutral, Confirmed, Changed };

struct Assignment
{
    Kind        kind       = Kind::OuterWall;
    int         tool       = -1;   // proposed or chosen head, -1 = none (neutral, Orca keeps its default)
    double      confidence = 0.0;
    State       state      = State::Neutral;
    bool        exact      = true; // the wanted nozzle is fitted
    double      wanted_nozzle = 0.0;
    std::string warning;           // A6 / B2 text (German), empty = none
};

constexpr double kShowFrom = 0.80; // A5

// A1/A5/A6: one assignment per need. Below kShowFrom the assignment is Neutral (no proposal, grey in the GUI).
std::vector<Assignment> propose(const std::vector<Head> &heads, const std::vector<Need> &needs, double show_from = kShowFrom);

// A1: Tom's click. tool < 0 confirms the proposal, otherwise it changes it. Returns false for an unknown head.
bool apply_click(std::vector<Assignment> &list, Kind kind, const std::vector<Head> &heads, int tool = -1);

// The Orca options to write, 1-based filament ids ("outer_wall_filament_id" = "3" for T2). Neutral ones are left out.
std::vector<std::pair<std::string, std::string>> to_options(const std::vector<Assignment> &list);

// A4: is a tool change inside a layer worth it? forced = colour or material demands it (always yes).
constexpr double kChangeSeconds = 13.0; // INDX change incl. wipe, measured on the twin (~12-14 s)
bool change_in_layer(double seconds_saved, bool forced, double change_s = kChangeSeconds);

// ---------------------------------------------------------------- 1.4 support interface
std::string default_interface_material(const std::string &model_material); // B1: PETG (PLA for a PETG part)

enum class Pair { Good, Warn, Bad, Unknown };
struct PairRule
{
    Pair        verdict = Pair::Unknown;
    std::string reason; // German, shown in the warning
};
// B2: interface material on support/model material. Small table, see Purpose.cpp.
PairRule pair_rule(const std::string &model_material, const std::string &interface_material);

// B3: order of the tools inside one layer so that support + interface stay together and the layer starts with the
// tool already on the head. tools = tools the layer needs (any order), interface/support = their tools (-1 = none).
std::vector<int> layer_order(const std::vector<int> &tools, int on_head, int support_tool, int interface_tool);
int changes_in(const std::vector<std::vector<int>> &layers, int on_head);

}}} // namespace Slic3r::D5X::Purpose
