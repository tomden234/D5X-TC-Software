// D5XSlicer (D5X-TC) - light or dark, see ColorMode.hpp.
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
#include "ColorMode.hpp"

#include "libslic3r/AppConfig.hpp"
#include "slic3r/GUI/Event.hpp"
#include "slic3r/GUI/GLCanvas3D.hpp"
#include "slic3r/GUI/GUI_App.hpp"
#include "slic3r/GUI/I18N.hpp"
#include "slic3r/GUI/Plater.hpp"

#include <wx/dialog.h>
#include <wx/menu.h>
#include <wx/settings.h>
#include <wx/timer.h>
#include <wx/toplevel.h>
#ifdef _WIN32
#include <wx/msw/registry.h>
#endif

#include <string>

namespace Slic3r { namespace D5X { namespace Theme {

namespace {

constexpr const char *CHOICE_KEY = "d5x_color_mode";
constexpr const char *ORCA_KEY   = "dark_color_mode";

const char *name_of(ColorChoice choice)
{
    return choice == ColorChoice::Light ? "light" : choice == ColorChoice::Dark ? "dark" : "system";
}

// The app theme of Windows. wxSystemSettings::GetAppearance() is not used there: it reports what the
// program itself asked for.
bool system_is_dark()
{
#ifdef _WIN32
    wxRegKey key(wxRegKey::HKCU, "Software\\Microsoft\\Windows\\CurrentVersion\\Themes\\Personalize");
    long     light = 1;
    if (key.Exists() && key.HasValue("AppsUseLightTheme"))
        key.QueryValue("AppsUseLightTheme", &light);
    return light == 0;
#else
    return wxSystemSettings::GetAppearance().IsDark();
#endif
}

bool wanted_dark(ColorChoice choice) { return choice == ColorChoice::System ? system_is_dark() : choice == ColorChoice::Dark; }

bool dark_in_effect(const AppConfig &config) { return config.get(ORCA_KEY) == "1"; }

// The same steps as Orca's check box in the preferences.
void switch_colors(bool dark)
{
    GUI::GUI_App &app = GUI::wxGetApp();
    app.app_config->set(ORCA_KEY, std::string(dark ? "1" : "0"));
    app.app_config->save();
    app.init_label_colours();
    app.Update_dark_mode_flag();
#ifdef _MSW_DARK_MODE
    app.force_colors_update();
    app.update_ui_from_settings();
#endif
    if (app.plater())
        wxPostEvent(app.plater(), GUI::SimpleEvent(GUI::EVT_GLCANVAS_COLOR_MODE_CHANGED));
}

bool modal_dialog_open()
{
    for (wxWindow *window : wxTopLevelWindows)
        if (auto *dialog = dynamic_cast<wxDialog *>(window))
            if (dialog->IsModal())
                return true;
    return false;
}

} // namespace

ColorChoice color_choice(const AppConfig &config)
{
    const std::string value = config.get(CHOICE_KEY);
    if (value == "light")
        return ColorChoice::Light;
    if (value == "dark")
        return ColorChoice::Dark;
    if (value.empty() && dark_in_effect(config))
        return ColorChoice::Dark;
    return ColorChoice::System;
}

void apply_color_mode_at_start(AppConfig &config)
{
    const ColorChoice choice = color_choice(config);
    config.set(CHOICE_KEY, std::string(name_of(choice)));
    config.set(ORCA_KEY, std::string(wanted_dark(choice) ? "1" : "0"));
}

void set_color_choice(ColorChoice choice)
{
    AppConfig &config = *GUI::wxGetApp().app_config;
    config.set(CHOICE_KEY, std::string(name_of(choice)));
    const bool dark = wanted_dark(choice);
    if (dark != dark_in_effect(config))
        switch_colors(dark);
    else
        config.save();
}

void popup_color_menu(wxWindow *anchor)
{
    wxMenu            menu;
    const ColorChoice current = color_choice(*GUI::wxGetApp().app_config);
    auto add = [&menu, current](ColorChoice choice, const wxString &label) {
        const int id = wxWindow::NewControlId();
        menu.AppendRadioItem(id, label)->Check(choice == current);
        menu.Bind(wxEVT_MENU, [choice](wxCommandEvent &) {
            // after the menu has closed
            GUI::wxGetApp().CallAfter([choice] { set_color_choice(choice); });
        }, id);
    };
    add(ColorChoice::System, _L("Like Windows"));
    add(ColorChoice::Light, _L("Always light"));
    add(ColorChoice::Dark, _L("Always dark"));
    anchor->PopupMenu(&menu);
}

void watch_system_color_mode(wxWindow *frame)
{
    // reading one registry value every two seconds is cheap and does not depend on which window
    // receives the system's change message
    auto *timer = new wxTimer(frame, wxWindow::NewControlId());
    frame->Bind(wxEVT_TIMER, [](wxTimerEvent &) {
        const AppConfig &config = *GUI::wxGetApp().app_config;
        if (color_choice(config) != ColorChoice::System || modal_dialog_open())
            return;
        const bool dark = system_is_dark();
        if (dark != dark_in_effect(config))
            switch_colors(dark);
    }, timer->GetId());
    frame->Bind(wxEVT_DESTROY, [frame, timer, stopped = false](wxWindowDestroyEvent &e) mutable {
        e.Skip();
        if (e.GetEventObject() == frame && !stopped) {
            stopped = true;
            timer->Stop();
            delete timer;
        }
    });
    timer->Start(2000);
}

}}} // namespace Slic3r::D5X::Theme
