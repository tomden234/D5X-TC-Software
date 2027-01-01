#pragma once
// D5X A18 (Tom 22.12.): "Alle Platten schnell" / "Aktuelle Platte schnell" next to "Slice".
// Normal slicing stays exact. Fast slicing merges tiny details: the contour is simplified with at least
// FAST_RESOLUTION mm (the process setting "resolution", D5X profile 0.012 mm). No automatic message.
#include <algorithm>
#include <atomic>

#include "libslic3r/Config.hpp"

namespace Slic3r::D5X::speed {

constexpr double FAST_RESOLUTION = 0.05; // mm, start value (Tom); larger = faster and smaller G-code, coarser fine details

inline std::atomic<bool> &fast_slice()
{
    static std::atomic<bool> on{false};
    return on;
}

// resolution for this slice: unchanged when normal, at least FAST_RESOLUTION when fast
inline double fast_resolution(double resolution, bool fast) { return fast ? std::max(resolution, FAST_RESOLUTION) : resolution; }

// the configuration handed to the slicing process
inline void apply_fast_slice(DynamicConfig &cfg)
{
    if (!fast_slice().load())
        return;
    if (auto *opt = cfg.option<ConfigOptionFloat>("resolution"))
        opt->value = fast_resolution(opt->value, true);
}

// same for a configuration passed on directly
template<class Config> Config with_fast_slice(Config cfg)
{
    apply_fast_slice(cfg);
    return cfg;
}

} // namespace Slic3r::D5X::speed
