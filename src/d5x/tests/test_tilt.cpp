// D5XSlicer (D5X-TC) - tests of the tilt slicer (AP8): geometry, partition, parser, end-to-end I3 output.
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
//
//   d5x_tilt_test <d5x_machine.json> <orca settings.json>
// Runs without the digital twin (the twin round trip is tests/i3_roundtrip.py); end-to-end runs use
// allow_unchecked, which only the tests and development builds may use.
#include <algorithm>
#include <cmath>
#include <cstdio>
#include <random>
#include <regex>
#include <sstream>
#include <string>

#include "d5x/tilt/OrcaRegionRunner.hpp"
#include "d5x/tilt/TestModels.hpp"
#include "d5x/tilt/TiltGeometry.hpp"
#include "d5x/tilt/TiltPlan.hpp"
#include "d5x/tilt/TiltSlicer.hpp"
#include "libslic3r/Utils.hpp"

using namespace Slic3r;
using namespace Slic3r::D5X;

static int g_fail = 0;
#define CHECK(cond, ...)                                                                                     \
    do {                                                                                                     \
        if (!(cond)) {                                                                                       \
            ++g_fail;                                                                                        \
            std::printf("FAIL %s:%d: %s  ", __FILE__, __LINE__, #cond);                                    \
            std::printf(__VA_ARGS__);                                                                        \
            std::printf("\n");                                                                               \
        }                                                                                                    \
    } while (0)

static double max_edge(const indexed_triangle_set &its)
{
    double m = 0;
    for (const auto &f : its.indices)
        for (int e = 0; e < 3; ++e)
            m = std::max(m, double((its.vertices[f[e]] - its.vertices[f[(e + 1) % 3]]).norm()));
    return m;
}

struct G1
{
    bool   has[8] = {false, false, false, false, false, false, false, false};
    double v[8]   = {0, 0, 0, 0, 0, 0, 0, 0}; // X Y Z A B P Q E
};

static bool parse_g1(const std::string &line, G1 &g)
{
    if (line.rfind("G1 ", 0) != 0)
        return false;
    std::istringstream is(line.substr(3));
    std::string        tok;
    const std::string  keys = "XYZABPQE";
    while (is >> tok) {
        const size_t k = keys.find(tok[0]);
        if (k != std::string::npos) {
            g.has[k] = true;
            g.v[k]   = std::atof(tok.c_str() + 1);
        }
    }
    return true;
}

int main(int argc, char **argv)
{
    if (argc < 3) {
        std::printf("usage: d5x_tilt_test <d5x_machine.json> <settings.json>\n");
        return 2;
    }
    const std::string machine_json = argv[1], settings_json = argv[2];
    set_resources_dir(D5X_SOURCE_RESOURCES);
    const MachineDesc machine = MachineDesc::load(machine_json);
    const Rtcp        rtcp(machine);

    // ------------------------------------------------------------------ knee model
    const double w = 12, h1 = 15, len = 20, ang = 45, az = 0;
    const indexed_triangle_set knee = make_knee(w, h1, len, ang, az);
    const double vk = volume(knee);
    CHECK(std::abs(vk - w * w * (h1 + len)) / (w * w * (h1 + len)) < 1e-4, "knee volume %g", vk);

    // ------------------------------------------------------------------ plane cut partition
    {
        const Vec3 n = rot_tilt(30, 20) * Vec3::UnitZ();
        const Vec3 p(1.0, -2.0, 11.0);
        const double va = volume(cut_by_plane(knee, p, n, true)), vb = volume(cut_by_plane(knee, p, n, false));
        CHECK(std::abs(va + vb - vk) / vk < 1e-4, "cut volumes %g + %g != %g", va, vb, vk);
        CHECK(va > 0 && vb > 0, "both sides non-empty");
    }
    // ------------------------------------------------------------------ subdivision
    {
        const indexed_triangle_set s = subdivided(knee, 1.0);
        CHECK(max_edge(s) <= 1.0 + 1e-5, "max edge %g", max_edge(s));
        CHECK(std::abs(volume(s) - vk) / vk < 1e-5, "subdivided volume %g", volume(s));
    }
    // ------------------------------------------------------------------ fan frame
    {
        const Vec3 d1 = rot_tilt(az, ang) * Vec3::UnitZ();
        const double c = knee_mitre_min_z(w, h1, ang, az) - 0.1;
        std::vector<Vec3> section = plane_section_points(knee, c * Vec3::UnitZ(), Vec3::UnitZ());
        FanFrame fan;
        std::string msg;
        CHECK(make_fan(Vec3::UnitZ(), d1, c, section, -1.0, 0.2, 0.08, 0.3, fan, msg), "make_fan: %s", msg.c_str());
        CHECK(std::abs(fan.delta / kDeg - ang) < 1e-9, "fan angle %g", fan.delta / kDeg);
        CHECK((fan.normal(fan.delta) - d1).norm() < 1e-12, "fan end normal = d1");
        CHECK(std::abs(fan.radial(0.3).dot(fan.normal(0.3))) < 1e-12, "radial perpendicular to normal");
        // hinge outside the part, on the side the part leans to
        CHECK(fan.h.x() > 0.5 * w, "hinge x %g", fan.h.x());
        std::mt19937 rng(3);
        std::uniform_real_distribution<double> U(-20, 20);
        double worst = 0;
        for (int i = 0; i < 1000; ++i) {
            const Vec3 x(U(rng), U(rng), 15 + U(rng));
            worst = std::max(worst, (fan.to_bed(fan.to_slab(x)) - x).norm());
        }
        CHECK(worst < 1e-9, "fan map round trip %g", worst);
        // layer plane psi contains the hinge and is perpendicular to normal(psi)
        const Vec3 q = fan.to_bed(Vec3(10.0, 3.0, fan.r_ref * 0.4) + fan.offset);
        CHECK(std::abs((q - fan.h).dot(fan.normal(0.4))) < 1e-9, "point in layer plane");
        // with the automatic margin from the start section the leaning face comes too close to the hinge
        {
            FanFrame f2 = fan;
            const indexed_triangle_set up = cut_by_plane(knee, c * Vec3::UnitZ(), Vec3::UnitZ(), true);
            CHECK(!fit_fan_layers(f2, subdivided(cut_by_plane(up, f2.h, d1, false), 1.0), 0.2, 0.08, 0.3, msg),
                  "expected the first hinge position to be too close");
        }
        // build_transition widens the margin until the thickness fits; partition and slab orientation
        indexed_triangle_set fv, rest;
        CHECK(build_transition(knee, Vec3::UnitZ(), d1, c, -1.0, 0.2, 0.08, 0.3, 1.0, fan, fv, rest, msg), "build_transition: %s", msg.c_str());
        const indexed_triangle_set lower = cut_by_plane(knee, c * Vec3::UnitZ(), Vec3::UnitZ(), false);
        const double v0 = volume(lower), v1 = volume(fv), v2 = volume(rest);
        CHECK(std::abs(v0 + v1 + v2 - vk) / vk < 1e-4, "partition %g + %g + %g != %g", v0, v1, v2, vk);
        CHECK(fan.thickness(fan.r_min) >= 0.08 - 1e-9 && fan.thickness(fan.r_max) <= 0.3 + 1e-9, "fan thickness %g .. %g",
              fan.thickness(fan.r_min), fan.thickness(fan.r_max));
        const indexed_triangle_set slab = fan_to_slab(fv, fan);
        // the polar map stretches the volume by r_ref / r, but must keep the orientation (positive volume)
        CHECK(volume(slab) > 0, "slab orientation (volume %g)", volume(slab));
        std::printf("fan: %s\n", msg.c_str());
    }
    // ------------------------------------------------------------------ G-code parser
    {
        const std::string g = "G90\nM83\n;TYPE:Outer wall\nG1 X1 Y2 Z0.2 F600\nG1 X3 Y2 E0.1\nG1 E-0.8 F2100\n"
                              ";D5X_LAYER 1 0.4\nG1 Z0.4\nT1\nM106 S255\nEXCLUDE_OBJECT_START NAME=x\nG1 X4 E0.05\n";
        const RegionProgram p = parse_region_gcode(g);
        CHECK(p.error.empty(), "parser error %s", p.error.c_str());
        int moves = 0, extr = 0, tc = 0;
        for (const auto &it : p.items) {
            moves += it.kind == RegionItem::Move;
            extr += it.kind == RegionItem::ExtrudeOnly;
            tc += it.kind == RegionItem::ToolChange;
        }
        CHECK(moves == 4 && extr == 1 && tc == 1, "moves %d extrude-only %d tool changes %d", moves, extr, tc);
        CHECK(p.layers == 1 && std::abs(p.extruded - 0.15) < 1e-9 && p.dropped.size() == 1, "layers %d extruded %g dropped %zu", p.layers,
              p.extruded, p.dropped.size());
        CHECK(!parse_region_gcode("G2 X1 Y1 I1 J0 E1\n").error.empty(), "arcs must be refused");
    }

    // ------------------------------------------------------------------ end-to-end (no twin)
    TiltSliceOptions opt;
    opt.machine_json    = machine_json;
    opt.settings_json   = settings_json;
    opt.twin_enabled    = false;
    opt.allow_unchecked = true;
    TiltObjectPlan plan;
    plan.name = "knee";
    plan.regions.push_back(TiltRegionPlan{});
    TiltRegionPlan r1;
    r1.id              = 1;
    r1.build_direction = rot_tilt(az, ang) * Vec3::UnitZ();
    r1.start_offset    = knee_mitre_min_z(w, h1, ang, az) - 0.05;
    plan.regions.push_back(r1);
    const TiltSliceResult r = tilt_slice(knee, plan, opt);
    CHECK(r.ok, "tilt_slice error: %s", r.error.c_str());
    CHECK(r.tilted && !r.fallback, "tilted %d fallback %d (%s)", int(r.tilted), int(r.fallback), r.fallback_reason.c_str());
    CHECK(r.pieces.size() == 3, "pieces %zu", r.pieces.size());
    if (r.ok && r.tilted) {
        const auto &rep = r.report;
        CHECK(std::abs(rep["partition"]["relative_error"].get<double>()) < 1e-3, "partition error %g",
              rep["partition"]["relative_error"].get<double>());
        const auto &st = rep["result"]["stats"];
        CHECK(st["max_interpolation_error_mm"].get<double>() <= opt.chord_tol + 1e-6, "interpolation error %g",
              st["max_interpolation_error_mm"].get<double>());
        CHECK(st["max_bed_tilt_deg"].get<double>() <= machine.bed.tilt_max - opt.bed_tilt_margin + 1e-6, "bed tilt %g",
              st["max_bed_tilt_deg"].get<double>());
        CHECK(std::abs(st["max_bed_tilt_deg"].get<double>() + st["max_head_tilt_deg"].get<double>() - ang) < 1e-3,
              "bed + head = %g + %g != %g", st["max_bed_tilt_deg"].get<double>(), st["max_head_tilt_deg"].get<double>(), ang);
        CHECK(st["bed_limits_ok"].get<bool>(), "bed limits");
        // I3 structure
        const std::string &g = r.gcode;
        const size_t on = g.find("\nD5X_TILT ON\n"), off = g.find("\nD5X_TILT OFF\n"), end = g.find("\nPRINT_END");
        CHECK(on != std::string::npos && off != std::string::npos && on < off, "D5X_TILT ON/OFF");
        CHECK(end == std::string::npos || off < end, "TILT OFF before PRINT_END");
        CHECK(g.find("D5X_I3_VERSION 0.1") != std::string::npos, "version header");
        // RTCP of every G1: world -> bed must give the bed-frame point of the path dump (rounding 0.001 mm)
        std::istringstream gl(g), cl(r.path_csv);
        std::string line, cline;
        std::getline(cl, cline); // header
        double A = 0, B = 0, worst_rtcp = 0, worst_axis = 0, Pmax = 0;
        double P = 0, Q = 0;
        size_t n_g1 = 0, n_tilted = 0;
        bool   tilt_on = false;
        while (std::getline(gl, line)) {
            if (line == "D5X_TILT ON") tilt_on = true;
            if (line == "D5X_TILT OFF") tilt_on = false;
            G1 m;
            if (!parse_g1(line, m) || !(m.has[0] && m.has[1] && m.has[2]))
                continue;
            if (m.has[3]) A = m.v[3];
            if (m.has[4]) B = m.v[4];
            if (m.has[5]) P = m.v[5];
            if (m.has[6]) Q = m.v[6];
            ++n_g1;
            if (!std::getline(cl, cline))
                break;
            std::vector<double> c;
            std::stringstream   cs(cline);
            std::string         tok;
            int col = 0;
            while (std::getline(cs, tok, ',')) {
                if (col >= 3)
                    c.push_back(std::atof(tok.c_str()));
                ++col;
            }
            if (c.size() < 15)
                continue;
            const Vec3 p_bed(c[0], c[1], c[2]), n_bed(c[3], c[4], c[5]);
            const Vec3 back = rtcp.world_to_bed(Vec3(m.v[0], m.v[1], m.v[2]), A, B);
            worst_rtcp = std::max(worst_rtcp, (back - p_bed).norm());
            if (tilt_on) {
                ++n_tilted;
                const BedPose bp = rtcp.bed().pose(A, B);
                const Vec3    ax = bp.R.transpose() * pq_to_axis(P, Q);
                worst_axis       = std::max(worst_axis, std::acos(std::clamp(ax.dot(n_bed.normalized()), -1.0, 1.0)) / kDeg);
                Pmax             = std::max(Pmax, P);
            }
        }
        std::printf("end-to-end: %zu G1 (%zu tilted), RTCP back-transform %.4f mm, axis %.4f deg, P max %.2f deg, partition %.2e\n", n_g1,
                    n_tilted, worst_rtcp, worst_axis, Pmax, rep["partition"]["relative_error"].get<double>());
        CHECK(n_tilted > 100, "tilted G1 lines %zu", n_tilted);
        CHECK(worst_rtcp < 0.003, "RTCP back-transform %g mm", worst_rtcp);
        CHECK(worst_axis < 0.01, "tool axis from A/B/P/Q differs by %g deg", worst_axis);
        // tilted programs never contain unchecked pose words before D5X_TILT ON
        std::smatch mm;
        const bool  has_angle = std::regex_search(g, mm, std::regex("\nG1 [^\n]* A-?[0-9]"));
        CHECK(has_angle && size_t(mm.position(0)) > on, "angle word before D5X_TILT ON");
    }

    // ------------------------------------------------------------------ fallback (twin rejects every split)
    {
        TiltSliceOptions fo = opt;
        fo.force_fallback   = true;
        const TiltSliceResult f = tilt_slice(knee, plan, fo);
        CHECK(f.ok && !f.tilted && f.fallback, "fallback ok %d tilted %d fallback %d", int(f.ok), int(f.tilted), int(f.fallback));
        CHECK(f.gcode.find("D5X_TILT ON") == std::string::npos, "fallback must not tilt");
        CHECK(f.gcode.find("FALLBACK") != std::string::npos, "fallback noted in the header");
        CHECK(std::regex_search(f.gcode, std::regex("\nG1 [^\n]* A-?[0-9]")) == false, "no angle words in the fallback");
        CHECK(f.report["result"]["fallback"].get<bool>(), "fallback flag in the report");
        // E7/E8: the fallback prints with normal support below the 45 deg overhang
        CHECK(f.gcode.find(";TYPE:Support") != std::string::npos, "fallback without support");
    }
    // ------------------------------------------------------------------ material: tilted vs flat at 100 % infill
    {
        TiltSliceOptions mo = opt;
        mo.overrides.emplace_back("sparse_infill_density", "100%");
        mo.overrides.emplace_back("skirt_loops", "0");
        mo.overrides.emplace_back("brim_type", "no_brim");
        const TiltSliceResult t = tilt_slice(knee, plan, mo);
        mo.force_fallback = true;
        mo.overrides.emplace_back("enable_support", "0");
        TiltObjectPlan flat = plan;
        const TiltSliceResult f = tilt_slice(knee, flat, mo, false);
        if (t.ok && f.ok) {
            const double et = t.report["result"]["stats"]["filament_mm"].get<double>();
            const double ef = f.report["result"]["stats"]["filament_mm"].get<double>();
            const double area = 3.14159265358979 * 1.75 * 1.75 / 4.0;
            std::printf("material at 100%% infill: tilted %.1f mm3, flat %.1f mm3, part %.1f mm3\n", et * area, ef * area, vk);
            CHECK(std::abs(et - ef) / ef < 0.06, "tilted %g vs flat %g mm filament", et, ef);
            CHECK(std::abs(et * area - vk) / vk < 0.10, "tilted volume %g vs part %g", et * area, vk);
        } else {
            CHECK(false, "material runs failed: %s / %s", t.error.c_str(), f.error.c_str());
        }
    }

    // ------------------------------------------------------------------ AP7 analysis report (I5 draft 0.1.0)
    {
        const std::string data = settings_json.substr(0, settings_json.find_last_of("/\\") + 1);
        // ledge: column 20 x 20 x 46 with a 30 mm cantilever at z 40..46; AP7: from z 40 on 48 deg (phi 18)
        const TiltPlan lp = TiltPlan::load(data + "ap7_ledge_i5.json");
        CHECK(lp.format == "ap7-0.1" && lp.objects.size() == 1 && lp.objects[0].regions.size() == 2, "AP7 ledge plan");
        CHECK(lp.objects[0].verdict == "tilt" && std::abs(lp.objects[0].regions[1].start_z - 40.0) < 1e-9, "AP7 ledge verdict/z_from");
        TriangleMesh ledge;
        CHECK(ledge.ReadSTLFile((data + "ap7_ledge.stl").c_str(), true), "read ledge");
        const TiltSliceResult lr = tilt_slice(ledge.its, lp.objects[0], opt);
        CHECK(lr.ok && lr.tilted, "ledge tilted (%s / %s)", lr.error.c_str(), lr.fallback_reason.c_str());
        if (lr.ok && lr.tilted) {
            // AP7 semantics: the overhang starting at z_from (the cantilever, x > 10) is printed with the band direction
            const Vec3 d1 = lp.objects[0].regions[1].build_direction;
            std::istringstream cl(lr.path_csv);
            std::string        row;
            std::getline(cl, row);
            double worst = 0;
            size_t n_above = 0;
            while (std::getline(cl, row)) {
                std::vector<std::string> c;
                std::stringstream        cs(row);
                std::string              tok;
                while (std::getline(cs, tok, ','))
                    c.push_back(tok);
                if (c.size() < 18 || c[2] != "extrude" || std::atof(c[5].c_str()) < 40.0 + 0.3 || std::atof(c[3].c_str()) < 10.5)
                    continue;
                ++n_above;
                const Vec3 n(std::atof(c[6].c_str()), std::atof(c[7].c_str()), std::atof(c[8].c_str()));
                worst = std::max(worst, std::acos(std::clamp(n.normalized().dot(d1), -1.0, 1.0)) / kDeg);
            }
            std::printf("AP7 ledge: %zu pieces, %zu extrusions above z_from, max axis deviation from the band direction %.4f deg, %s\n",
                        lr.pieces.size(), n_above, worst, lr.pieces.size() > 1 ? lr.pieces[1].note.c_str() : "");
            CHECK(n_above > 100 && worst < 1e-3, "overhang above z_from printed with the band direction (%g deg)", worst);
            CHECK(std::abs(lr.report["partition"]["relative_error"].get<double>()) < 1e-3, "ledge partition");
        }
        // yfork: AP7 marks segment 2 red (collision) -> the whole object falls back to 0 deg with support (I3 3.4)
        const TiltPlan yp = TiltPlan::load(data + "ap7_yfork_i5.json");
        CHECK(yp.objects[0].verdict == "support" && !yp.objects[0].verdict_reason.empty(), "yfork verdict %s", yp.objects[0].verdict.c_str());
        TriangleMesh yfork;
        CHECK(yfork.ReadSTLFile((data + "ap7_yfork.stl").c_str(), true), "read yfork");
        const TiltSliceResult yr = tilt_slice(yfork.its, yp.objects[0], opt);
        CHECK(yr.ok && !yr.tilted && yr.fallback, "yfork fallback (%s)", yr.fallback_reason.c_str());
    }

    std::printf(g_fail ? "d5x_tilt_test: %d FAILED\n" : "d5x_tilt_test: OK\n", g_fail);
    return g_fail ? 1 : 0;
}
