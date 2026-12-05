// D5XSlicer (D5X-TC) - toolheads tab: how much filament is left on the spool of every tool.
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
//
// UI independent. The remaining weight is entered by the user and reduced by booking the filament use
// of a sliced plate. No sensor is involved; estimate_from_rotation() is the formula an encoder on the
// spool holder would need (no hardware exists yet).
#pragma once

#include <map>
#include <string>
#include <vector>

namespace Slic3r { namespace D5X { namespace Toolheads {

struct Spool
{
    double remaining_g = -1.;    // < 0: unknown
    double capacity_g  = 1000.;  // net weight of a full spool
    bool   known() const { return remaining_g >= 0.; }
};

struct Booking
{
    std::string           label;
    std::map<int, double> grams; // tool index (0-based) -> grams actually taken off
};

class SpoolStore
{
public:
    static constexpr int    MAX_TOOLS    = 64;
    static constexpr size_t HISTORY_SIZE = 20;

    Spool spool(int tool) const;
    void  set(int tool, double remaining_g, double capacity_g);
    // Takes the used weight off every spool with a known weight (never below zero).
    // Returns false when no spool changed.
    bool book(const std::map<int, double> &used_g, const std::string &label);
    bool undo_last();
    void swap_tools(int a, int b);

    const std::vector<Booking> &history() const { return m_history; }

    std::string to_json() const;
    bool        from_json(const std::string &text); // false: not readable, the store stays unchanged

private:
    std::map<int, Spool> m_spools;
    std::vector<Booking> m_history; // newest last
};

struct RotationEstimate
{
    bool   valid         = false;
    double radius_mm     = 0.; // current winding radius
    double remaining_g   = 0.;
    double uncertainty_g = 0.; // from the angle error
};

// feed_mm of filament pulled off while the spool turned angle_deg gives the winding radius r = feed / angle.
// The wound mass grows with the ring area: m = full_g * (r^2 - core^2) / (full^2 - core^2).
RotationEstimate estimate_from_rotation(double feed_mm, double angle_deg, double core_diameter_mm, double full_diameter_mm,
                                        double full_g, double angle_error_deg = 1.0);

}}} // namespace Slic3r::D5X::Toolheads
