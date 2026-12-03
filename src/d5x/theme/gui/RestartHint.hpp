// D5XSlicer (D5X-TC) - AP3: hint in the tabs with native Windows controls after a theme change.
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
#pragma once

class wxWindow;

namespace Slic3r { namespace D5X { namespace Theme {

// Windows draws native controls in the theme they were created with, so after switching between light and
// dark they are hard to read until the next start. Adds a line on top of the window's sizer that says so and
// is only visible while the theme differs from the one at creation.
void add_restart_hint(wxWindow *window);

}}} // namespace Slic3r::D5X::Theme
