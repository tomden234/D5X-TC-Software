// D5XSlicer (D5X-TC) - light or dark: "like Windows" (default), always light, always dark.
// The user's choice is stored in "d5x_color_mode". Orca's "dark_color_mode" ("1" / "0") stays the
// mode in effect, because many places of Orca's code read it directly.
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
#pragma once

class wxWindow;

namespace Slic3r {
class AppConfig;

namespace D5X { namespace Theme {

enum class ColorChoice { System = 0, Light = 1, Dark = 2 };

// Without a stored choice: "dark" for a configuration that had Orca's dark mode switched on, else "system".
ColorChoice color_choice(const AppConfig &config);

// Writes Orca's "dark_color_mode" from the choice. Called at program start, before the first colour is used.
void apply_color_mode_at_start(AppConfig &config);

// Stores the choice and changes the colours of the running program.
void set_color_choice(ColorChoice choice);

// Menu with the three choices below the mouse pointer.
void popup_color_menu(wxWindow *anchor);

// While the choice is "system": follows a change of the Windows app theme while the program runs.
void watch_system_color_mode(wxWindow *frame);

}} // namespace D5X::Theme
} // namespace Slic3r
