// D5XSlicer (D5X-TC) - unit tests of the printer hub core (AP2). No printer, no twin needed:
// a fake transport answers like Moonraker and the twin; local sockets test offline/timeout.
// Run: ctest -R "^d5x_" or d5x_printer_hub_test.exe
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
#include "d5x/printer_hub/Station.hpp"
#include "d5x/printer_hub/Anteach.hpp"
#include "d5x/printer_hub/HttpTransport.hpp"
#include "d5x/printer_hub/MoonrakerClient.hpp"
#include "d5x/printer_hub/SafeMotion.hpp"
#include "d5x/printer_hub/StatusStream.hpp"
#include "d5x/printer_hub/TwinClient.hpp"

#include <sstream>
#include <boost/asio.hpp>
#include <boost/filesystem.hpp>

#include <atomic>
#include <chrono>
#include <cstdio>
#include <functional>
#include <map>
#include <thread>

using namespace Slic3r::D5X::hub;
using nlohmann::json;

static int g_pass = 0, g_fail = 0;
#define CHECK(cond)                                                                \
    do {                                                                           \
        if (cond)                                                                  \
            ++g_pass;                                                              \
        else {                                                                     \
            ++g_fail;                                                              \
            std::printf("FAIL %s:%d: %s\n", __FILE__, __LINE__, #cond);            \
        }                                                                          \
    } while (0)
#define CHECK_NEAR(a, b, tol) CHECK(std::abs(double(a) - double(b)) <= (tol))

// ------------------------------------------------------------------------------------------------
// Fake transport: a printer (Moonraker) and the twin service in memory.
struct FakeWorld : IHttp
{
    json status;                 // printer status objects
    std::vector<std::string> scripts;
    std::vector<HttpRequest> requests;
    // twin: returns this verdict for every point (or the function, if set)
    std::function<json(const Vec3 &)> twin = [](const Vec3 &) { return json{{"ok", true}, {"reasons", json::array()}, {"metrics", json::object()}}; };
    bool twin_down = false;
    bool move_on_query = false; // simulate a printer that moves between two queries
    int  queries = 0;

    FakeWorld()
    {
        status = json{{"webhooks", {{"state", "ready"}, {"state_message", "Printer is ready"}}},
                      {"print_stats", {{"state", "standby"}, {"filename", ""}}},
                      {"toolhead", {{"position", {0.0, 0.0, 50.0, 0.0, 0.0, 0.0, 0.0, 0.0}}, {"homed_axes", "xyz"},
                                    {"max_velocity", 300.0}, {"max_accel", 3000.0}, {"extruder", "extruder3"}}},
                      {"heater_bed", {{"temperature", 24.0}, {"target", 0.0}}},
                      {"heater_generic chamber", {{"temperature", 23.0}, {"target", 0.0}}},
                      {"extruder3", {{"temperature", 25.0}, {"target", 0.0}}},
                      {"d5x_kinematics", {{"tool", 3}, {"dry_run", true}, {"tilt_mode", false}, {"homed", true}, {"chamber_temp_max", 55.0}}}};
    }

    Result<HttpResponse> perform(const HttpRequest &r) override
    {
        requests.push_back(r);
        auto ok = [](json j) { return Result<HttpResponse>::success(HttpResponse{200, j.dump()}); };
        const std::string path = r.url.substr(r.url.find('/', r.url.find("://") + 3));
        if (r.url.find(":8765") != std::string::npos) {
            if (twin_down)
                return Result<HttpResponse>::failure(ErrorKind::offline, "twin offline");
            if (path == "/health")
                return ok(json{{"ok", true}, {"version", "fake"}});
            if (path == "/reachable") {
                json b = json::parse(r.body);
                Vec3 p{b["point_bed"][0].get<double>(), b["point_bed"][1].get<double>(), b["point_bed"][2].get<double>()};
                return ok(twin(p));
            }
            return Result<HttpResponse>::failure(ErrorKind::http, "404", 404);
        }
        if (path == "/server/info")
            return ok(json{{"result", {{"klippy_state", "ready"}}}});
        if (path == "/printer/objects/query") {
            ++queries;
            if (move_on_query && queries == 2)
                status["toolhead"]["position"][0] = 1.0;
            json b   = json::parse(r.body);
            json out = json::object();
            for (auto it = b["objects"].begin(); it != b["objects"].end(); ++it)
                if (status.contains(it.key()))
                    out[it.key()] = status[it.key()];
            return ok(json{{"result", {{"eventtime", 12.5}, {"status", out}}}});
        }
        if (path == "/printer/gcode/script") {
            scripts.push_back(json::parse(r.body)["script"].get<std::string>());
            return ok(json{{"result", "ok"}});
        }
        if (path == "/server/webcams/list")
            return ok(json{{"result",
                            {{"webcams",
                              {{{"name", "K1"}, {"location", "back"}, {"service", "mjpegstreamer"}, {"enabled", true},
                                {"stream_url", "/webcam/?action=stream"}, {"snapshot_url", "/webcam/?action=snapshot"}},
                               {{"name", "K2"}, {"service", "webrtc-camerastreamer"}, {"stream_url", "http://10.0.0.9/webcam2/"},
                                {"rotation", 90}}}}}}});
        if (path == "/broken")
            return Result<HttpResponse>::success(HttpResponse{200, "<html>not json</html>"});
        if (path == "/printer/print/start")
            return ok(json{{"result", "ok"}});
        return Result<HttpResponse>::failure(ErrorKind::http, "HTTP 404: Not Found", 404);
    }
};

static json twin_fail(std::vector<std::pair<std::string, std::string>> reasons, json pairs = json::array())
{
    json r = json::array();
    for (auto &p : reasons)
        r.push_back({{"code", p.first}, {"text", p.first}, {"detail", p.second}});
    return json{{"ok", false}, {"reasons", r}, {"metrics", {{"collision_pairs", pairs}, {"min_distance", 0.0}}}};
}

// ------------------------------------------------------------------------------------------------
static void test_urls()
{
    Url         u;
    std::string e;
    CHECK(parse_url("http://192.168.178.60:7125/printer/info?x=1", u, e));
    CHECK(u.host == "192.168.178.60" && u.port == "7125" && u.target == "/printer/info?x=1");
    CHECK(parse_url("d5x.local", u, e) && u.scheme == "http" && u.port == "80" && u.target == "/");
    CHECK(parse_url("http://[::1]:8765", u, e) && u.host == "::1" && u.port == "8765");
    CHECK(!parse_url("http://user@host", u, e));
    CHECK(!parse_url("http://host:abc", u, e));
    CHECK(!parse_url("   ", u, e));
    CHECK(url_origin("http://h:1/a/b") == "http://h:1");
    CHECK(join_url("http://h:1/", "/x") == "http://h:1/x");
    CHECK(join_url("http://h:1", "x") == "http://h:1/x");
    CHECK(url_encode("a b/ä") == "a%20b%2F%C3%A4");
    CHECK(StatusStream::websocket_url("http://h:7125") == "ws://h:7125/websocket");
    CHECK(StatusStream::websocket_url("10.0.0.5") == "ws://10.0.0.5:80/websocket");
    CHECK(error_message_from_body(R"({"error":{"code":400,"message":"File not found"}})") == "File not found");
}

static void test_status_model()
{
    StatusModel m;
    auto        subs = m.names().subscription();
    CHECK(std::find(subs.begin(), subs.end(), "d5x_kinematics") != subs.end());
    CHECK(std::find(subs.begin(), subs.end(), "extruder7") != subs.end());
    CHECK(std::find(subs.begin(), subs.end(), "heater_generic chamber") != subs.end());
    CHECK(subs.size() == 18);

    FakeWorld w;
    m.apply(w.status, 3.0);
    const PrinterStatus &s = m.status();
    CHECK(s.klippy_ready());
    CHECK(s.print_state == "standby" && !s.is_printing());
    CHECK(s.bed_inner.present && s.bed_inner.temperature == 24.0);
    CHECK(!s.bed_outer.present);
    CHECK(s.chamber.present && s.tools[3].present && !s.tools[0].present);
    CHECK(s.position.size() == 8 && s.pos(2) == 50.0 && std::isnan(s.pos(9)));
    CHECK(s.homed_xyz());
    CHECK(s.has_d5x && s.tool == 3 && s.dry_run_known && s.dry_run && !s.tilt_mode);
    CHECK(s.max_heater_target() == 0.0);
    CHECK(s.max_velocity == 300.0 && s.max_accel == 3000.0);
    CHECK(s.eventtime == 3.0);
    // partial update (notify_status_update sends only changes)
    m.apply(json{{"heater_bed", {{"target", 60.0}}}, {"print_stats", {{"state", "printing"}, {"filename", "a.gcode"}}},
                 {"virtual_sdcard", {{"progress", 0.25}}}});
    CHECK(m.status().bed_inner.temperature == 24.0 && m.status().bed_inner.target == 60.0);
    CHECK(m.status().max_heater_target() == 60.0);
    CHECK(m.status().is_printing() && m.status().filename == "a.gcode");
    CHECK_NEAR(m.status().progress, 0.25, 1e-12);
    m.set_klippy_state("shutdown", "emergency stop");
    CHECK(m.status().klippy_state == "shutdown" && !m.status().klippy_ready());
    m.apply(json{{"webhooks", {{"state", "ready"}}}});
    CHECK(m.status().klippy_ready());
    m.clear();
    CHECK(m.status().klippy_state.empty() && m.status().position.empty());
}

static void test_moonraker_client()
{
    auto            w = std::make_shared<FakeWorld>();
    MoonrakerClient c(w, Endpoint{"http://printer:7125/", "secret-key"});
    CHECK(c.endpoint().base_url == "http://printer:7125");
    auto info = c.server_info();
    CHECK(info.ok && info.value["klippy_state"] == "ready");
    CHECK(!w->requests.empty() && w->requests.back().headers.size() == 1 && w->requests.back().headers[0].first == "X-Api-Key");
    auto q = c.query({"toolhead", "nothing"});
    CHECK(q.ok && q.value["status"].contains("toolhead") && !q.value["status"].contains("nothing"));
    CHECK(json::parse(w->requests.back().body)["objects"].contains("nothing"));
    CHECK(c.gcode("M400").ok && w->scripts.back() == "M400");
    auto cams = c.webcams();
    CHECK(cams.ok && cams.value.size() == 2 && cams.value[0].name == "K1" && cams.value[1].rotation == 90);
    CHECK(c.resolve_url(cams.value[0].stream_url) == "http://printer:7125/webcam/?action=stream");
    CHECK(c.resolve_url(cams.value[1].stream_url) == "http://10.0.0.9/webcam2/");
    auto bad = MoonrakerClient(w, Endpoint{"http://printer:7125", ""}).print_pause();
    CHECK(!bad.ok && bad.kind == ErrorKind::http && bad.http_status == 404);
    MoonrakerClient none(w, Endpoint{"", ""});
    CHECK(!none.server_info().ok && none.server_info().kind == ErrorKind::bad_url);
    CHECK(MoonrakerClient(w, Endpoint{"printer", ""}).endpoint().base_url == "http://printer");
    CHECK(c.print_start("a.gcode").ok && json::parse(w->requests.back().body)["filename"] == "a.gcode");
}

static void test_guard()
{
    FakeWorld   w;
    StatusModel m;
    m.apply(w.status);
    CHECK(check_printer_state(m.status()).allowed);
    auto with = [&](json patch) {
        StatusModel mm;
        mm.apply(w.status);
        mm.apply(patch);
        return check_printer_state(mm.status());
    };
    auto has = [](const GuardResult &g, const char *key) {
        for (const auto &p : g.problems)
            if (p.rfind(key, 0) == 0)
                return true;
        return false;
    };
    CHECK(has(with(json{{"d5x_kinematics", {{"dry_run", false}}}}), "dry_run"));
    CHECK(has(with(json{{"heater_generic chamber", {{"target", 40.0}}}}), "heaters"));
    CHECK(has(with(json{{"extruder3", {{"target", 200.0}}}}), "heaters"));
    CHECK(has(with(json{{"toolhead", {{"homed_axes", ""}}}, {"d5x_kinematics", {{"homed", false}}}}), "homed"));
    CHECK(has(with(json{{"print_stats", {{"state", "paused"}}}}), "printing"));
    CHECK(has(with(json{{"webhooks", {{"state", "shutdown"}}}}), "klippy"));
    CHECK(has(with(json{{"d5x_kinematics", {{"tilt_mode", true}}}}), "tilt"));
    CHECK(has(with(json{{"toolhead", {{"position", {0, 0, 50, 0, 5.0, 0, 0, 0}}}}}), "park"));
    CHECK(has(with(json{{"toolhead", {{"position", {0, 0, 50, 0, 0, 0, 12.0, 30}}}}}), "park"));
    StatusModel no_d5x;
    json        st = w.status;
    st.erase("d5x_kinematics");
    no_d5x.apply(st);
    CHECK(has(check_printer_state(no_d5x.status()), "d5x"));
}

static void test_machine_and_data()
{
    auto loaded = MachineNominal::load(D5X_I1_PATH);
    CHECK(loaded.ok);
    const MachineNominal m = loaded.ok ? loaded.value : MachineNominal::builtin();
    const MachineNominal b = MachineNominal::builtin();
    for (int t = 0; t < 8; ++t)
        CHECK(norm(m.docks[t].tip - b.docks[t].tip) < 1e-9);
    CHECK(m.dock_safe_dx == 125.0 && m.build_radius == 210.0);
    CHECK(!MachineNominal::from_json(json{{"schema_version", "1"}}).ok);
    CHECK(!MachineNominal::load("Z:/does/not/exist.json").ok);

    AnteachData d = AnteachData::defaults(m);
    CHECK(d.points.size() == 16);
    CHECK(d.find("dock_t7") != nullptr && d.find("dock_t7")->nominal[0] == 175.0);
    CHECK(d.find("purge") && d.find("wiper_start") && d.find("wiper_end") && d.find("cal_ref"));
    CHECK(d.save_variables().empty());
    CHECK(d.teach("dock_t3", {-24.62, -311.41, 520.30}, 3, "2026-12-02T23:00:00"));
    CHECK(!d.teach("nope", {0, 0, 0}, 3, "x"));
    CHECK(d.find("dock_t3")->taught && std::abs(d.find("dock_t3")->deviation()[0] - 0.38) < 1e-9);
    CHECK(d.set_nominal("purge", {-20, -245, 25}, "typed in"));
    CHECK(!d.find("purge")->nominal_assumed);
    d.teach("purge", {-20.1, -245.0, 25.2}, 3, "t");
    d.teach_tool(0, {0.0, 0.0, 10.0}, "t");
    d.teach_tool(5, {0.4, -0.2, 10.3}, "t");
    CHECK(!d.tool_offset(1).has_value());
    auto off = d.tool_offset(5);
    CHECK(off.has_value() && std::abs((*off)[0] - 0.4) < 1e-9 && std::abs((*off)[2] - 0.3) < 1e-9);
    auto sv = d.save_variables();
    std::map<std::string, double> svm(sv.begin(), sv.end());
    CHECK(svm.count("d5x_dock_t3_x") && svm["d5x_dock_t3_x"] == -24.62);
    CHECK(svm.count("d5x_prime_z") && svm["d5x_prime_z"] == 25.2);
    CHECK(svm.count("d5x_tool_offset_t5_y") && svm["d5x_tool_offset_t5_y"] == -0.2);
    CHECK(svm.count("d5x_tool_offset_t0_x") && svm["d5x_tool_offset_t0_x"] == 0.0);
    CHECK(!svm.count("d5x_dock_t0_x"));
    const std::string script = d.save_variables_script();
    CHECK(script.find("SAVE_VARIABLE VARIABLE=d5x_dock_t3_y VALUE=-311.410\n") != std::string::npos);
    CHECK(save_script_allowed(script));
    CHECK(!save_script_allowed(script + "G1 X0\n"));
    CHECK(!save_script_allowed("SAVE_VARIABLE VARIABLE=Bad-Name VALUE=1\n"));
    CHECK(!save_script_allowed(""));

    // JSON round trip, file round trip
    json j = d.to_json();
    CHECK(j["schema"] == "d5x_anteach" && j["points"].size() == 16 && j["tool_offsets"].size() == 8);
    auto back = AnteachData::from_json(j);
    CHECK(back.ok && back.value.find("dock_t3")->taught && back.value.find("dock_t3")->position[2] == 520.3);
    CHECK(back.value.save_variables() == d.save_variables());
    CHECK(!AnteachData::from_json(json{{"schema", "other"}}).ok);
    const std::string path = (boost::filesystem::temp_directory_path() / boost::filesystem::unique_path("d5x_anteach_%%%%%%.json")).string();
    CHECK(d.save(path).ok);
    CHECK(d.save(path).ok); // overwrite
    auto file = AnteachData::load(path);
    CHECK(file.ok && file.value.taught_count() == 2);
    boost::filesystem::remove(path);
}

static void test_planning()
{
    const MachineNominal m = MachineNominal::builtin();
    SafetyLimits         lim;
    AnteachData          d  = AnteachData::defaults(m);
    const AnteachPoint  &t3 = *d.find("dock_t3");
    const Vec3           a3 = dock_approach_point(t3.nominal, m);
    CHECK_NEAR(std::hypot(t3.nominal[0], t3.nominal[1]) - std::hypot(a3[0], a3[1]), 125.0, 1e-9);
    CHECK(a3[2] == 520.0);
    CHECK(in_dock_zone(t3.nominal, 3, m, lim) && !in_dock_zone(t3.nominal, 2, m, lim) && !in_dock_zone(a3, 3, m, lim));
    CHECK(dock_zone_of({-28.22, -326.5, 543.3}, m, lim) == 3); // twin contact point of dock T3
    CHECK(dock_zone_of({0, 0, 100}, m, lim) == -1);

    MovePlan p = plan_approach(t3, {0, 0, 50}, m, lim);
    CHECK(p.error.empty() && p.segments.size() == 2);
    CHECK(norm(p.end() - a3) < 1e-9 && p.segments[0].role == SegmentRole::travel && p.segments[1].role == SegmentRole::approach);
    CHECK(p.segments[0].to[2] == 520.0 && p.segments[0].to[0] == 0.0);
    CHECK(!plan_approach(t3, t3.nominal, m, lim).error.empty()); // inside the dock zone: retract first
    CHECK(plan_approach(t3, a3, m, lim).segments.empty());       // already there
    CHECK(!plan_seat(t3, {0, 0, 50}, m, lim).error.empty());
    MovePlan s = plan_seat(t3, a3, m, lim);
    CHECK(s.error.empty() && s.segments.size() == 1 && s.segments[0].role == SegmentRole::seat && s.segments[0].dock_tool == 3 &&
          s.segments[0].speed == lim.approach_speed);
    MovePlan r = plan_retract(t3, t3.nominal, m, lim);
    CHECK(r.error.empty() && norm(r.end() - a3) < 1e-9 && r.segments[0].dock_tool == 3);
    CHECK(!plan_retract(t3, {0, 0, 50}, m, lim).error.empty());

    const AnteachPoint &purge = *d.find("purge");
    MovePlan            pp    = plan_approach(purge, {0, 0, 150}, m, lim);
    CHECK(pp.error.empty() && pp.segments.size() == 2); // already high enough: over, then down to the lift height
    CHECK(norm(pp.end() - (purge.nominal + Vec3{0, 0, lim.lift})) < 1e-9);
    MovePlan ps = plan_seat(purge, pp.end(), m, lim);
    CHECK(ps.error.empty() && norm(ps.end() - purge.nominal) < 1e-9);
    CHECK(!plan_seat(purge, {5, -240, 50}, m, lim).error.empty());
    MovePlan pr = plan_retract(purge, purge.nominal, m, lim);
    CHECK(pr.error.empty() && pr.end()[2] == purge.nominal[2] + lim.lift);

    CHECK(!plan_jog({0, 0, 50}, {11, 0, 0}, m, lim).error.empty());
    MovePlan j = plan_jog({0, 0, 50}, {0, 0.1, -10}, m, lim);
    CHECK(j.error.empty() && j.segments[0].dock_tool == -1 && j.segments[0].speed == lim.jog_speed);
    CHECK(plan_jog(t3.nominal, {0.1, 0, 0}, m, lim).segments[0].dock_tool == 3);

    auto samples = plan_samples(p, lim);
    CHECK(samples.front().second == (Vec3{0, 0, 50}));
    CHECK(norm(samples.back().second - a3) < 1e-9);
    for (size_t i = 1; i < samples.size(); ++i)
        CHECK(norm(samples[i].second - samples[i - 1].second) <= lim.twin_step + 1e-9);
    CHECK(samples.size() == 1 + 47 + 19); // 470 mm up, 187.5 mm to the approach point (10 mm steps)
}

static void test_classify()
{
    const MachineNominal m = MachineNominal::builtin();
    SafetyLimits         lim;
    Segment              travel;
    Segment              seat;
    seat.role      = SegmentRole::seat;
    seat.dock_tool = 3;
    TwinVerdict ok = TwinClient::parse_reachable(json{{"ok", true}, {"reasons", json::array()}});
    CHECK(classify(ok, travel, m, lim) == SampleClass::ok);
    TwinVerdict bv = TwinClient::parse_reachable(twin_fail({{"build_volume", "r=240"}}));
    CHECK(classify(bv, travel, m, lim) == SampleClass::outside_volume);
    json dock_pairs = json::array({{{"a", "head"}, {"b", "static"}, {"kind", "collision"}, {"point", {-28.22, -326.5, 543.3}}},
                                   {{"a", "nozzle"}, {"b", "static"}, {"kind", "collision"}, {"point", {-25.2, -311.8, 520.0}}}});
    TwinVerdict dock = TwinClient::parse_reachable(twin_fail({{"build_volume", ""}, {"collision", "head / static"}}, dock_pairs));
    CHECK(dock.contacts.size() == 2 && dock.contacts[0].has_point);
    CHECK(classify(dock, seat, m, lim) == SampleClass::dock_contact);
    CHECK(classify(dock, travel, m, lim) == SampleClass::blocked); // never on travel
    Segment seat_other = seat;
    seat_other.dock_tool = 4; // contacts belong to dock T3, not T4
    CHECK(classify(dock, seat_other, m, lim) == SampleClass::blocked);
    json        arm = json::array({{{"a", "arm_A1"}, {"b", "static"}, {"kind", "collision"}, {"point", {-25, -320, 540}}}});
    TwinVerdict armv = TwinClient::parse_reachable(twin_fail({{"collision", "arm_A1 / static"}}, arm));
    CHECK(classify(armv, seat, m, lim) == SampleClass::blocked);
    json        far_pairs = json::array({{{"a", "head"}, {"b", "static"}, {"kind", "collision"}, {"point", {100, -320, 540}}}});
    CHECK(classify(TwinClient::parse_reachable(twin_fail({{"collision", ""}}, far_pairs)), seat, m, lim) == SampleClass::blocked);
    CHECK(classify(TwinClient::parse_reachable(twin_fail({{"collision", ""}, {"joint_effector", "A1"}}, dock_pairs)), seat, m, lim) ==
          SampleClass::blocked);
    CHECK(classify(TwinClient::parse_reachable(twin_fail({{"arm_reach", ""}})), travel, m, lim) == SampleClass::blocked);
    CHECK(classify(TwinClient::parse_reachable(twin_fail({{"collision", ""}})), seat, m, lim) == SampleClass::blocked); // no points
    TwinVerdict down;
    down.error = "offline";
    CHECK(classify(down, travel, m, lim) == SampleClass::twin_unavailable);
    CHECK(!sample_allowed(SampleClass::blocked) && !sample_allowed(SampleClass::twin_unavailable) && sample_allowed(SampleClass::dock_contact));
}

static void test_scripts()
{
    const MachineNominal m = MachineNominal::builtin();
    SafetyLimits         lim;
    AnteachData          d = AnteachData::defaults(m);
    MovePlan             p = plan_approach(*d.find("dock_t3"), {0, 0, 50}, m, lim);
    const std::string    s = build_motion_script(p, lim, 300, 3000);
    CHECK(s == "SET_VELOCITY_LIMIT VELOCITY=20.0 ACCEL=200\nG90\nG1 X0.000 Y0.000 Z520.000 F1200\n"
               "G1 X-15.000 Y-186.901 Z520.000 F1200\nM400\nSET_VELOCITY_LIMIT VELOCITY=300.0 ACCEL=3000\n");
    std::string why;
    CHECK(script_allowed(s, lim, &why));
    CHECK(script_allowed(build_motion_script(p, lim, std::nan(""), 3000), lim)); // no restore if unknown
    CHECK(!script_allowed("SET_VELOCITY_LIMIT VELOCITY=20.0 ACCEL=200\nG90\nG1 X0 Y0 Z10 E1 F600\nM400\n", lim));
    CHECK(!script_allowed("SET_VELOCITY_LIMIT VELOCITY=20.0 ACCEL=200\nG90\nG1 X0 Y0 Z10 F6000\nM400\n", lim));
    CHECK(!script_allowed("SET_VELOCITY_LIMIT VELOCITY=50.0 ACCEL=200\nG90\nG1 X0 Y0 Z10 F600\nM400\n", lim));
    CHECK(!script_allowed("G90\nG1 X0 Y0 Z10 F600\nM400\n", lim));
    CHECK(!script_allowed("SET_VELOCITY_LIMIT VELOCITY=20.0 ACCEL=200\nG90\nG1 X0 Y0 Z10 F600\n", lim));
    CHECK(!script_allowed("SET_VELOCITY_LIMIT VELOCITY=20.0 ACCEL=200\nG28\nG1 X0 Y0 Z10 F600\nM400\n", lim));
    CHECK(!script_allowed("SET_VELOCITY_LIMIT VELOCITY=20.0 ACCEL=200\nG90\nT0\nM400\n", lim));
    CHECK(!script_allowed("SET_VELOCITY_LIMIT VELOCITY=20.0 ACCEL=200\nM104 S200\nG1 X0 Y0 Z10 F600\nM400\n", lim));
    CHECK(!script_allowed("SET_VELOCITY_LIMIT VELOCITY=20.0 ACCEL=200\nG1 X0 Y0 Z10 A5 F600\nM400\n", lim));
    CHECK(!script_allowed("SET_VELOCITY_LIMIT VELOCITY=20.0 ACCEL=200\nG1 X0 Y0 Z10 F600\nM400\nSET_VELOCITY_LIMIT VELOCITY=300 ACCEL=3000\nG1 X1 Y0 Z10 F600\n", lim));
    CHECK(!script_allowed("SET_VELOCITY_LIMIT VELOCITY=20.0 ACCEL=200\nD5X_DRY_RUN ENABLE=0\nG1 X0 Y0 Z10 F600\nM400\n", lim));
    CHECK(!script_allowed("SET_VELOCITY_LIMIT VELOCITY=20.0 ACCEL=200\nG90\nM400\n", lim)); // no move
}

static void test_safe_motion()
{
    const MachineNominal m = MachineNominal::builtin();
    AnteachData          d = AnteachData::defaults(m);
    {
        auto            w = std::make_shared<FakeWorld>();
        MoonrakerClient printer(w, Endpoint{"http://printer:7125", ""});
        TwinClient      twin(w, "http://127.0.0.1:8765");
        SafeMotion      sm(printer, twin, m);
        int             last_total = 0;
        auto rep = sm.move_to_point(*d.find("dock_t3"), SafeMotion::Goal::approach, true, [&](int, int total) { last_total = total; });
        CHECK(rep.allowed && rep.sent && rep.problems.empty());
        CHECK(w->scripts.size() == 1 && w->scripts[0].find("G1 X-15.000 Y-186.901 Z520.000 F1200") != std::string::npos);
        CHECK(last_total == 1 + 47 + 19 && rep.samples.size() == size_t(last_total) && rep.twin_tool == 3);
        // check only: nothing sent
        auto chk = sm.jog({0, 0, -5}, false);
        CHECK(chk.allowed && !chk.sent && w->scripts.size() == 1);
        CHECK(sm.enable_dry_run().ok && w->scripts.back() == "D5X_DRY_RUN ENABLE=1");
        d.teach("dock_t3", {-25, -311.5, 520}, 3, "t");
        CHECK(sm.send_save_variables(d).ok && w->scripts.back().rfind("SAVE_VARIABLE VARIABLE=d5x_dock_t3_x VALUE=-25.000", 0) == 0);
        auto pc = sm.check_point({0, 0, 100}, 3);
        CHECK(pc.cls == SampleClass::ok);
    }
    {   // dry run off -> refused, nothing sent, twin not even asked
        auto w = std::make_shared<FakeWorld>();
        w->status["d5x_kinematics"]["dry_run"] = false;
        MoonrakerClient printer(w, Endpoint{"http://printer:7125", ""});
        TwinClient      twin(w, "http://127.0.0.1:8765");
        SafeMotion      sm(printer, twin, m);
        auto            rep = sm.jog({1, 0, 0}, true);
        CHECK(!rep.allowed && !rep.sent && w->scripts.empty() && rep.samples.empty());
        CHECK(!rep.problems.empty() && rep.problems[0].rfind("dry_run", 0) == 0);
    }
    {   // the twin reports a collision half way -> nothing sent
        auto w  = std::make_shared<FakeWorld>();
        w->twin = [](const Vec3 &p) {
            return p[2] > 300 ? twin_fail({{"collision", "arm_B2 / static"}}, json::array({{{"a", "arm_B2"}, {"b", "static"}, {"point", {0, 0, 0}}}}))
                              : json{{"ok", true}, {"reasons", json::array()}};
        };
        MoonrakerClient printer(w, Endpoint{"http://printer:7125", ""});
        TwinClient      twin(w, "http://127.0.0.1:8765");
        SafeMotion      sm(printer, twin, m);
        auto            rep = sm.move_to_point(*d.find("dock_t0"), SafeMotion::Goal::approach, true);
        CHECK(!rep.allowed && !rep.sent && w->scripts.empty());
        CHECK(!rep.problems.empty() && rep.problems[0].find("blocked") != std::string::npos);
    }
    {   // twin service down -> nothing sent
        auto w       = std::make_shared<FakeWorld>();
        w->twin_down = true;
        MoonrakerClient printer(w, Endpoint{"http://printer:7125", ""});
        TwinClient      twin(w, "http://127.0.0.1:8765");
        SafeMotion      sm(printer, twin, m);
        auto            rep = sm.jog({0, 0, 1}, true);
        CHECK(!rep.sent && w->scripts.empty() && rep.problems[0].find("twin_unavailable") != std::string::npos);
    }
    {   // the printer moves between check and send -> not sent
        auto w           = std::make_shared<FakeWorld>();
        w->move_on_query = true;
        MoonrakerClient printer(w, Endpoint{"http://printer:7125", ""});
        TwinClient      twin(w, "http://127.0.0.1:8765");
        SafeMotion      sm(printer, twin, m);
        auto            rep = sm.jog({0, 0, 1}, true);
        CHECK(!rep.sent && w->scripts.empty() && rep.problems[0].rfind("position", 0) == 0);
    }
    {   // printing -> save variables refused
        auto w = std::make_shared<FakeWorld>();
        w->status["print_stats"]["state"] = "printing";
        MoonrakerClient printer(w, Endpoint{"http://printer:7125", ""});
        TwinClient      twin(w, "http://127.0.0.1:8765");
        SafeMotion      sm(printer, twin, m);
        CHECK(!sm.send_save_variables(d).ok && w->scripts.empty());
    }
}

// --- real sockets: offline, timeout, HTTP error --------------------------------------------------
static void test_network_errors()
{
    namespace asio = boost::asio;
    using tcp      = asio::ip::tcp;
    BeastHttp http;

    // A port nobody listens on (bind, read the port, close) -> offline
    unsigned short closed_port = 0;
    {
        asio::io_context ioc;
        tcp::acceptor    a(ioc, tcp::endpoint(asio::ip::address_v4::loopback(), 0));
        closed_port = a.local_endpoint().port();
    }
    HttpRequest r;
    r.url             = "http://127.0.0.1:" + std::to_string(closed_port) + "/server/info";
    r.connect_timeout = std::chrono::milliseconds(1500);
    r.timeout         = std::chrono::milliseconds(1500);
    auto t0           = std::chrono::steady_clock::now();
    auto off          = http.perform(r);
    CHECK(!off.ok && off.kind == ErrorKind::offline);
    CHECK(std::chrono::steady_clock::now() - t0 < std::chrono::seconds(5));

    // A server that accepts and never answers -> timeout
    asio::io_context ioc;
    tcp::acceptor    acc(ioc, tcp::endpoint(asio::ip::address_v4::loopback(), 0));
    const auto       port = acc.local_endpoint().port();
    std::atomic<int> mode{0}; // 0 = silent, 1 = answer 404 JSON
    std::thread      srv([&] {
        for (int i = 0; i < 2; ++i) {
            tcp::socket s(ioc);
            boost::system::error_code ec;
            acc.accept(s, ec);
            if (ec)
                return;
            if (mode == 0) {
                std::this_thread::sleep_for(std::chrono::milliseconds(2500));
            } else {
                char buf[4096];
                s.read_some(asio::buffer(buf), ec);
                const std::string body = R"({"error":{"code":404,"message":"Object not found"}})";
                const std::string resp = "HTTP/1.1 404 Not Found\r\nContent-Type: application/json\r\nContent-Length: " +
                                         std::to_string(body.size()) + "\r\nConnection: close\r\n\r\n" + body;
                asio::write(s, asio::buffer(resp), ec);
            }
        }
    });
    r.url     = "http://127.0.0.1:" + std::to_string(port) + "/server/info";
    r.timeout = std::chrono::milliseconds(800);
    t0        = std::chrono::steady_clock::now();
    auto to   = http.perform(r);
    CHECK(!to.ok && to.kind == ErrorKind::timeout);
    CHECK(std::chrono::steady_clock::now() - t0 < std::chrono::seconds(4));
    std::this_thread::sleep_for(std::chrono::milliseconds(2000)); // let the silent connection end
    mode      = 1;
    r.timeout = std::chrono::milliseconds(3000);
    auto nf   = http.perform(r);
    CHECK(!nf.ok && nf.kind == ErrorKind::http && nf.http_status == 404 && nf.message.find("Object not found") != std::string::npos);
    srv.join();

    // Moonraker client and twin client report the same kinds
    MoonrakerClient c(std::make_shared<BeastHttp>(), Endpoint{"http://127.0.0.1:" + std::to_string(closed_port), ""},
                      Timeouts{std::chrono::milliseconds(1000), std::chrono::milliseconds(1000), std::chrono::milliseconds(1000)});
    CHECK(c.server_info().kind == ErrorKind::offline);
    TwinClient tw(std::make_shared<BeastHttp>(), "http://127.0.0.1:" + std::to_string(closed_port), std::chrono::milliseconds(1000));
    TwinQuery  q;
    auto       v = tw.reachable(q);
    CHECK(!v.answered && v.error_kind == ErrorKind::offline);
    CHECK(!http.perform(HttpRequest{"GET", "https://127.0.0.1/"}).ok);

    // WebSocket stream to an offline printer: reports "lost", stops quickly
    std::atomic<int> lost{0};
    StreamTimings    tm;
    tm.reconnect_min = std::chrono::milliseconds(100);
    tm.handshake     = std::chrono::milliseconds(300); // Windows retries a refused loopback connect for ~2 s
    StatusStream ss(Endpoint{"http://127.0.0.1:" + std::to_string(closed_port), ""}, {"toolhead"}, nullptr,
                    [&](LinkState st, const std::string &) {
                        if (st == LinkState::lost)
                            ++lost;
                    },
                    tm);
    ss.start();
    std::this_thread::sleep_for(std::chrono::milliseconds(600));
    t0 = std::chrono::steady_clock::now();
    ss.stop();
    CHECK(lost >= 1);
    CHECK(std::chrono::steady_clock::now() - t0 < std::chrono::seconds(2));
}

static void test_station()
{
    std::istringstream g("T1\nD5X_PRIME_STATION TOOL=1 TEMP=220 MM3=10.5 TYPE=PLA\nG1 X1\n"
                         "; D5X_PRIME_STATION MM3=99\nD5X_PRIME_STATION TOOL=0 MM3=15 TYPE=PETG\n");
    const StationEstimate e = estimate_station(g);
    CHECK(e.visits == 2 && !e.tower);
    CHECK_NEAR(e.waste_mm3, 25.5, 1e-9);
    CHECK_NEAR(e.waste_g, 25.5 * 1.24 / 1000., 1e-9);
    CHECK(check_bin(2, 9998, 10000) == BinState::ok);
    CHECK(check_bin(3, 9998, 10000) == BinState::too_full);
    CHECK(check_bin(3, -1, 10000) == BinState::unknown);
}

int main()
{
    test_urls();
    test_status_model();
    test_moonraker_client();
    test_guard();
    test_machine_and_data();
    test_planning();
    test_classify();
    test_scripts();
    test_safe_motion();
    test_station();
    test_network_errors();
    std::printf("d5x_printer_hub_test: %d passed, %d failed\n", g_pass, g_fail);
    return g_fail == 0 ? 0 : 1;
}
