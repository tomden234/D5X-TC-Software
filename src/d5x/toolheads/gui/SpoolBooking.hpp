// D5XSlicer (D5X-TC) - the spool weights of the running program and the automatic booking when a plate
// is sent to the printer. UI thread only, except the returned send callback.
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
#pragma once

#include "d5x/toolheads/SpoolStore.hpp"

#include <functional>
#include <map>
#include <set>
#include <string>

namespace Slic3r { namespace D5X { namespace Toolheads {

// The one store of the program, read from d5x_toolheads.json on first use. The tab and the booking
// on send share it.
SpoolStore &shared_spools();
bool        save_shared_spools(); // false: could not be written

// Slice results already taken off the spools (see booking_signature).
std::set<std::string> &booked_plates();
std::string            booking_signature(int plate_idx, const std::map<int, double> &grams);
// Filament use of a sliced plate in grams, per filament index. Empty when not sliced.
std::map<int, double> plate_grams(int plate_idx);
std::string           booking_label(int plate_idx, bool sent);

// To be called when a print job for `plate_idx` is built: remembers what the plate needs now and
// returns what has to run once the upload has succeeded (from any thread). Empty when there is
// nothing to book (other printer, plate without slice result).
std::function<void()> booking_for_send(int plate_idx);

}}} // namespace Slic3r::D5X::Toolheads
