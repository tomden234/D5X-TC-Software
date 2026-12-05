// D5XSlicer (D5X-TC) - speed modes, time estimate, see TimeEstimate.hpp.
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
#include "TimeEstimate.hpp"

#include <algorithm>
#include <cmath>
#include <limits>

namespace Slic3r { namespace D5X { namespace speed {

namespace {

constexpr double AT_LIMIT = 0.95; // a move this close to its limit counts as running at it

struct NewMove
{
    double time;
    bool   flow_limited;
};

NewMove in_other_mode(const MoveSample &m, const RoleSettings &s, int from, int to)
{
    const int    role = int(m.role);
    const double cap  = m.max_volumetric > 0 && m.mm3_per_mm > 0 ? m.max_volumetric / m.mm3_per_mm :
                                                                   std::numeric_limits<double>::infinity();
    const double s0 = s.speed[role][from], s1 = s.speed[role][to];
    double       v1;
    bool         limited = false;
    if (s0 > 0 && s1 > 0) {
        const double base = std::min(s0, cap), target = std::min(s1, cap);
        v1      = m.speed >= AT_LIMIT * base ? m.speed * target / base : std::min(m.speed, target);
        limited = cap < AT_LIMIT * s1;
    } else {
        const double ratio = factors(Mode(to)).speed / factors(Mode(from)).speed;
        v1                 = ratio > 1 ? std::min(m.speed * ratio, std::max(cap, m.speed)) : m.speed * ratio;
        limited            = cap < AT_LIMIT * m.speed * ratio;
    }
    if (to == from)
        return {m.time, limited};

    const double a0 = s.accel[role][from], a1 = s.accel[role][to];
    const double fa = a0 > 0 && a1 > 0 ? a1 / a0 : factors(Mode(to)).accel / factors(Mode(from)).accel;

    const double cruise = std::min(m.length / m.speed, m.time);
    const double excess = m.time - cruise; // spent accelerating and braking
    double       time;
    if (excess > cruise) // never reaches its speed: only the acceleration counts
        time = std::max(m.time / std::sqrt(fa), m.length / v1);
    else
        time = cruise * m.speed / v1 + excess * (v1 / m.speed) / fa;
    return {time, limited};
}

} // namespace

Estimator::Estimator(const RoleSettings &settings, Mode sliced) : m_settings(settings), m_sliced(int(sliced)) {}

void Estimator::close_layer()
{
    for (int i = 0; i < MODE_COUNT; ++i) {
        double time = m_layer_new[i];
        // cooling would slow a faster layer down again
        if (time < m_layer_old && m_layer_min > 0)
            time = std::max(time, std::min(m_layer_old, m_layer_min));
        m_delta[i] += time - m_layer_old;
    }
    m_layer_new = {};
    m_layer_old = m_layer_min = 0;
}

void Estimator::add(const MoveSample &m)
{
    if (!(m.time > 0) || !std::isfinite(m.time))
        return;
    if (m.layer != m_layer) {
        close_layer();
        m_layer = m.layer;
    }
    m_layer_old += m.time;
    const bool scales = m.role != Role::fixed && m.layer > 0 && m.length > 0 && m.speed > 0;
    if (m.role != Role::travel && m.role != Role::fixed && m.layer > 0)
        m_layer_min = std::max(m_layer_min, m.min_layer_time);
    if (scales && m.role != Role::travel)
        m_printing += m.time;
    for (int i = 0; i < MODE_COUNT; ++i) {
        if (!scales) {
            m_layer_new[i] += m.time;
            continue;
        }
        const NewMove n = in_other_mode(m, m_settings, m_sliced, i);
        m_layer_new[i] += n.time;
        if (n.flow_limited && m.role != Role::travel) {
            m_limited[i] += m.time;
            m_cap_weight += m.time;
            m_cap_sum += m.time * m.max_volumetric;
        }
    }
}

Estimate Estimator::finish(double total)
{
    close_layer();
    Estimate e;
    for (int i = 0; i < MODE_COUNT; ++i) {
        e.seconds[i]      = std::max(0.0, total + (i == m_sliced ? 0.0 : m_delta[i]));
        e.flow_limited[i] = m_printing > 0 ? m_limited[i] / m_printing : 0.0;
    }
    e.max_volumetric = m_cap_weight > 0 ? m_cap_sum / m_cap_weight : 0.0;
    return e;
}

FlowHint flow_hint(const PerMode &flow_limited)
{
    if (flow_limited[int(Mode::sport)] >= 0.5)
        return FlowHint::faster_little;
    if (flow_limited[int(Mode::turbo)] >= 0.5)
        return FlowHint::turbo_little;
    return FlowHint::none;
}

FlowHint flow_hint(const RoleSettings &settings, double infill_area, double wall_area, double max_volumetric)
{
    if (!(max_volumetric > 0) || !(infill_area > 0) || !(wall_area > 0))
        return FlowHint::none;
    // both main roles reach the flow limit at the speed of this mode already
    const auto reached = [&](Mode mode) {
        const double infill = settings.speed[int(Role::sparse_infill)][int(mode)] * infill_area;
        const double wall   = settings.speed[int(Role::inner_wall)][int(mode)] * wall_area;
        return infill >= AT_LIMIT * max_volumetric && wall >= AT_LIMIT * max_volumetric;
    };
    if (reached(Mode::standard))
        return FlowHint::faster_little;
    if (reached(Mode::sport))
        return FlowHint::turbo_little;
    return FlowHint::none;
}

double line_area(double width, double layer_height)
{
    if (!(width > 0) || !(layer_height > 0))
        return 0;
    const double h = std::min(layer_height, width);
    return h * (width - h * (1.0 - 3.14159265358979323846 / 4.0));
}

std::string format_duration(double seconds)
{
    if (!(seconds >= 60))
        return "<1 min";
    const long long minutes = std::llround(seconds / 60.0);
    const long long hours = minutes / 60, rest = minutes % 60;
    if (hours >= 48) {
        const long long h = std::llround(seconds / 3600.0);
        return std::to_string(h / 24) + " d " + std::to_string(h % 24) + " h";
    }
    if (hours == 0)
        return std::to_string(rest) + " min";
    return std::to_string(hours) + " h " + (rest < 10 ? "0" : "") + std::to_string(rest) + " min";
}

}}} // namespace Slic3r::D5X::speed
