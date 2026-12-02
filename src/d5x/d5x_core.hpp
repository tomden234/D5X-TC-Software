// D5XSlicer (D5X-TC) - core library of the fork's own C++ modules.
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
#pragma once

namespace Slic3r {
namespace D5X {

// Placeholder from AP0 so that the d5x_core library has a translation unit.
// Real modules (printer profile helpers, printer connection, colour tools, ...) follow in AP1 and later.
// Returns the version of the D5X module set, not the OrcaSlicer version.
const char *module_version();

} // namespace D5X
} // namespace Slic3r
