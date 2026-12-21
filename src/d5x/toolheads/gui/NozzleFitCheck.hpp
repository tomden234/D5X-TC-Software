// D5XSlicer (DTC) - question before slicing when the layer height does not fit the nozzle of an object.
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
#pragma once

#include <string>
#include <vector>

namespace Slic3r {
class AppConfig;
namespace GUI { class Plater; }
namespace D5X { namespace Toolheads {

// Process stored for a nozzle size ("d5x_process_nozzle_<mm>" in the application settings), else the default.
std::string process_for_nozzle(const AppConfig &config, double diameter);

// Nozzle sizes of the selected printer, each once, ascending. Empty unless the printer is a DTC (5X).
std::vector<double> nozzle_sizes_of_printer();

// Names of the processes the selected printer can use (for the choice in the preferences).
std::vector<std::string> processes_of_printer();

// The same, but only the processes whose layer height the heads with this nozzle size can print (layer_fits).
// Falls back to all of them when none fits, so the choice is never empty.
std::vector<std::string> processes_for_nozzle_size(double diameter);

// Called before a plate (plate_idx >= 0) or all plates (-1) are sliced. Returns false when slicing is not to
// start. Asks with two buttons when an object is printed with a nozzle that cannot print the layer height of
// the process; nothing is changed without that answer. Printers other than the DTC (5X): always true.
bool confirm_nozzle_fit(GUI::Plater *plater, int plate_idx);

// The process follows the nozzle (Tom 2026-12-20: a click on the 1.0 mm head left the 0.5 mm process, and the
// 1.0 mm nozzle printed 0.25 mm layers). Called after a head card was clicked (chosen_slot: its filament
// slot, 0-based) or after objects got another filament (chosen_slot < 0).
//  - Every object of the current plate prints with one nozzle size, or the plate is empty and a head was
//    clicked: the process stored for that size is selected, once per change of the size, so a process the
//    user picks afterwards stays.
//  - Objects with different nozzle sizes on the plate, unsaved changes in the process, or a click on a head
//    no object prints with: nothing is changed.
// Each of these cases shows a notification that says what was done or why nothing was done.
void follow_nozzle(GUI::Plater *plater, int chosen_slot = -1);

// For the head cards (Tom 2026-12-20, "Schichthoehe steht auf der Karte"): per filament slot of the DTC (5X)
//   stored: layer height of the process stored for the nozzle size of the slot (0 = unknown),
//   now:    layer height of the selected process if an object of the current plate prints with the slot, else 0.
struct SlotLayer
{
    double stored = 0.;
    double now    = 0.;
};
std::vector<SlotLayer> slot_layers(GUI::Plater *plater);

// True when confirm_nozzle_fit() would ask for this plate (-1: any plate). Asks nothing and changes nothing.
// "Slice plate" stays usable with it: the misfit also fails the validation, which greys the button out.
bool has_nozzle_misfit(GUI::Plater *plater, int plate_idx);

}}} // namespace Slic3r::D5X::Toolheads
