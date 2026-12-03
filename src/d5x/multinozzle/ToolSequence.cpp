// D5XSlicer (D5X-TC) - AP11 tool order per layer with the fewest tool changes, time and waste estimate.
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
#include "d5x/multinozzle/ToolSequence.hpp"

#include <algorithm>
#include <limits>
#include <map>
#include <set>

namespace Slic3r {
namespace D5X {
namespace MultiNozzle {

std::size_t count_tool_changes(const LayerTools &order, int initial_tool)
{
    std::size_t changes = 0;
    long        current = initial_tool;
    for (const std::vector<unsigned int> &layer : order)
        for (unsigned int tool : layer) {
            if (current >= 0 && long(tool) != current)
                ++changes;
            current = long(tool);
        }
    return changes;
}

namespace {

constexpr std::size_t kInf = std::numeric_limits<std::size_t>::max() / 4;

// Sorted, de-duplicated copy of a layer's tools.
std::vector<unsigned int> tool_set(const std::vector<unsigned int> &tools)
{
    std::vector<unsigned int> s(tools);
    std::sort(s.begin(), s.end());
    s.erase(std::unique(s.begin(), s.end()), s.end());
    return s;
}

// Changes inside one layer that starts after `prev` (-1: nothing loaded) and ends with `last`.
// Returns kInf if impossible (a tool is printed only once per layer).
std::size_t layer_cost(const std::vector<unsigned int> &set, long prev, unsigned int last)
{
    const std::size_t k        = set.size();
    const bool        prev_in  = prev >= 0 && std::binary_search(set.begin(), set.end(), (unsigned int) prev);
    if (k == 1)
        return (prev >= 0 && long(set.front()) != prev) ? 1 : 0;
    if (prev_in)
        return long(last) == prev ? kInf : k - 1;
    return prev < 0 ? k - 1 : k;
}

// Print order of one layer: start with `prev` if it is in the set, end with `last`,
// the remaining tools in ascending order between them.
std::vector<unsigned int> layer_order(const std::vector<unsigned int> &set, long prev, unsigned int last)
{
    std::vector<unsigned int> order;
    order.reserve(set.size());
    const bool prev_in = prev >= 0 && std::binary_search(set.begin(), set.end(), (unsigned int) prev);
    if (prev_in && long(last) != prev)
        order.push_back((unsigned int) prev);
    for (unsigned int t : set)
        if (t != last && !(prev_in && long(t) == prev))
            order.push_back(t);
    order.push_back(last);
    return order;
}

} // namespace

SequenceResult minimal_change_sequence(const LayerTools &layer_sets, int initial_tool)
{
    SequenceResult result;
    result.order.resize(layer_sets.size());

    // dp over the tool that is loaded after each layer; state -1 = nothing loaded yet.
    struct Cell { std::size_t cost; long prev_state; };
    std::vector<std::map<long, Cell>> dp(layer_sets.size());
    std::map<long, Cell>              current{{long(initial_tool < 0 ? -1 : initial_tool), Cell{0, -2}}};

    std::vector<std::vector<unsigned int>> sets(layer_sets.size());
    for (std::size_t i = 0; i < layer_sets.size(); ++i) {
        sets[i] = tool_set(layer_sets[i]);
        if (sets[i].empty()) {
            // carry the state over, remember where it came from
            std::map<long, Cell> next;
            for (const auto &[state, cell] : current)
                next[state] = Cell{cell.cost, state};
            dp[i]   = next;
            current = std::move(next);
            continue;
        }
        std::map<long, Cell> next;
        for (unsigned int last : sets[i]) {
            Cell best{kInf, -2};
            for (const auto &[state, cell] : current) {
                const std::size_t c = layer_cost(sets[i], state, last);
                if (c >= kInf || cell.cost >= kInf)
                    continue;
                // tie-break: prefer the smaller previous state, which keeps Orca's ascending order
                if (cell.cost + c < best.cost)
                    best = Cell{cell.cost + c, state};
            }
            if (best.cost < kInf)
                next[long(last)] = best;
        }
        dp[i]   = next;
        current = std::move(next);
    }

    if (layer_sets.empty() || current.empty())
        return result;

    // best final state: smallest cost, then smallest tool
    long        state = current.begin()->first;
    std::size_t best  = current.begin()->second.cost;
    for (const auto &[s, cell] : current)
        if (cell.cost < best) {
            best  = cell.cost;
            state = s;
        }
    result.changes = best;

    // backtrack
    for (std::size_t i = layer_sets.size(); i-- > 0;) {
        const Cell &cell = dp[i].at(state);
        if (!sets[i].empty())
            result.order[i] = layer_order(sets[i], cell.prev_state, (unsigned int) state);
        state = cell.prev_state;
    }
    return result;
}

std::size_t minimal_tool_changes(const LayerTools &layer_sets, int initial_tool)
{
    return minimal_change_sequence(layer_sets, initial_tool).changes;
}

ChangeEstimate estimate_changes(std::size_t changes, const ChangeCost &cost)
{
    ChangeEstimate e;
    e.changes   = changes;
    e.time_s    = double(changes) * cost.seconds_per_change;
    e.purge_mm3 = double(changes) * cost.purge_mm3_per_change;
    e.purge_g   = e.purge_mm3 * 1e-3 * cost.filament_density_g_cm3;
    return e;
}

} // namespace MultiNozzle
} // namespace D5X
} // namespace Slic3r
