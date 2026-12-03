// D5XSlicer (D5X-TC) - printer hub command line tool (AP2).
// Used by the integration tests (d5x_services/printer_hub/tests) against the Moonraker mock and
// the twin service, and for first tests at the real printer. Every motion goes through
// SafeMotion (dry run, twin check, whitelist) exactly like the anteach dialog in the GUI.
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
#include "d5x/printer_hub/Anteach.hpp"
#include "d5x/printer_hub/MoonrakerClient.hpp"
#include "d5x/printer_hub/SafeMotion.hpp"
#include "d5x/printer_hub/StatusStream.hpp"
#include "d5x/printer_hub/TwinClient.hpp"

#include <boost/filesystem.hpp>

#include <atomic>
#include <cstdio>
#include <cstdlib>
#include <iostream>
#include <mutex>
#include <string>
#include <thread>
#include <vector>

using namespace Slic3r::D5X::hub;
using nlohmann::json;

namespace {

struct Options
{
    std::string printer{"http://127.0.0.1:7125"};
    std::string twin{"http://127.0.0.1:8765"};
    std::string api_key;
    std::string i1{D5X_I1_PATH};
    double      step{10.0};
    std::vector<std::string> args;
};

void usage()
{
    std::puts(
        "d5x_hub_cli [--printer URL] [--twin URL] [--api-key-env VAR] [--i1 FILE] [--step MM] COMMAND\n"
        "  info | status | guard | webcams | stream SECONDS\n"
        "  check-point X Y Z [TOOL] | check-all [ANTEACH.json]\n"
        "  plan POINT approach|seat|retract [ANTEACH.json]   (twin check only, nothing is sent)\n"
        "  move POINT approach|seat|retract [ANTEACH.json]   (twin check, then send)\n"
        "  jog DX DY DZ [--check-only]\n"
        "  dry-run-on\n"
        "  teach POINT ANTEACH.json | teach-tool ANTEACH.json | set-nominal POINT X Y Z ANTEACH.json\n"
        "  save-vars ANTEACH.json\n"
        "  print-start FILE | pause | resume | cancel\n"
        "  anteach-demo ANTEACH.json [DOCKS]   (whole assistant sequence, for the twin/mock test)\n"
        "Exit code: 0 ok, 2 refused/blocked by the safety rules, 1 error.");
}

json status_json(const PrinterStatus &s)
{
    auto heater = [](const HeaterState &h) -> json {
        if (!h.present)
            return nullptr;
        return json{{"temperature", std::isfinite(h.temperature) ? json(h.temperature) : json(nullptr)}, {"target", h.target}};
    };
    json tools = json::array();
    for (const auto &t : s.tools)
        tools.push_back(heater(t));
    return json{{"klippy_state", s.klippy_state},
                {"print_state", s.print_state},
                {"filename", s.filename},
                {"progress", s.progress},
                {"bed_inner", heater(s.bed_inner)},
                {"bed_outer", heater(s.bed_outer)},
                {"chamber", heater(s.chamber)},
                {"tools", tools},
                {"position", s.position},
                {"homed_axes", s.homed_axes},
                {"has_d5x", s.has_d5x},
                {"tool", s.tool},
                {"dry_run", s.dry_run},
                {"tilt_mode", s.tilt_mode},
                {"chamber_temp_max", s.chamber_temp_max}};
}

json report_json(const SafeMotion::Report &r)
{
    json samples = json::array();
    int  counts[5] = {0, 0, 0, 0, 0};
    for (const auto &c : r.samples)
        ++counts[int(c.cls)];
    json last = nullptr;
    if (!r.samples.empty()) {
        const auto &c = r.samples.back();
        last          = json{{"point", c.point}, {"class", sample_class_name(c.cls)}, {"codes", c.codes}, {"detail", c.detail}};
    }
    json list = json::array();
    for (const auto &c : r.samples)
        list.push_back({{"segment", c.segment},
                        {"point", c.point},
                        {"class", sample_class_name(c.cls)},
                        {"codes", c.codes},
                        {"min_distance", std::isfinite(c.min_distance) ? json(c.min_distance) : json(nullptr)}});
    return json{{"allowed", r.allowed},
                {"sent", r.sent},
                {"problems", r.problems},
                {"samples", r.samples.size()},
                {"classes",
                 {{"ok", counts[0]}, {"outside_volume", counts[1]}, {"dock_contact", counts[2]}, {"blocked", counts[3]}, {"twin_unavailable", counts[4]}}},
                {"last_sample", last},
                {"sample_list", list},
                {"twin_tool", r.twin_tool},
                {"script", r.script}};
}

int print_json(const json &j, int code)
{
    std::cout << j.dump(2) << std::endl;
    return code;
}

AnteachData load_or_defaults(const std::string &path, const MachineNominal &m)
{
    if (!path.empty() && boost::filesystem::exists(path)) {
        auto r = AnteachData::load(path);
        if (r.ok)
            return r.value;
        std::cerr << "warning: " << r.message << ", using defaults\n";
    }
    return AnteachData::defaults(m);
}

SafeMotion::Goal parse_goal(const std::string &g, bool &ok)
{
    ok = true;
    if (g == "approach")
        return SafeMotion::Goal::approach;
    if (g == "seat")
        return SafeMotion::Goal::seat;
    if (g == "retract")
        return SafeMotion::Goal::retract;
    ok = false;
    return SafeMotion::Goal::approach;
}

} // namespace

