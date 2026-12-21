// D5X: a model with more colours than the DTC (5X) has 0.5 mm heads is imported (Tom 2026-12-20, issue 11).
// Copyright (c) 2026 DTC project. License: AGPL-3.0.
//
// The DTC (5X) carries six heads with a 0.5 mm nozzle, one with 0.25 mm and one with 1.0 mm. A model with more
// than six colours either uses the 0.25 mm and the 1.0 mm head as well (eight colours) or stays on the six
// 0.5 mm heads. Colours that have no head of their own are merged into the most similar colour of the model
// (CIEDE2000). The heads keep the colours set in the slicer ("ours") or take the colours of the model.
//
// Plain rules only, no OrcaSlicer types: the dialog is gui/ImportColoursDialog.cpp, the hook is in Plater.cpp.
#pragma once

#include "ColorSpace.hpp"

#include <algorithm>
#include <cmath>
#include <cstddef>
#include <map>
#include <numeric>
#include <vector>

namespace Slic3r { namespace D5X { namespace Color {

// Filament slots (zero-based) of the nozzle size most heads carry, ascending: the six 0.5 mm heads of the DTC.
inline std::vector<int> standard_slots(const std::vector<double> &nozzle_diameters)
{
    std::map<long, int> count;
    for (double d : nozzle_diameters)
        ++count[std::lround(d * 100.)];
    long best = 0;
    int  most = 0;
    for (const auto &[size, n] : count)
        if (n > most) { // ties: the smaller nozzle (std::map is ascending)
            most = n;
            best = size;
        }
    std::vector<int> out;
    for (std::size_t i = 0; i < nozzle_diameters.size(); ++i)
        if (std::lround(nozzle_diameters[i] * 100.) == best)
            out.push_back(int(i));
    return out;
}

// All slots in the order they are given away: the standard heads first, then the others from the largest nozzle
// to the smallest (the 0.25 mm head is the slowest, it comes last).
inline std::vector<int> all_slots(const std::vector<double> &nozzle_diameters)
{
    std::vector<int> out = standard_slots(nozzle_diameters);
    std::vector<int> rest;
    for (std::size_t i = 0; i < nozzle_diameters.size(); ++i)
        if (std::find(out.begin(), out.end(), int(i)) == out.end())
            rest.push_back(int(i));
    std::stable_sort(rest.begin(), rest.end(), [&](int a, int b) { return nozzle_diameters[std::size_t(a)] > nozzle_diameters[std::size_t(b)]; });
    out.insert(out.end(), rest.begin(), rest.end());
    return out;
}

struct ImportPlan
{
    std::map<int, int>  slot_of;      // filament of the file (zero-based) -> slot of the printer (zero-based)
    std::map<int, Rgb8> model_colour; // slot -> colour of the model printed there (only where the file names a colour)
    int                 merged = 0;   // colours of the model that share a head with another colour
};

// used:          filaments of the file the objects use (zero-based, each once).
// file_colours:  colour per filament of the file; may be shorter than the highest filament (colour unknown).
// targets:       slots that may be used, in the order they are given away (standard_slots() or all_slots()).
// our_colours:   colour per slot as set in the slicer.
// keep_ours:     true: the heads keep their colours and every colour of the model goes to the head whose colour
//                is closest, each head once (in file order when the colours do not tell the heads apart);
//                false: the heads are given away in order and take the colours of the model.
inline ImportPlan plan_import(std::vector<int> used, const std::vector<Rgb8> &file_colours, const std::vector<int> &targets,
                              const std::vector<Rgb8> &our_colours, bool keep_ours)
{
    ImportPlan plan;
    std::sort(used.begin(), used.end());
    used.erase(std::unique(used.begin(), used.end()), used.end());
    if (used.empty() || targets.empty())
        return plan;

    auto known  = [&](int f) { return f >= 0 && std::size_t(f) < file_colours.size(); };
    auto colour = [&](int f) { return file_colours[std::size_t(f)]; };

    // groups of file filaments that share a head; the first member names the colour of the group
    std::vector<std::vector<int>> groups;
    for (int f : used)
        groups.push_back({f});
    while (groups.size() > targets.size()) {
        std::size_t a = groups.size() - 2, b = groups.size() - 1; // colours unknown: the last ones fold together
        double      best = -1.;
        for (std::size_t i = 0; i < groups.size(); ++i)
            for (std::size_t j = i + 1; j < groups.size(); ++j) {
                if (!known(groups[i].front()) || !known(groups[j].front()))
                    continue;
                const double d = ciede2000(colour(groups[i].front()), colour(groups[j].front()));
                if (best < 0. || d < best) {
                    best = d;
                    a    = i;
                    b    = j;
                }
            }
        plan.merged += 1;
        groups[a].insert(groups[a].end(), groups[b].begin(), groups[b].end());
        groups.erase(groups.begin() + std::ptrdiff_t(b));
    }

    // which head each group gets
    std::vector<std::size_t> pick(groups.size());
    std::iota(pick.begin(), pick.end(), std::size_t(0)); // in order
    bool by_colour = keep_ours;
    for (const auto &g : groups)
        by_colour = by_colour && known(g.front());
    for (int t : targets)
        by_colour = by_colour && t >= 0 && std::size_t(t) < our_colours.size();
    if (by_colour) {
        bool distinct = false; // do our colours tell the heads apart at all?
        for (int t : targets)
            distinct = distinct || our_colours[std::size_t(t)] != our_colours[std::size_t(targets.front())];
        by_colour = distinct;
    }
    if (by_colour) {
        // smallest sum of colour differences, each head once: at most 8 heads, so all orders are tried
        std::vector<std::size_t> order(targets.size());
        std::iota(order.begin(), order.end(), std::size_t(0));
        double best = -1.;
        do {
            double sum = 0.;
            for (std::size_t g = 0; g < groups.size(); ++g)
                sum += ciede2000(colour(groups[g].front()), our_colours[std::size_t(targets[order[g]])]);
            if (best < 0. || sum < best - 1e-9) {
                best = sum;
                std::copy(order.begin(), order.begin() + std::ptrdiff_t(groups.size()), pick.begin());
            }
            // the tail behind the groups does not matter: skip its permutations
            std::reverse(order.begin() + std::ptrdiff_t(groups.size()), order.end());
        } while (std::next_permutation(order.begin(), order.end()));
    }

    for (std::size_t g = 0; g < groups.size(); ++g) {
        const int slot = targets[pick[g]];
        for (int f : groups[g])
            plan.slot_of[f] = slot;
        if (known(groups[g].front()))
            plan.model_colour[slot] = colour(groups[g].front());
    }
    return plan;
}

}}} // namespace Slic3r::D5X::Color
