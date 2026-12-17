// Extra process settings that the user can keep visible in Simple mode.
#pragma once

#include <string>
#include <string_view>

#include "libslic3r/AppConfig.hpp"
#include "libslic3r/Preset.hpp"
#include "slic3r/GUI/GUI_App.hpp"

namespace Slic3r::D5X::Theme {

inline constexpr char favourite_settings_key[] = "d5x_simple_favourites";

struct FavouriteSetting {
    const char* key;
    const char* label;
};

inline constexpr FavouriteSetting favourite_settings[] = {
    {"seam_position", "Nahtposition"},
    {"wall_loops", "Wandlinien"},
    {"top_shell_layers", "Obere Schichten"},
    {"bottom_shell_layers", "Untere Schichten"},
    {"sparse_infill_pattern", "Füllmuster"},
    {"sparse_infill_density", "Fülldichte"},
    {"outer_wall_speed", "Geschwindigkeit Außenwand"},
    {"inner_wall_speed", "Geschwindigkeit Innenwand"},
    {"sparse_infill_speed", "Geschwindigkeit Füllung"},
    {"top_surface_speed", "Geschwindigkeit obere Oberfläche"},
    {"bridge_speed", "Geschwindigkeit Brücken"},
    {"support_speed", "Geschwindigkeit Stützen"}
};

inline bool has_favourite(const std::string& encoded, std::string_view key)
{
    return encoded.find('|' + std::string(key) + '|') != std::string::npos;
}

inline bool show_simple_favourite(ConfigOptionMode mode, int type, std::string_view key)
{
    return mode == comSimple && type == Preset::TYPE_PRINT && GUI::wxGetApp().app_config &&
           has_favourite(GUI::wxGetApp().app_config->get(favourite_settings_key), key);
}

} // namespace Slic3r::D5X::Theme
