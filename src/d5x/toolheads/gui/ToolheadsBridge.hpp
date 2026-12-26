// D5XSlicer (DTC) - toolheads tab: state for the page and the actions it asks for.
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
//
// Everything goes through OrcaSlicer's own presets, project settings and model, so the sidebar, the
// process settings and the 3MF project stay the single source of truth. UI thread only.
#pragma once

#include "d5x/toolheads/Proposals.hpp"
#include "d5x/toolheads/SpoolStore.hpp"

#include <nlohmann/json.hpp>

#include <chrono>
#include <set>
#include <memory>
#include <string>
#include <vector>

namespace Slic3r { namespace D5X { namespace Toolheads {

class ToolheadsBridge
{
public:
    ToolheadsBridge();

    // Empty object while the application is not ready.
    nlohmann::json state();
    // One message of the page: {"cmd": "...", ...}. Problems are reported in the next state.
    void handle(const nlohmann::json &message);

    // Automatic detail detection: what lies on the current plate ("" = nothing to look at, or the tab is
    // switched off for this printer or in the options), and the analysis of it.
    std::string auto_key() const;
    struct AutoResult
    {
        int  proposals    = 0;
        bool fine_details = false;
    };
    AutoResult auto_analyse();

private:
    struct AnalysedPart
    {
        PartInfo    info;
        std::string name;
    };

    void notify(const std::string &code, const std::string &kind = "info", nlohmann::json args = nlohmann::json::object());

    void set_filament(int tool, const std::string &preset);
    void set_colour(int tool, const std::string &colour);
    void set_nozzle(int tool, double diameter);
    void set_nozzle_type(int tool, const std::string &type);
    void swap_tools(int a, int b, bool filament, bool nozzle, bool keep_print);
    // Tells the printer (DX_SWAP_DOCKS) that the heads of two tools were swapped by hand. Only after the person confirmed it.
    void swap_printer_docks(int a, int b);
    // Tool change on request (T<n>), refused while the printer prints.
    void goto_tool(int tool);
    // The person put the nozzle back into the dock the pen sat in (DX_PEN_SLOT SLOT=-1). Only after the person confirmed it.
    void remove_pen();
    // Asks the printer every few seconds which dock holds the pen; the answer is in m_pen_slot.
    void poll_pen_slot();
    template<class Work> void ask_printer(Work work);
    void set_role(const std::string &key, int tool);
    void set_option(const std::string &key, const std::string &value);
    void set_part(size_t object_id, size_t volume_id, const std::string &key, int tool);
    void analyse(int sensitivity);
    void apply_proposals(int index); // -1: all that are still open
    void book_plate(bool again);
    void colour_estimate(); // colour distribution and tool changes of the plate before slicing
    nlohmann::json colour_state() const;
    void spool_estimate(const nlohmann::json &message);

    std::string model_signature() const;
    std::string current_booking() const;
    void        save_spools();

    SpoolStore               &m_spools; // shared with the booking on send (SpoolBooking.hpp)
    std::vector<AnalysedPart> m_parts;
    std::vector<Proposal>     m_proposals;
    std::vector<bool>         m_applied;
    bool                      m_analysed = false;
    std::string               m_analysis_signature;
    std::set<std::string>    &m_booked; // slice results already taken off the spools
    nlohmann::json            m_estimate;
    nlohmann::json            m_colour; // result of colour_estimate()
    std::string               m_colour_signature;
    nlohmann::json            m_message;
    int                       m_message_id = 0;
    // Commands to the printer run in a thread of their own (they wait up to 60 s for the printer, and the
    // interface stood still that long). The answer comes back to the interface thread; m_alive tells it whether
    // this object still exists, m_printer_busy keeps a second command back until the first has its answer.
    std::shared_ptr<bool>     m_alive = std::make_shared<bool>(true);
    bool                      m_printer_busy = false;
    int                                   m_pen_slot = -1; // dock the pen sits in, -1 = none or unknown
    bool                                  m_pen_polling = false;
    std::string                           m_pen_url; // printer m_pen_slot belongs to
    std::chrono::steady_clock::time_point m_pen_polled;
};

}}} // namespace Slic3r::D5X::Toolheads
