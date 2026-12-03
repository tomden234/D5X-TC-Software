// D5XSlicer (D5X-TC) - prime/wipe station (AP13). License: AGPL-3.0, see LICENSE.txt.
#include "Station.hpp"

#include <boost/nowide/fstream.hpp>

#include <cmath>
#include <cstdlib>

namespace Slic3r {
namespace D5X {
namespace hub {

StationEstimate estimate_station(std::istream &in, const StationCost &cost)
{
    StationEstimate e;
    std::string     line;
    while (std::getline(in, line)) {
        if (line.rfind("D5X_PRIME_STATION", 0) == 0) {
            double       mm3 = 0.;
            const size_t p   = line.find(" MM3=");
            if (p != std::string::npos)
                mm3 = std::atof(line.c_str() + p + 5);
            if (!std::isfinite(mm3) || mm3 < 0.)
                mm3 = 0.;
            ++e.visits;
            e.waste_mm3 += mm3;
        } else if (line.rfind(";TYPE:Prime tower", 0) == 0)
            e.tower = true;
    }
    e.waste_g = e.waste_mm3 * cost.density_g_cm3 / 1000.;
    e.time_s  = double(e.visits) * cost.seconds_per_visit;
    return e;
}

StationEstimate estimate_station_file(const std::string &path, const StationCost &cost)
{
    boost::nowide::ifstream f(path, std::ios::binary);
    return f ? estimate_station(f, cost) : StationEstimate();
}

BinState check_bin(long visits, long count, long limit)
{
    if (count < 0 || limit <= 0)
        return BinState::unknown;
    return count + visits > limit ? BinState::too_full : BinState::ok;
}

} // namespace hub
} // namespace D5X
} // namespace Slic3r
