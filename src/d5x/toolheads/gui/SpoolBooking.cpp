// D5XSlicer (DTC) - spool weights and booking on send, see SpoolBooking.hpp.
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
#include "SpoolBooking.hpp"
#include "d5x/ToolDockIds.hpp"

#include "libslic3r/GCode/GCodeProcessor.hpp"
#include "libslic3r/PresetBundle.hpp"
#include "libslic3r/PrintConfig.hpp"
#include "libslic3r/Utils.hpp"
#include "slic3r/GUI/GUI_App.hpp"
#include "slic3r/GUI/I18N.hpp"
#include "slic3r/GUI/NotificationManager.hpp"
#include "slic3r/GUI/PartPlate.hpp"
#include "slic3r/GUI/Plater.hpp"

#include <boost/log/trivial.hpp>
#include <boost/nowide/cstdio.hpp>
#include <boost/nowide/fstream.hpp>

#include <wx/datetime.h>

#include <cmath>
#include <iterator>
#include <memory>
#include <sstream>

namespace Slic3r { namespace D5X { namespace Toolheads {

using Slic3r::GUI::wxGetApp;

namespace {

std::string spool_file() { return data_dir() + "/d5x_toolheads.json"; }

void load(SpoolStore &store)
{
    boost::nowide::ifstream f(spool_file(), std::ios::binary);
    if (!f)
        return;
    const std::string text{std::istreambuf_iterator<char>(f), std::istreambuf_iterator<char>()};
    if (!store.from_json(text)) {
        BOOST_LOG_TRIVIAL(warning) << "D5X: spool data not readable, kept as d5x_toolheads.json.bad";
        f.close();
        boost::nowide::remove((spool_file() + ".bad").c_str());
        boost::nowide::rename(spool_file().c_str(), (spool_file() + ".bad").c_str());
    }
}

std::string grams_text(double grams)
{
    return wxString::Format("%.1f g", grams).utf8_string();
}

std::string tool_list(const std::map<int, double> &grams)
{
    std::string out;
    for (const auto &[tool, g] : grams)
        out += (out.empty() ? "T" : ", T") + std::to_string(tool) + " " + grams_text(g);
    return out;
}

void notify(const std::string &text, const std::string &link = std::string(), std::function<bool(wxEvtHandler *)> action = {})
{
    if (GUI::Plater *plater = wxGetApp().plater())
        if (auto *manager = plater->get_notification_manager())
            manager->push_notification(GUI::NotificationType::CustomNotification,
                                       GUI::NotificationManager::NotificationLevel::ImportantNotificationLevel, text, link,
                                       std::move(action));
}

// The upload succeeded: take the plate off the spools and say what was done.
void book_sent(int plate_idx, const std::map<int, double> &grams)
{
    if (wxGetApp().plater() == nullptr)
        return;
    SpoolStore           &store = shared_spools();
    std::map<int, double> unknown;
    for (const auto &[tool, g] : grams)
        if (g > 0. && !store.spool(tool).known())
            unknown[tool] = g;

    const std::string label = booking_label(plate_idx, true);
    if (!store.book(grams, label)) {
        notify(wxString::Format(_L("Plate %d sent. Nothing was booked off the spools: no remaining weight is entered for %s."),
                                plate_idx + 1, wxString::FromUTF8(tool_list(unknown)))
                   .utf8_string());
        return;
    }
    const Booking booked = store.history().back();
    booked_plates().insert(booking_signature(plate_idx, grams));
    const bool saved = save_shared_spools();

    wxString text = wxString::Format(_L("Plate %d sent. Booked off the spools: %s."), plate_idx + 1,
                                     wxString::FromUTF8(tool_list(booked.grams)));
    if (!unknown.empty())
        text += " " + wxString::Format(_L("Not booked (no remaining weight entered): %s."), wxString::FromUTF8(tool_list(unknown)));
    if (!saved)
        text += " " + _L("The spool data could not be saved.");

    auto done = std::make_shared<bool>(false);
    notify(text.utf8_string(), _u8L("Undo booking"), [booked, done](wxEvtHandler *) {
        SpoolStore &s = shared_spools();
        // only the booking this notification is about; older ones are undone in the Toolheads tab
        if (!*done && !s.history().empty() && s.history().back().label == booked.label && s.history().back().grams == booked.grams &&
            s.undo_last()) {
            *done = true;
            booked_plates().clear();
            save_shared_spools();
            notify(_u8L("Booking undone."));
        } else if (!*done)
            notify(_u8L("This booking is not the latest one any more. Please undo it in the Toolheads tab."));
        return true;
    });
}

} // namespace

SpoolStore &shared_spools()
{
    static SpoolStore store;
    static bool       loaded = false;
    if (!loaded) {
        loaded = true;
        load(store);
    }
    return store;
}

bool save_shared_spools()
{
    const std::string tmp = spool_file() + ".tmp";
    {
        boost::nowide::ofstream f(tmp, std::ios::binary | std::ios::trunc);
        f << shared_spools().to_json();
        f.flush();
        if (!f)
            return false;
    }
    boost::nowide::remove(spool_file().c_str());
    return boost::nowide::rename(tmp.c_str(), spool_file().c_str()) == 0;
}

std::set<std::string> &booked_plates()
{
    static std::set<std::string> booked;
    return booked;
}

std::string booking_signature(int plate_idx, const std::map<int, double> &grams)
{
    std::ostringstream s;
    s << plate_idx;
    for (const auto &[tool, g] : grams)
        s << '|' << tool << ':' << std::llround(g * 1000.);
    return s.str();
}

std::map<int, double> plate_grams(int plate_idx)
{
    std::map<int, double> out;
    GUI::Plater          *plater = wxGetApp().plater();
    if (plater == nullptr || plate_idx < 0 || plate_idx >= plater->get_partplate_list().get_plate_count())
        return out;
    GUI::PartPlate *plate = plater->get_partplate_list().get_plate(plate_idx);
    if (plate == nullptr || !plate->is_slice_result_valid() || plate->get_slice_result() == nullptr)
        return out;
    const GCodeProcessorResult &result = *plate->get_slice_result();
    for (const auto &[id, volume] : result.print_statistics.total_volumes_per_extruder)
        if (id < result.filament_densities.size())
            out[int(id)] = volume * 0.001 * double(result.filament_densities[id]);
    return out;
}

std::string booking_label(int plate_idx, bool sent)
{
    const std::string when = wxDateTime::Now().Format("%d.%m. %H:%M").ToStdString();
    return "Platte " + std::to_string(plate_idx + 1) + (sent ? " gesendet, " : ", ") + when;
}

std::function<void()> booking_for_send(int plate_idx)
{
    if (wxGetApp().preset_bundle == nullptr)
        return {};
    // the spools belong to the tools of the DTC
    const auto *model = wxGetApp().preset_bundle->printers.get_edited_preset().config.option<ConfigOptionString>("printer_model");
    if (model == nullptr || !D5X::is_printer_model(model->value))
        return {};
    const std::map<int, double> grams = plate_grams(plate_idx);
    if (grams.empty())
        return {};
    return [plate_idx, grams] { wxGetApp().CallAfter([plate_idx, grams] { book_sent(plate_idx, grams); }); };
}

}}} // namespace Slic3r::D5X::Toolheads
