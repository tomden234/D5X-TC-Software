// D5XSlicer (D5X-TC) - AP12 layer planning of mixed slots (see MixPlanner.hpp).
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
#include "MixPlanner.hpp"

#include <algorithm>
#include <cmath>
#include <cstdlib>
#include <limits>
#include <map>
#include <set>
#include <string>

namespace Slic3r { namespace D5X { namespace Cmyk {

double default_tolerance_layers()
{
    static const double value = [] {
        std::string env;
#ifdef _MSC_VER
        char  *buf = nullptr;
        size_t len = 0;
        if (_dupenv_s(&buf, &len, "D5X_CMYK_TOLERANCE") == 0 && buf) {
            env = buf;
            std::free(buf);
        }
#else
        if (const char *e = std::getenv("D5X_CMYK_TOLERANCE"))
            env = e;
#endif
        if (!env.empty()) {
            char *end = nullptr;
            const double v = std::strtod(env.c_str(), &end);
            if (end != env.c_str() && std::isfinite(v) && v >= 0. && v <= 10.)
                return v;
        }
        return 1.0;
    }();
    return value;
}

namespace {

bool contains(const std::vector<unsigned int> &v, unsigned int x) { return std::find(v.begin(), v.end(), x) != v.end(); }

} // namespace

size_t pick_component(const std::vector<long long> &accum, const std::vector<unsigned int> &tools, long long lh_units,
                      const PickPolicy &policy, const std::vector<unsigned int> &layer_tools,
                      const std::vector<unsigned int> &prev_layer_tools)
{
    // Orca: the first component with the largest credit.
    size_t am = 0;
    for (size_t k = 1; k < accum.size(); ++k)
        if (accum[k] > accum[am])
            am = k;
    if (!(policy.tolerance_layers > 0.) || accum.size() < 2 || tools.size() != accum.size())
        return am;

    const long long tol = std::llround(policy.tolerance_layers * double(lh_units));
    auto key = [&](size_t k) {
        int v = 0;
        if (policy.prefer_shared && contains(layer_tools, tools[k]))
            v += 2;
        if (policy.prefer_previous && contains(prev_layer_tools, tools[k]))
            v += 1;
        return v;
    };
    size_t best = am;
    int best_key = key(am);
    for (size_t k = 0; k < accum.size(); ++k) {
        if (k == am || accum[k] - lh_units < -tol)
            continue;
        const int kk = key(k);
        if (kk > best_key || (kk == best_key && accum[k] > accum[best])) {
            best = k;
            best_key = kk;
        }
    }
    return best;
}

int min_changes(const std::vector<std::vector<int>> &layer_sets_in, std::vector<std::vector<int>> *order_out)
{
    struct State
    {
        int  cost = 0;
        int  prev = -1;  // last tool of the previous printed layer (-1: none)
    };
    // sets: sorted, unique
    std::vector<std::vector<int>> sets = layer_sets_in;
    for (auto &s : sets) {
        std::sort(s.begin(), s.end());
        s.erase(std::unique(s.begin(), s.end()), s.end());
    }
    // history[i]: last tool -> state, for printed layers only.
    std::vector<std::map<int, State>> history(sets.size());
    std::map<int, State> cur;  // last tool -> best state
    cur[-1] = State{0, -2};
    for (size_t i = 0; i < sets.size(); ++i) {
        const std::vector<int> &T = sets[i];
        if (T.empty()) {
            history[i] = cur;
            continue;
        }
        std::map<int, State> next;
        for (int l : T) {
            State best{std::numeric_limits<int>::max(), -2};
            for (const auto &[p, st] : cur) {
                int changes;
                const bool p_in = std::binary_search(T.begin(), T.end(), p);
                if (p == -1)
                    changes = int(T.size()) - 1;
                else if (T.size() == 1)
                    changes = (p != l) ? 1 : 0;
                else if (p_in && p != l)
                    changes = int(T.size()) - 1;
                else
                    changes = int(T.size());
                const int c = st.cost + changes;
                if (c < best.cost) {
                    best.cost = c;
                    best.prev = p;
                }
            }
            next[l] = best;
        }
        cur = std::move(next);
        history[i] = cur;
    }
    int total = std::numeric_limits<int>::max();
    int last = -1;
    for (const auto &[l, st] : cur)
        if (st.cost < total) {
            total = st.cost;
            last = l;
        }
    if (total == std::numeric_limits<int>::max())
        total = 0;

    if (order_out) {
        order_out->assign(sets.size(), {});
        // Walk back through the printed layers.
        int l = last;
        for (size_t ii = sets.size(); ii-- > 0;) {
            const std::vector<int> &T = sets[ii];
            if (T.empty())
                continue;
            const State &st = history[ii].at(l);
            const int p = st.prev;
            std::vector<int> order;
            if (T.size() == 1) {
                order = T;
            } else {
                int first;
                if (p >= 0 && p != l && std::binary_search(T.begin(), T.end(), p))
                    first = p;
                else
                    first = (T[0] != l) ? T[0] : T[1];
                order.push_back(first);
                for (int t : T)
                    if (t != first && t != l)
                        order.push_back(t);
                order.push_back(l);
            }
            (*order_out)[ii] = order;
            l = p;
            if (l < 0)
                break;
        }
    }
    return total;
}

int orca_order_changes(const std::vector<std::vector<int>> &layer_sets)
{
    int prev_last = -1, changes = 0;
    for (std::vector<int> T : layer_sets) {
        std::sort(T.begin(), T.end());
        T.erase(std::unique(T.begin(), T.end()), T.end());
        if (T.empty())
            continue;
        std::vector<int> order;
        if (prev_last >= 0 && std::binary_search(T.begin(), T.end(), prev_last))
            order.push_back(prev_last);
        for (int t : T)
            if (t != prev_last)
                order.push_back(t);
        if (prev_last >= 0 && order.front() != prev_last)
            ++changes;
        changes += int(order.size()) - 1;
        prev_last = order.back();
    }
    return changes;
}

PlanResult simulate_plan(const PlanInput &in, const PickPolicy &policy)
{
    PlanResult res;
    struct SlotSim
    {
        std::vector<unsigned int> tools;
        std::vector<double>       ratio;
        std::vector<long long>    accum;
        std::vector<long long>    count;
        int last_tool = -1, run = 0;
    };
    std::vector<SlotSim> sims(in.slots.size());
    res.slots.resize(in.slots.size());
    for (size_t s = 0; s < in.slots.size(); ++s) {
        const Recipe &r = in.slots[s];
        for (size_t k = 0; k < r.components.size(); ++k) {
            sims[s].tools.push_back(unsigned(r.components[k].tool));
            sims[s].ratio.push_back(r.fraction(k));
            res.slots[s].target_fraction.push_back(r.fraction(k));
        }
        sims[s].accum.assign(r.components.size(), 0);
        sims[s].count.assign(r.components.size(), 0);
    }

    std::vector<std::vector<int>> layer_sets(in.layer_slots.size());
    res.layers.resize(in.layer_slots.size());
    std::vector<unsigned int> prev_tools;
    for (size_t li = 0; li < in.layer_slots.size(); ++li) {
        // Orca: credit = llround(ratio * lh) with lh in 1e-6 mm (calc_slot_lh, whole-layer DRR branch).
        const double    lh_mm = (li == 0 && in.first_layer_height_mm > 0.) ? in.first_layer_height_mm : in.layer_height_mm;
        const long long lh_units = std::llround(lh_mm * 1e6);
        std::vector<unsigned int> layer_tools;
        if (li < in.layer_tools.size())
            for (int t : in.layer_tools[li])
                if (!contains(layer_tools, unsigned(t)))
                    layer_tools.push_back(unsigned(t));
        LayerPlan &lp = res.layers[li];
        for (int s : in.layer_slots[li]) {
            if (s < 0 || size_t(s) >= sims.size() || sims[size_t(s)].tools.empty()) {
                lp.picks.push_back(-1);
                continue;
            }
            SlotSim &sim = sims[size_t(s)];
            res.slots[size_t(s)].layers++;
            if (in.sublayers) {
                for (unsigned int t : sim.tools)
                    if (!contains(layer_tools, t))
                        layer_tools.push_back(t);
                lp.picks.push_back(-1);
                continue;
            }
            for (size_t k = 0; k < sim.accum.size(); ++k)
                sim.accum[k] += std::llround(sim.ratio[k] * double(lh_units));
            const size_t sel = pick_component(sim.accum, sim.tools, lh_units, policy, layer_tools, prev_tools);
            sim.accum[sel] -= lh_units;
            sim.count[sel]++;
            for (long long a : sim.accum)
                res.slots[size_t(s)].max_credit_layers =
                    std::max(res.slots[size_t(s)].max_credit_layers, std::abs(double(a)) / double(lh_units));
            const int tool = int(sim.tools[sel]);
            sim.run = (tool == sim.last_tool) ? sim.run + 1 : 1;
            sim.last_tool = tool;
            res.slots[size_t(s)].longest_run = std::max(res.slots[size_t(s)].longest_run, sim.run);
            lp.picks.push_back(tool);
            if (!contains(layer_tools, unsigned(tool)))
                layer_tools.push_back(unsigned(tool));
        }
        std::sort(layer_tools.begin(), layer_tools.end());
        for (unsigned int t : layer_tools)
            layer_sets[li].push_back(int(t));
        prev_tools = layer_tools;
    }

    std::vector<std::vector<int>> orders;
    res.total_changes = min_changes(layer_sets, &orders);
    res.orca_order_changes = orca_order_changes(layer_sets);
    // Per-layer change count along the optimal order.
    int prev_last = -1;
    size_t printed = 0, tool_sum = 0;
    for (size_t li = 0; li < res.layers.size(); ++li) {
        LayerPlan &lp = res.layers[li];
        lp.tools = orders[li];
        if (lp.tools.empty())
            continue;
        int c = 0;
        if (prev_last >= 0 && lp.tools.front() != prev_last)
            ++c;
        c += int(lp.tools.size()) - 1;
        lp.changes = c;
        prev_last = lp.tools.back();
        ++printed;
        tool_sum += lp.tools.size();
    }
    res.mean_tools_per_layer = printed ? double(tool_sum) / double(printed) : 0.;

    for (size_t s = 0; s < sims.size(); ++s) {
        SlotStats &st = res.slots[s];
        long long total = 0;
        for (long long c : sims[s].count)
            total += c;
        for (size_t k = 0; k < sims[s].count.size(); ++k) {
            const double f = (in.sublayers || total == 0) ? st.target_fraction[k] : double(sims[s].count[k]) / double(total);
            st.realized_fraction.push_back(f);
            st.max_fraction_error = std::max(st.max_fraction_error, std::abs(f - st.target_fraction[k]));
        }
        if (in.sublayers)
            st.longest_run = 1;
    }
    return res;
}

}}} // namespace Slic3r::D5X::Cmyk