int main(int argc, char **argv)
{
    Options o;
    for (int i = 1; i < argc; ++i) {
        const std::string a = argv[i];
        auto              next = [&](std::string &dst) {
            if (i + 1 < argc)
                dst = argv[++i];
        };
        if (a == "--printer")
            next(o.printer);
        else if (a == "--twin")
            next(o.twin);
        else if (a == "--i1")
            next(o.i1);
        else if (a == "--api-key-env") {
            std::string var;
            next(var);
            if (const char *v = std::getenv(var.c_str()))
                o.api_key = v;
        } else if (a == "--step") {
            std::string s;
            next(s);
            o.step = std::atof(s.c_str());
        } else if (a == "-h" || a == "--help") {
            usage();
            return 0;
        } else
            o.args.push_back(a);
    }
    if (o.args.empty()) {
        usage();
        return 1;
    }

    auto            http = make_default_http();
    Timeouts        to;
    to.gcode = std::chrono::seconds(300);
    MoonrakerClient printer(http, Endpoint{o.printer, o.api_key}, to);
    TwinClient      twin(http, o.twin);
    auto            machine_r = MachineNominal::load(o.i1);
    MachineNominal  machine   = machine_r.ok ? machine_r.value : MachineNominal::builtin();
    SafetyLimits    lim;
    lim.twin_step = o.step;
    SafeMotion      motion(printer, twin, machine, lim);

    const std::string cmd = o.args[0];
    auto              arg = [&](size_t i) { return i < o.args.size() ? o.args[i] : std::string(); };

    if (cmd == "info") {
        auto s = printer.server_info();
        auto p = printer.printer_info();
        if (!s.ok)
            return print_json(json{{"error", error_kind_name(s.kind)}, {"message", s.message}}, 1);
        return print_json(json{{"server", s.value}, {"printer", p.ok ? p.value : json(nullptr)}}, 0);
    }
    if (cmd == "status" || cmd == "guard") {
        auto st = motion.fresh_status();
        if (!st.ok)
            return print_json(json{{"error", error_kind_name(st.kind)}, {"message", st.message}}, 1);
        const GuardResult g = check_printer_state(st.value);
        json              j = status_json(st.value);
        j["guard"]          = {{"allowed", g.allowed}, {"problems", g.problems}};
        return print_json(j, cmd == "guard" && !g.allowed ? 2 : 0);
    }
    if (cmd == "webcams") {
        auto w = printer.webcams();
        if (!w.ok)
            return print_json(json{{"error", error_kind_name(w.kind)}, {"message", w.message}}, 1);
        json arr = json::array();
        for (const auto &c : w.value)
            arr.push_back({{"name", c.name}, {"service", c.service}, {"stream", printer.resolve_url(c.stream_url)},
                           {"snapshot", printer.resolve_url(c.snapshot_url)}, {"enabled", c.enabled}});
        return print_json(arr, 0);
    }
    if (cmd == "stream") {
        const double     seconds = std::atof(arg(1).c_str());
        std::mutex       mx;
        StatusModel      model;
        std::atomic<int> updates{0}, full{0};
        json             links = json::array();
        StatusStream     ss(
            Endpoint{o.printer, o.api_key}, model.names().subscription(),
            [&](const json &st, double t, bool is_full) {
                std::lock_guard<std::mutex> lock(mx);
                model.apply(st, t);
                ++updates;
                if (is_full)
                    ++full;
            },
            [&](LinkState s, const std::string &msg) {
                std::lock_guard<std::mutex> lock(mx);
                links.push_back(std::string(link_state_name(s)) + (msg.empty() ? "" : ": " + msg));
            });
        ss.start();
        std::this_thread::sleep_for(std::chrono::milliseconds(int(seconds * 1000)));
        ss.stop();
        std::lock_guard<std::mutex> lock(mx);
        return print_json(json{{"updates", updates.load()}, {"full", full.load()}, {"links", links}, {"status", status_json(model.status())}},
                          full > 0 ? 0 : 1);
    }
    if (cmd == "check-point") {
        const Vec3  p{std::atof(arg(1).c_str()), std::atof(arg(2).c_str()), std::atof(arg(3).c_str())};
        const int   tool = arg(4).empty() ? 3 : std::atoi(arg(4).c_str());
        SampleCheck c    = motion.check_point(p, tool);
        return print_json(json{{"point", p}, {"class", sample_class_name(c.cls)}, {"allowed", sample_allowed(c.cls)}, {"codes", c.codes},
                               {"detail", c.detail}, {"min_distance", std::isfinite(c.min_distance) ? json(c.min_distance) : json(nullptr)}},
                          sample_allowed(c.cls) ? 0 : 2);
    }
    if (cmd == "check-all") {
        AnteachData d   = load_or_defaults(arg(1), machine);
        json        out = json::array();
        bool        all = true;
        for (auto &p : d.points) {
            SampleCheck c = motion.check_point(p.target(), p.kind == PointKind::dock ? p.tool : 3);
            all           = all && sample_allowed(c.cls);
            out.push_back({{"id", p.id}, {"point", p.target()}, {"class", sample_class_name(c.cls)}, {"codes", c.codes}, {"detail", c.detail}});
        }
        return print_json(json{{"all_allowed", all}, {"points", out}}, all ? 0 : 2);
    }
    if (cmd == "plan" || cmd == "move") {
        AnteachData   d = load_or_defaults(arg(3), machine);
        AnteachPoint *p = d.find(arg(1));
        bool          ok;
        auto          goal = parse_goal(arg(2), ok);
        if (p == nullptr || !ok) {
            usage();
            return 1;
        }
        auto rep = motion.move_to_point(*p, goal, cmd == "move");
        return print_json(report_json(rep), rep.allowed ? 0 : 2);
    }
    if (cmd == "jog") {
        const Vec3 dlt{std::atof(arg(1).c_str()), std::atof(arg(2).c_str()), std::atof(arg(3).c_str())};
        auto       rep = motion.jog(dlt, arg(4) != "--check-only");
        return print_json(report_json(rep), rep.allowed ? 0 : 2);
    }
    if (cmd == "dry-run-on") {
        auto r = motion.enable_dry_run();
        return print_json(json{{"ok", r.ok}, {"message", r.message}}, r.ok ? 0 : 1);
    }
    if (cmd == "teach" || cmd == "teach-tool" || cmd == "set-nominal") {
        const std::string file = cmd == "teach" ? arg(2) : cmd == "teach-tool" ? arg(1) : arg(5);
        AnteachData       d    = load_or_defaults(file, machine);
        if (cmd == "set-nominal") {
            if (!d.set_nominal(arg(1), {std::atof(arg(2).c_str()), std::atof(arg(3).c_str()), std::atof(arg(4).c_str())}, "typed in (CLI)"))
                return print_json(json{{"error", "unknown point"}}, 1);
        } else {
            auto st = motion.fresh_status();
            if (!st.ok)
                return print_json(json{{"error", error_kind_name(st.kind)}, {"message", st.message}}, 1);
            const Vec3 pos{st.value.pos(0), st.value.pos(1), st.value.pos(2)};
            if (cmd == "teach") {
                if (!d.teach(arg(1), pos, st.value.tool, now_iso8601()))
                    return print_json(json{{"error", "unknown point"}}, 1);
            } else
                d.teach_tool(st.value.tool, pos, now_iso8601());
        }
        d.printer = o.printer;
        d.safety  = lim.to_json();
        auto sv   = d.save(file);
        return print_json(json{{"ok", sv.ok}, {"message", sv.message}, {"taught", d.taught_count()}}, sv.ok ? 0 : 1);
    }
    if (cmd == "save-vars") {
        AnteachData d = load_or_defaults(arg(1), machine);
        auto        r = motion.send_save_variables(d);
        return print_json(json{{"ok", r.ok}, {"message", r.message}, {"variables", d.save_variables().size()}}, r.ok ? 0 : 2);
    }
    if (cmd == "print-start" || cmd == "pause" || cmd == "resume" || cmd == "cancel") {
        Result<Empty> r = cmd == "print-start" ? printer.print_start(arg(1)) :
                          cmd == "pause"       ? printer.print_pause() :
                          cmd == "resume"      ? printer.print_resume() :
                                                 printer.print_cancel();
        return print_json(json{{"ok", r.ok}, {"kind", error_kind_name(r.kind)}, {"message", r.message}}, r.ok ? 0 : 1);
    }
    if (cmd == "anteach-demo") {
        // The assistant's sequence without the GUI: every move twin-checked, dry run, then saved.
        const std::string file  = arg(1);
        const int         docks = arg(2).empty() ? 8 : std::atoi(arg(2).c_str());
        AnteachData       d     = AnteachData::defaults(machine);
        d.printer               = o.printer;
        d.safety                = lim.to_json();
        json log                = json::array();
        bool ok                 = true;
        auto step = [&](const std::string &what, const SafeMotion::Report &r) {
            log.push_back({{"step", what}, {"allowed", r.allowed}, {"sent", r.sent}, {"samples", r.samples.size()}, {"problems", r.problems}});
            ok = ok && r.allowed && (r.sent || r.script.empty());
            return r.allowed;
        };
        auto teach_here = [&](const std::string &id) {
            auto st = motion.fresh_status();
            if (!st.ok) {
                ok = false;
                return;
            }
            const Vec3 pos{st.value.pos(0), st.value.pos(1), st.value.pos(2)};
            d.teach(id, pos, st.value.tool, now_iso8601());
            SampleCheck c       = motion.check_point(pos, st.value.tool);
            AnteachPoint *p     = d.find(id);
            p->twin.checked     = true;
            p->twin.allowed     = sample_allowed(c.cls);
            p->twin.twin_ok     = c.cls == SampleClass::ok;
            p->twin.codes       = c.codes;
            p->twin.min_distance = c.min_distance;
            p->twin.at          = now_iso8601();
            log.push_back({{"step", "teach " + id}, {"position", pos}, {"twin", sample_class_name(c.cls)}});
        };
        auto r0 = motion.enable_dry_run();
        log.push_back({{"step", "dry-run-on"}, {"ok", r0.ok}});
        std::vector<std::string> ids;
        for (int t = 0; t < std::min(8, std::max(0, docks)); ++t)
            ids.push_back("dock_t" + std::to_string(t));
        for (const char *id : {"purge", "wiper_start", "wiper_end", "cal_ref", "prime_in", "bin_check", "brush_start", "brush_end"})
            ids.push_back(id);
        for (const auto &id : ids) {
            AnteachPoint *p = d.find(id);
            if (!step("approach " + id, motion.move_to_point(*p, SafeMotion::Goal::approach, true)))
                break;
            if (!step("seat " + id, motion.move_to_point(*p, SafeMotion::Goal::seat, true)))
                break;
            if (!step("jog +0.1 x", motion.jog({0.1, 0.0, 0.0}, true)))
                break;
            teach_here(id);
            if (id == "cal_ref") {
                auto st = motion.fresh_status();
                if (st.ok) {
                    d.reference_tool = st.value.tool >= 0 ? st.value.tool : 0;
                    d.teach_tool(st.value.tool, {st.value.pos(0), st.value.pos(1), st.value.pos(2)}, now_iso8601());
                }
            }
            if (!step("retract " + id, motion.move_to_point(*d.find(id), SafeMotion::Goal::retract, true)))
                break;
        }
        auto sv   = d.save(file);
        auto vars = motion.send_save_variables(d);
        log.push_back({{"step", "save"}, {"file", file}, {"ok", sv.ok}, {"save_variables", vars.ok}, {"message", vars.message}});
        ok = ok && sv.ok && vars.ok;
        return print_json(json{{"ok", ok}, {"taught", d.taught_count()}, {"log", log}}, ok ? 0 : 2);
    }
    usage();
    return 1;
}
