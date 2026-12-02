// D5XSlicer (D5X-TC) - core library of the fork's own C++ modules.
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
#include "d5x_core.hpp"

namespace Slic3r {
namespace D5X {

const char *module_version()
{
    // Bumped by the work packages that add real modules.
    return "0.0.0-ap0";
}

} // namespace D5X
} // namespace Slic3r
