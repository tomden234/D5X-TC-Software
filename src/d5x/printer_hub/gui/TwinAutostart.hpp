// D5XSlicer (D5X-TC) - starts the digital twin's phantom printer by itself.
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
#pragma once

namespace Slic3r {
namespace D5X {
namespace hub {
namespace gui {

// When the selected printer's print_host is 127.0.0.1:7125 and nothing listens there, runs
// <twin>\tools\twin_app.ps1 -NurDienst hidden and loads the device page again once the service
// answers. Call on the UI thread (at start-up and when the device tab opens); returns at once.
void ensure_twin_running();

} // namespace gui
} // namespace hub
} // namespace D5X
} // namespace Slic3r
