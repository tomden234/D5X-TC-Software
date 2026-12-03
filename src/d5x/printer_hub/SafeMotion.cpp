// D5XSlicer (D5X-TC) - printer hub (AP2): the only way the slicer moves the printer.
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
#include "SafeMotion.hpp"

#include <algorithm>
#include <cmath>
#include <iomanip>
#include <regex>
#include <sstream>

namespace Slic3r {
namespace D5X {
namespace hub {

using nlohmann::json;

json SafetyLimits::to_json() const
{
    return json{{"dry_run_required", true},
                {"twin_check", "POST /reachable collision=true, every " + std::to_string(int(twin_step)) + " mm"},
                {"travel_speed_mm_s", travel_speed},
                {"approach_speed_mm_s", approach_speed},
                {"jog_speed_mm_s", jog_speed},
                {"accel_mm_s2", accel},
                {"max_jog_mm", max_jog},
                {"lift_mm", lift}};
}

GuardResult check_printer_state(const PrinterStatus &s)
{
    GuardResult g;
    auto        add = [&g](const char *key, const std::string &text) { g.problems.push_back(std::string(key) + ": " + text); };
    if (!s.klippy_ready())
        add("klippy", "Klipper is not ready (" + (s.klippy_state.empty() ? std::string("unknown") : s.klippy_state) + ")");
    if (s.is_printing())
        add("printing", "a print is running or paused");
    if (!s.has_d5x)
        add("d5x", "status object d5x_kinematics missing (no D5X firmware)");
    else if (!s.dry_run_known || !s.dry_run)
        add("dry_run", "dry run is off (D5X_DRY_RUN ENABLE=1 required)");
    if (s.max_heater_target() > 0.0)
        add("heaters", "a heater target is above 0");
    if (!s.homed_xyz() && !s.d5x_homed)
        add("homed", "printer is not homed");
    if (s.tilt_mode)
        add("tilt", "tilt mode is on (D5X_TILT OFF)");
    if (s.position.size() < 3 || !std::isfinite(s.pos(0)) || !std::isfinite(s.pos(1)) || !std::isfinite(s.pos(2)))
        add("position", "position unknown");
    else if (s.position.size() >= 7) {
        const double a = s.pos(4), b = s.pos(5), p = s.pos(6);
        if (!(std::abs(a) <= 0.05 && std::abs(b) <= 0.05 && std::abs(p) <= 0.05))
            add("park", "bed or head not at 0 deg (park the bed with D5X_PARK_BED at the printer)");
    }
    g.allowed = g.problems.empty();
    return g;
}

const char *segment_role_name(SegmentRole r)
{
    switch (r) {
    case SegmentRole::travel: return "travel";
    case SegmentRole::approach: return "approach";
    case SegmentRole::seat: return "seat";
    case SegmentRole::retract: return "retract";
    case SegmentRole::jog: return "jog";
    }
    return "?";
}

const char *sample_class_name(SampleClass c)
{
    switch (c) {
    case SampleClass::ok: return "ok";
    case SampleClass::outside_volume: return "outside_volume";
    case SampleClass::dock_contact: return "dock_contact";
    case SampleClass::blocked: return "blocked";
    case SampleClass::twin_unavailable: return "twin_unavailable";
    }
    return "?";
}

bool sample_allowed(SampleClass c) { return c == SampleClass::ok || c == SampleClass::outside_volume || c == SampleClass::dock_contact; }

bool in_dock_zone(const Vec3 &p, int t, const MachineNominal &m, const SafetyLimits &lim)
{
    if (t < 0 || t > 7)
        return false;
    const Vec3 &d = m.docks[t].tip;
    // The dock row lies at negative y (front, R1-F8 radial approach from the bed centre); "out" = towards the frame.
    const double dy_out = d[1] <= 0 ? lim.dock_zone_y_out : lim.dock_zone_y_in;
    const double dy_in  = d[1] <= 0 ? lim.dock_zone_y_in : lim.dock_zone_y_out;
    return std::abs(p[0] - d[0]) <= lim.dock_zone_half_x && p[1] >= d[1] - dy_out && p[1] <= d[1] + dy_in &&
           p[2] >= d[2] - lim.dock_zone_z_below && p[2] <= d[2] + lim.dock_zone_z_above;
}

int dock_zone_of(const Vec3 &p, const MachineNominal &m, const SafetyLimits &lim)
{
    for (int t = 0; t < 8; ++t)
        if (in_dock_zone(p, t, m, lim))
            return t;
    return -1;
}

Vec3 dock_approach_point(const Vec3 &tip, const MachineNominal &m)
{
    const double r = std::hypot(tip[0], tip[1]);
    if (r < 1e-6)
        return tip;
    const double s = std::max(0.0, r - m.dock_safe_dx) / r;
    return {tip[0] * s, tip[1] * s, tip[2]};
}

SampleClass classify(const TwinVerdict &v, const Segment &seg, const MachineNominal &m, const SafetyLimits &lim, std::string *why)
{
    auto explain = [&](const std::string &s) {
        if (why != nullptr)
            *why = s;
    };
    if (!v.answered) {
        explain("twin service: " + v.error);
        return SampleClass::twin_unavailable;
    }
    if (v.ok)
        return SampleClass::ok;
    std::vector<std::string> others;
    std::string              details;
    for (const auto &r : v.reasons) {
        if (r.code != "build_volume" && std::find(others.begin(), others.end(), r.code) == others.end())
            others.push_back(r.code);
        if (!details.empty())
            details += "; ";
        details += r.code + (r.detail.empty() ? "" : " (" + r.detail + ")");
    }
    if (others.empty()) {
        explain(details);
        return SampleClass::outside_volume;
    }
    const bool dock_segment = seg.dock_tool >= 0 &&
                              (seg.role == SegmentRole::seat || seg.role == SegmentRole::retract || seg.role == SegmentRole::jog);
    if (dock_segment && others.size() == 1 && others[0] == "collision" && !v.contacts.empty()) {
        bool all_in_zone = true;
        for (const auto &c : v.contacts) {
            const bool head_static = ((c.a == "head" || c.a == "nozzle") && c.b == "static") ||
                                     ((c.b == "head" || c.b == "nozzle") && c.a == "static");
            if (!head_static || !c.has_point || !in_dock_zone(c.point, seg.dock_tool, m, lim)) {
                all_in_zone = false;
                break;
            }
        }
        if (all_in_zone) {
            explain("contact with the parked tool/dock T" + std::to_string(seg.dock_tool) + " inside its zone: " + details);
            return SampleClass::dock_contact;
        }
    }
    explain(details);
    return SampleClass::blocked;
}

// ------------------------------------------------------------------------------------------------
static void add_segment(MovePlan &plan, const Vec3 &from, const Vec3 &to, double speed, SegmentRole role, int dock_tool = -1)
{
    if (norm(to - from) < 1e-6)
        return;
    Segment s;
    s.from      = from;
    s.to        = to;
    s.speed     = speed;
    s.role      = role;
    s.dock_tool = dock_tool;
    plan.segments.push_back(s);
}

MovePlan plan_approach(const AnteachPoint &p, const Vec3 &cur, const MachineNominal &m, const SafetyLimits &lim)
{
    MovePlan plan;
    plan.goal     = std::string("approach ") + p.id;
    plan.point_id = p.id;
    if (const int t = dock_zone_of(cur, m, lim); t >= 0) {
        plan.error = "head is inside the zone of dock T" + std::to_string(t) + ": retract first";
        return plan;
    }
    if (p.kind == PointKind::dock) {
        // R1-F8 / AP9 _TOOLCHANGE: to the dock height, then to the radial approach point (head 0 deg, bed parked)
        const Vec3 a  = dock_approach_point(p.target(), m);
        const Vec3 up = {cur[0], cur[1], a[2]};
        add_segment(plan, cur, up, lim.travel_speed, SegmentRole::travel);
        add_segment(plan, up, a, lim.travel_speed, SegmentRole::travel);
        if (plan.segments.empty()) // already there: an empty plan is fine, nothing to send
            return plan;
        plan.segments.back().role = SegmentRole::approach;
    } else {
        const Vec3   t     = p.target();
        const Vec3   above = {t[0], t[1], t[2] + lim.lift};
        const double zt    = std::max(cur[2], above[2]);
        const Vec3   up    = {cur[0], cur[1], zt};
        const Vec3   over  = {above[0], above[1], zt};
        add_segment(plan, cur, up, lim.travel_speed, SegmentRole::travel);
        add_segment(plan, up, over, lim.travel_speed, SegmentRole::travel);
        add_segment(plan, over, above, lim.travel_speed, SegmentRole::approach);
    }
    return plan;
}

MovePlan plan_seat(const AnteachPoint &p, const Vec3 &cur, const MachineNominal &m, const SafetyLimits &lim)
{
    MovePlan plan;
    plan.goal     = std::string("seat ") + p.id;
    plan.point_id = p.id;
    const Vec3 t  = p.target();
    if (p.kind == PointKind::dock) {
        const Vec3 a       = dock_approach_point(t, m);
        const bool at_appr = norm(cur - a) <= lim.position_tolerance;
        if (!at_appr && !in_dock_zone(cur, p.tool, m, lim)) {
            plan.error = "move to the approach point of " + p.id + " first";
            return plan;
        }
        add_segment(plan, cur, t, lim.approach_speed, SegmentRole::seat, p.tool);
    } else {
        const bool above = std::hypot(cur[0] - t[0], cur[1] - t[1]) <= lim.position_tolerance && cur[2] >= t[2] - lim.position_tolerance &&
                           cur[2] <= t[2] + lim.lift + lim.position_tolerance;
        if (!above) {
            plan.error = "move above " + p.id + " first";
            return plan;
        }
        add_segment(plan, cur, t, lim.approach_speed, SegmentRole::seat);
    }
    return plan;
}

MovePlan plan_retract(const AnteachPoint &p, const Vec3 &cur, const MachineNominal &m, const SafetyLimits &lim)
{
    MovePlan plan;
    plan.goal     = std::string("retract ") + p.id;
    plan.point_id = p.id;
    if (p.kind == PointKind::dock) {
        const Vec3 a = dock_approach_point(p.target(), m);
        if (!in_dock_zone(cur, p.tool, m, lim) && norm(cur - a) > 3 * lim.max_jog) {
            plan.error = "head is not at " + p.id;
            return plan;
        }
        add_segment(plan, cur, a, lim.approach_speed, SegmentRole::retract, p.tool);
    } else {
        const Vec3 t  = p.target();
        const Vec3 up = {cur[0], cur[1], std::max(cur[2], t[2] + lim.lift)};
        add_segment(plan, cur, up, lim.approach_speed, SegmentRole::retract);
    }
    return plan;
}

MovePlan plan_jog(const Vec3 &cur, const Vec3 &d, const MachineNominal &m, const SafetyLimits &lim)
{
    MovePlan plan;
    plan.goal = "jog";
    for (int i = 0; i < 3; ++i)
        if (!std::isfinite(d[i]) || std::abs(d[i]) > lim.max_jog + 1e-9) {
            plan.error = "jog step larger than " + std::to_string(int(lim.max_jog)) + " mm";
            return plan;
        }
    const Vec3 to   = cur + d;
    int        dock = dock_zone_of(cur, m, lim);
    if (dock < 0)
        dock = dock_zone_of(to, m, lim);
    add_segment(plan, cur, to, lim.jog_speed, SegmentRole::jog, dock);
    return plan;
}

std::vector<std::pair<int, Vec3>> plan_samples(const MovePlan &plan, const SafetyLimits &lim)
{
    std::vector<std::pair<int, Vec3>> out;
    if (plan.segments.empty())
        return out;
    out.emplace_back(0, plan.segments.front().from);
    const double step = std::max(0.5, lim.twin_step);
    for (size_t k = 0; k < plan.segments.size(); ++k) {
        const Segment &s = plan.segments[k];
        const double   L = norm(s.to - s.from);
        const int      n = std::max(1, int(std::ceil(L / step - 1e-9)));
        for (int i = 1; i <= n; ++i)
            out.emplace_back(int(k), s.from + (s.to - s.from) * (double(i) / n));
    }
    return out;
}

static std::string fmt(double v, int prec = 3)
{
    std::ostringstream ss;
    ss.setf(std::ios::fixed);
    ss << std::setprecision(prec) << (std::abs(v) < 0.5 * std::pow(10.0, -prec) ? 0.0 : v);
    return ss.str();
}

std::string build_motion_script(const MovePlan &plan, const SafetyLimits &lim, double restore_velocity, double restore_accel)
{
    double vmax = 0.0;
    for (const auto &s : plan.segments)
        vmax = std::max(vmax, std::min(s.speed, lim.travel_speed));
    if (vmax <= 0.0)
        vmax = lim.jog_speed;
    std::ostringstream ss;
    ss << "SET_VELOCITY_LIMIT VELOCITY=" << fmt(vmax, 1) << " ACCEL=" << fmt(lim.accel, 0) << "\n";
    ss << "G90\n";
    for (const auto &s : plan.segments) {
        const double v = std::min(s.speed, lim.travel_speed);
        ss << "G1 X" << fmt(s.to[0]) << " Y" << fmt(s.to[1]) << " Z" << fmt(s.to[2]) << " F" << fmt(v * 60.0, 0) << "\n";
    }
    ss << "M400\n";
    if (std::isfinite(restore_velocity) && std::isfinite(restore_accel) && restore_velocity > 0 && restore_accel > 0)
        ss << "SET_VELOCITY_LIMIT VELOCITY=" << fmt(restore_velocity, 1) << " ACCEL=" << fmt(restore_accel, 0) << "\n";
    return ss.str();
}

static std::vector<std::string> split_lines(const std::string &script)
{
    std::vector<std::string> out;
    std::istringstream       in(script);
    std::string              line;
    while (std::getline(in, line)) {
        while (!line.empty() && (line.back() == '\r' || line.back() == ' ' || line.back() == '\t'))
            line.pop_back();
        size_t b = 0;
        while (b < line.size() && (line[b] == ' ' || line[b] == '\t'))
            ++b;
        line = line.substr(b);
        if (!line.empty())
            out.push_back(line);
    }
    return out;
}

bool script_allowed(const std::string &script, const SafetyLimits &lim, std::string *why)
{
    static const std::regex num_re("^-?[0-9]+(\\.[0-9]+)?$");
    static const std::regex svl_re("^SET_VELOCITY_LIMIT VELOCITY=(-?[0-9]+(?:\\.[0-9]+)?) ACCEL=(-?[0-9]+(?:\\.[0-9]+)?)$");
    static const std::regex g1_re("^G1 X(-?[0-9]+(?:\\.[0-9]+)?) Y(-?[0-9]+(?:\\.[0-9]+)?) Z(-?[0-9]+(?:\\.[0-9]+)?) F([0-9]+(?:\\.[0-9]+)?)$");
    auto reject = [why](const std::string &s) {
        if (why != nullptr)
            *why = s;
        return false;
    };
    int state = 0; // 0: expect limit, 1: moves, 2: after M400, 3: limits restored
    int moves = 0;
    for (const auto &line : split_lines(script)) {
        std::smatch m;
        if (std::regex_match(line, m, svl_re)) {
            const double v = std::stod(m[1]), a = std::stod(m[2]);
            if (state == 0) {
                if (v <= 0 || a <= 0 || v > lim.travel_speed + 1e-9 || a > lim.accel + 1e-9)
                    return reject("speed limit above the anteach limits: " + line);
                state = 1;
            } else if (state == 2) {
                if (v <= 0 || a <= 0)
                    return reject("invalid limit: " + line);
                state = 3;
            } else
                return reject("unexpected " + line);
        } else if (line == "G90") {
            if (state != 1)
                return reject("unexpected G90");
        } else if (std::regex_match(line, m, g1_re)) {
            if (state != 1)
                return reject("move outside the limited block: " + line);
            const double f = std::stod(m[4]);
            if (f <= 0 || f > lim.travel_speed * 60.0 + 1e-6)
                return reject("feed rate too high: " + line);
            for (int i = 1; i <= 3; ++i)
                if (std::abs(std::stod(m[i])) > 2000.0)
                    return reject("coordinate out of range: " + line);
            ++moves;
        } else if (line == "M400") {
            if (state != 1)
                return reject("unexpected M400");
            state = 2;
        } else
            return reject("not allowed: " + line);
    }
    if (state < 2)
        return reject("script does not end with M400");
    if (moves == 0)
        return reject("no move in script");
    return true;
}

bool save_script_allowed(const std::string &script, std::string *why)
{
    static const std::regex re("^SAVE_VARIABLE VARIABLE=[a-z0-9_]+ VALUE=-?[0-9]+(\\.[0-9]+)?$");
    const auto              lines = split_lines(script);
    if (lines.empty()) {
        if (why != nullptr)
            *why = "nothing to save";
        return false;
    }
    for (const auto &l : lines)
        if (!std::regex_match(l, re)) {
            if (why != nullptr)
                *why = "not allowed: " + l;
            return false;
        }
    return true;
}

// ------------------------------------------------------------------------------------------------
SafeMotion::SafeMotion(const MoonrakerClient &printer, const TwinClient &twin, MachineNominal machine, SafetyLimits limits, ObjectNames names)
    : m_printer(printer), m_twin(twin), m_machine(std::move(machine)), m_limits(limits), m_names(std::move(names))
{}

Result<PrinterStatus> SafeMotion::fresh_status() const
{
    auto r = m_printer.query(m_names.subscription());
    if (!r.ok)
        return Result<PrinterStatus>::failure_from(r);
    StatusModel model(m_names);
    model.apply(r.value.contains("status") ? r.value["status"] : json::object(),
                r.value.contains("eventtime") && r.value["eventtime"].is_number() ? r.value["eventtime"].get<double>() : 0.0);
    return Result<PrinterStatus>::success(model.status());
}

SampleCheck SafeMotion::check_point(const Vec3 &p, int tool) const
{
    SampleCheck c;
    c.point = p;
    TwinQuery q;
    q.point_bed = p;
    q.tool      = (tool >= 0 && tool <= 7) ? tool : 3;
    q.collision = true;
    const TwinVerdict v = m_twin.reachable(q);
    Segment           seg;
    seg.role      = SegmentRole::jog; // a pose inside a dock zone may touch that dock
    seg.dock_tool = dock_zone_of(p, m_machine, m_limits);
    c.cls          = classify(v, seg, m_machine, m_limits, &c.detail);
    c.codes        = v.codes();
    c.min_distance = v.min_distance;
    return c;
}

SafeMotion::Report SafeMotion::run_plan(const std::function<MovePlan(const Vec3 &)> &make_plan, bool send, const Progress &progress) const
{
    Report rep;
    auto   st = fresh_status();
    if (!st.ok) {
        rep.problems.push_back(std::string("printer: ") + error_kind_name(st.kind) + ": " + st.message);
        return rep;
    }
    rep.status_before = st.value;
    const GuardResult g = check_printer_state(st.value);
    if (!g.allowed) {
        rep.problems = g.problems;
        return rep;
    }
    const Vec3 cur{st.value.pos(0), st.value.pos(1), st.value.pos(2)};
    const MovePlan plan = make_plan(cur);
    if (!plan.error.empty()) {
        rep.problems.push_back("plan: " + plan.error);
        return rep;
    }
    if (plan.segments.empty()) {
        rep.allowed = true; // already there
        return rep;
    }
    rep.twin_tool = (st.value.tool >= 0 && st.value.tool <= 7) ? st.value.tool : 3;

    const auto samples = plan_samples(plan, m_limits);
    for (size_t i = 0; i < samples.size(); ++i) {
        TwinQuery q;
        q.point_bed = samples[i].second;
        q.tool      = rep.twin_tool;
        q.collision = true;
        const TwinVerdict v = m_twin.reachable(q);
        SampleCheck       c;
        c.segment      = samples[i].first;
        c.point        = samples[i].second;
        c.cls          = classify(v, plan.segments[size_t(c.segment)], m_machine, m_limits, &c.detail);
        c.codes        = v.codes();
        c.min_distance = v.min_distance;
        rep.samples.push_back(c);
        if (progress)
            progress(int(i + 1), int(samples.size()));
        if (!sample_allowed(c.cls)) {
            std::ostringstream ss;
            ss << "twin: " << sample_class_name(c.cls) << " at X" << fmt(c.point[0], 1) << " Y" << fmt(c.point[1], 1) << " Z"
               << fmt(c.point[2], 1) << ": " << c.detail;
            rep.problems.push_back(ss.str());
            return rep;
        }
    }

    rep.script = build_motion_script(plan, m_limits, st.value.max_velocity, st.value.max_accel);
    std::string why;
    if (!script_allowed(rep.script, m_limits, &why)) {
        rep.problems.push_back("script: " + why);
        return rep;
    }
    rep.allowed = true;
    if (!send)
        return rep;

    // Same state again right before sending (nothing may have changed during the twin check).
    auto st2 = fresh_status();
    if (!st2.ok) {
        rep.allowed = false;
        rep.problems.push_back(std::string("printer: ") + error_kind_name(st2.kind) + ": " + st2.message);
        return rep;
    }
    const GuardResult g2 = check_printer_state(st2.value);
    if (!g2.allowed) {
        rep.allowed  = false;
        rep.problems = g2.problems;
        return rep;
    }
    for (int i = 0; i < 3; ++i)
        if (std::abs(st2.value.pos(size_t(i)) - cur[size_t(i)]) > 0.01) {
            rep.allowed = false;
            rep.problems.push_back("position: printer moved during the check, please try again");
            return rep;
        }
    if (st2.value.tool != st.value.tool) {
        rep.allowed = false;
        rep.problems.push_back("tool: tool changed during the check");
        return rep;
    }
    auto sent = m_printer.gcode(rep.script);
    if (!sent.ok) {
        rep.problems.push_back(std::string("send: ") + error_kind_name(sent.kind) + ": " + sent.message);
        return rep;
    }
    rep.sent = true;
    return rep;
}

SafeMotion::Report SafeMotion::move_to_point(const AnteachPoint &p, Goal goal, bool send, const Progress &progress) const
{
    const MachineNominal &m   = m_machine;
    const SafetyLimits   &lim = m_limits;
    return run_plan(
        [&](const Vec3 &cur) {
            switch (goal) {
            case Goal::approach: return plan_approach(p, cur, m, lim);
            case Goal::seat: return plan_seat(p, cur, m, lim);
            case Goal::retract: return plan_retract(p, cur, m, lim);
            }
            return MovePlan();
        },
        send, progress);
}

SafeMotion::Report SafeMotion::jog(const Vec3 &delta, bool send, const Progress &progress) const
{
    const MachineNominal &m   = m_machine;
    const SafetyLimits   &lim = m_limits;
    return run_plan([&](const Vec3 &cur) { return plan_jog(cur, delta, m, lim); }, send, progress);
}

Result<Empty> SafeMotion::enable_dry_run() const
{
    auto st = fresh_status();
    if (!st.ok)
        return Result<Empty>::failure_from(st);
    if (!st.value.klippy_ready())
        return Result<Empty>::failure(ErrorKind::refused, "Klipper is not ready");
    return m_printer.gcode("D5X_DRY_RUN ENABLE=1");
}

Result<Empty> SafeMotion::send_save_variables(const AnteachData &data) const
{
    auto st = fresh_status();
    if (!st.ok)
        return Result<Empty>::failure_from(st);
    if (!st.value.klippy_ready())
        return Result<Empty>::failure(ErrorKind::refused, "Klipper is not ready");
    if (st.value.is_printing())
        return Result<Empty>::failure(ErrorKind::refused, "a print is running");
    const std::string script = data.save_variables_script();
    std::string       why;
    if (!save_script_allowed(script, &why))
        return Result<Empty>::failure(ErrorKind::refused, why);
    return m_printer.gcode(script);
}

} // namespace hub
} // namespace D5X
} // namespace Slic3r
