// D5XSlicer (D5X-TC) - which tilt axes the machine description (I1) allows.
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
//
// Since 2026-12-03 the bed is fixed (I1 bed.kinematics = "fixed") and the head is held level
// (hexapod.head_tilt_enabled = false). Both can come back by changing I1 only: the GUI shows the
// tilt functions ("5 Axes" tab, rail button, start page card, angles in the printer hub) when tilting() is true.
#pragma once

#include "libslic3r/Utils.hpp"

#include <nlohmann/json.hpp>

#include <fstream>
#include <string>

namespace Slic3r { namespace D5X {

struct MachineFeatures
{
    bool bed_tilt  = false;
    bool head_tilt = false;
    bool tilting() const { return bed_tilt || head_tilt; }

    // Missing or unreadable file: no tilting (the safe side).
    static MachineFeatures load(const std::string &i1_path)
    {
        MachineFeatures f;
        std::ifstream in(i1_path);
        if (!in)
            return f;
        try {
            const nlohmann::json j = nlohmann::json::parse(in);
            const auto &bed        = j.at("bed");
            f.bed_tilt  = bed.value("kinematics", std::string("3-PRS")) != "fixed" && bed.value("tilt_max", 0.0) > 0.0;
            f.head_tilt = j.at("hexapod").value("head_tilt_enabled", true);
        } catch (...) {
            f = MachineFeatures{};
        }
        return f;
    }

    // The installed I1 (resources/d5x/machine/d5x_machine.json), read once; a change needs a restart.
    static const MachineFeatures &current()
    {
        static const MachineFeatures f = load(resources_dir() + "/d5x/machine/d5x_machine.json");
        return f;
    }
};

}} // namespace Slic3r::D5X
