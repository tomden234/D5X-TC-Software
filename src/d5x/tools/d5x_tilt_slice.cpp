// D5XSlicer (D5X-TC) - command line tool for tilt slicing with I3 output (AP8, AP10).
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
//
// Usage:
//   d5x_tilt_slice --settings <orca settings.json> --out <file.gcode>
//                  (--model <part.stl> | --knee w,h1,length,angle,azimuth[,cx,cy])
//                  [--plan <i5 stub.json> | --knee-plan] [--object <id>] [--machine <d5x_machine.json>]
//                  [--report <file.json>] [--path-csv <file.csv>] [--write-model <file.stl>]
//                  [--twin <url> | --no-twin] [--no-collision] [--allow-unchecked] [--force-fallback]
//                  [--twin-step mm] [--twin-spacing mm] [--collision-stride n] [--chord-tol mm] [--bed-margin deg]
//                  [--resources <dir>] [--no-tilt] [--set key=value ...]
//                  AP10 dynamic tilting: [--no-dynamic] [--quality 0..1] [--tilt-limits <d5x_tilt_limits.json> | --no-tilt-limits]
//                  [--smooth-time s] [--rate-fraction f] [--max-dev deg] [--payload-density g/cm3]
//                  (default: dynamic on, quality from the I5 plan (settings.quality) or 0.5, tilt limit table of the twin
//                  from resources/d5x/machine/d5x_tilt_limits.json when present)
// The settings file is a resolved Orca configuration, e.g. written by
//   orca-slicer --load-settings "<D5X machine>;<D5X process>" --load-filaments "<filament>" --export-settings settings.json ...
// Exit code: 0 ok (tilted or flat), 3 fallback to 0 deg with support, 1 error, 2 usage.
#include <algorithm>
#include <cstdio>
#include <cstdlib>
#include <fstream>
#include <iostream>
#include <sstream>
#include <string>
#include <vector>

#include <boost/nowide/args.hpp>
#include <boost/nowide/convert.hpp>

#include "d5x/tilt/TestModels.hpp"
#include "d5x/tilt/TiltPlan.hpp"
#include "d5x/tilt/TiltSlicer.hpp"
#include "libslic3r/TriangleMesh.hpp"
#include "libslic3r/Utils.hpp"

#include <boost/filesystem.hpp>

using namespace Slic3r;
using namespace Slic3r::D5X;

static std::vector<double> numbers(const std::string &s)
{
    std::vector<double> v;
    std::stringstream   ss(s);
    std::string         tok;
    while (std::getline(ss, tok, ','))
        v.push_back(std::atof(tok.c_str()));
    return v;
}

static bool write_file(const std::string &path, const std::string &text)
{
    std::ofstream f(path, std::ios::binary);
    if (!f)
        return false;
    f << text;
    return bool(f);
}

int main(int argc, char **argv)
{
    boost::nowide::args a(argc, argv);
    std::string model, plan_file, out, report, csv, write_model, knee, resources;
    bool        knee_plan = false, no_tilt = false, quality_given = false, no_limits = false;
    int         object_id = -1;
    TiltSliceOptions opt;
    for (int i = 1; i < argc; ++i) {
        const std::string k = argv[i];
        auto next = [&]() -> std::string {
            if (i + 1 >= argc) {
                std::cerr << "missing value for " << k << "\n";
                std::exit(2);
            }
            return argv[++i];
        };
        if (k == "--model") model = next();
        else if (k == "--knee") knee = next();
        else if (k == "--knee-plan") knee_plan = true;
        else if (k == "--plan") plan_file = next();
        else if (k == "--resources") resources = next();
        else if (k == "--object") object_id = std::atoi(next().c_str());
        else if (k == "--settings") opt.settings_json = next();
        else if (k == "--machine") opt.machine_json = next();
        else if (k == "--out") out = next();
        else if (k == "--report") report = next();
        else if (k == "--path-csv") csv = next();
        else if (k == "--write-model") write_model = next();
        else if (k == "--twin") opt.twin_url = next();
        else if (k == "--no-twin") opt.twin_enabled = false;
        else if (k == "--no-collision") opt.twin_collision = false;
        else if (k == "--allow-unchecked") opt.allow_unchecked = true;
        else if (k == "--force-fallback") opt.force_fallback = true;
        else if (k == "--twin-step") opt.twin_step = std::atof(next().c_str());
        else if (k == "--twin-spacing") opt.twin_thin = std::atof(next().c_str());
        else if (k == "--collision-stride") opt.twin_collision_stride = std::atoi(next().c_str());
        else if (k == "--chord-tol") opt.chord_tol = std::atof(next().c_str());
        else if (k == "--bed-margin") opt.bed_tilt_margin = std::atof(next().c_str());
        else if (k == "--no-tilt") no_tilt = true;
        else if (k == "--no-dynamic") opt.dynamic = false;
        else if (k == "--dynamic") {
            const std::string v = next();
            opt.dynamic = !(v == "off" || v == "0" || v == "false");
        }
        else if (k == "--quality") { opt.quality = std::clamp(std::atof(next().c_str()), 0.0, 1.0); quality_given = true; }
        else if (k == "--smooth-time") opt.smooth_time = std::atof(next().c_str());
        else if (k == "--rate-fraction") opt.rate_fraction = std::atof(next().c_str());
        else if (k == "--max-dev") opt.max_dev_deg = std::atof(next().c_str());
        else if (k == "--tilt-limits") opt.tilt_limits_json = next();
        else if (k == "--no-tilt-limits") no_limits = true;
        else if (k == "--payload-density") opt.payload_density = std::atof(next().c_str());
        else if (k == "--set") {
            const std::string kv = next();
            const size_t      eq = kv.find('=');
            if (eq == std::string::npos) {
                std::cerr << "--set needs key=value\n";
                return 2;
            }
            opt.overrides.emplace_back(kv.substr(0, eq), kv.substr(eq + 1));
        } else if (k == "-h" || k == "--help") {
            std::cout << "see the comment at the top of src/d5x/tools/d5x_tilt_slice.cpp\n";
            return 0;
        } else {
            std::cerr << "unknown argument " << k << "\n";
            return 2;
        }
    }
    if (out.empty() || (model.empty() && knee.empty())) {
        std::cerr << "usage: d5x_tilt_slice --settings <settings.json> --out <file.gcode> (--model <stl> | --knee w,h1,len,angle,az) "
                     "[--plan <i5.json> | --knee-plan] ...\n";
        return 2;
    }

    // ---- Orca resources (info/*.json); next to the executable or the source tree
    {
        namespace fs = boost::filesystem;
        if (resources.empty()) {
            const fs::path here = fs::path(boost::nowide::narrow(boost::nowide::widen(argv[0]))).parent_path() / "resources";
            boost::system::error_code ec;
            resources = fs::exists(here, ec) ? here.string() : std::string(D5X_SOURCE_RESOURCES);
        }
        set_resources_dir(resources);
        // AP10: payload table of the twin (bed tilt limits over the part mass), next to the machine description
        if (opt.tilt_limits_json.empty() && !no_limits) {
            boost::system::error_code ec;
            for (const fs::path &cand : {fs::path(resources) / "d5x" / "machine" / "d5x_tilt_limits.json",
                                         fs::path(D5X_SOURCE_RESOURCES) / "d5x" / "machine" / "d5x_tilt_limits.json"})
                if (fs::exists(cand, ec)) {
                    opt.tilt_limits_json = cand.string();
                    break;
                }
        }
        if (no_limits)
            opt.tilt_limits_json.clear();
    }

    // ---- model (bed frame)
    indexed_triangle_set mesh;
    std::vector<double>  kv;
    if (!knee.empty()) {
        kv = numbers(knee);
        if (kv.size() < 5) {
            std::cerr << "--knee needs w,h1,length,angle,azimuth[,cx,cy]\n";
            return 2;
        }
        mesh = make_knee(kv[0], kv[1], kv[2], kv[3], kv[4], kv.size() > 5 ? kv[5] : 0.0, kv.size() > 6 ? kv[6] : 0.0);
    } else {
        TriangleMesh tm;
        if (!tm.ReadSTLFile(model.c_str(), true)) {
            std::cerr << "cannot read " << model << "\n";
            return 1;
        }
        mesh = tm.its;
        // stand on the bed (z >= 0); x/y are kept (bed frame, origin = bed centre)
        float zmin = 1e30f;
        for (const auto &v : mesh.vertices)
            zmin = std::min(zmin, v.z());
        for (auto &v : mesh.vertices)
            v.z() -= zmin;
    }
    if (!write_model.empty() && !its_write_stl_binary(write_model.c_str(), "d5x test model", mesh))
        std::cerr << "warning: cannot write " << write_model << "\n";

    // ---- plan
    TiltObjectPlan op;
    TiltPlan       plan;
    try {
        if (knee_plan && !knee.empty()) {
            op.name    = "knee";
            op.verdict = "tilt";
            op.regions.push_back(TiltRegionPlan{});
            TiltRegionPlan r1;
            r1.id              = 1;
            r1.build_direction = rot_tilt(kv[4], kv[3]) * Vec3::UnitZ();
            r1.start_offset    = knee_mitre_min_z(kv[0], kv[1], kv[3], kv[4]) - 0.05;
            op.regions.push_back(r1);
            plan.objects.push_back(op);
        } else if (!plan_file.empty()) {
            plan = TiltPlan::load(plan_file);
            if (plan.objects.empty())
                throw std::runtime_error("plan has no objects");
            op = plan.objects.front();
            for (const auto &o : plan.objects)
                if (o.id == object_id)
                    op = o;
            if (!plan.tilt_enabled)
                no_tilt = true;
            opt.overhang_limit   = plan.overhang_limit;
            opt.supports_enabled = plan.supports_enabled;
            if (!quality_given)
                opt.quality = std::clamp(plan.quality_vs_time, 0.0, 1.0); // E6 slider of the analysis (AP7)
            // the plan refers to the part at its bed position: warn if the model does not match
            if (op.bbox_bed.size() == 6) {
                float mn[3] = {1e30f, 1e30f, 1e30f}, mx[3] = {-1e30f, -1e30f, -1e30f};
                for (const auto &v : mesh.vertices)
                    for (int q = 0; q < 3; ++q) {
                        mn[q] = std::min(mn[q], v[q]);
                        mx[q] = std::max(mx[q], v[q]);
                    }
                double dev = 0;
                for (int q = 0; q < 3; ++q)
                    dev = std::max({dev, std::abs(mn[q] - op.bbox_bed[q]), std::abs(mx[q] - op.bbox_bed[3 + q])});
                if (dev > 0.5)
                    std::cerr << "warning: model bounding box differs from the I5 object by " << dev << " mm\n";
            }
        } else {
            plan = TiltPlan::flat();
            op   = plan.objects.front();
            no_tilt = true;
        }
    } catch (const std::exception &e) {
        std::cerr << e.what() << "\n";
        return 1;
    }

    const TiltSliceResult r = tilt_slice(mesh, op, opt, !no_tilt);
    if (!report.empty())
        write_file(report, r.report.dump(1));
    if (!r.ok) {
        std::cerr << "d5x_tilt_slice: " << r.error << "\n";
        return 1;
    }
    if (!write_file(out, r.gcode)) {
        std::cerr << "cannot write " << out << "\n";
        return 1;
    }
    if (!csv.empty())
        write_file(csv, r.path_csv);
    std::cout << "d5x_tilt_slice: " << (r.tilted ? "tilted" : (r.fallback ? "FALLBACK 0 deg + support" : "flat")) << ", "
              << r.pieces.size() << " pieces, bed cap " << r.bed_tilt_cap << " deg -> " << out << "\n";
    if (r.tilted && r.report.contains("dynamic")) {
        const auto &d = r.report["dynamic"];
        std::cout << "  dynamic tilting: " << (d.value("applied", false) ? "ON" : "OFF") << ", quality " << opt.quality;
        if (d.contains("peaks_smoothed"))
            std::cout << ", bed " << d["peaks_smoothed"].value("bed_tilt_rate_deg_s", 0.0) << " deg/s, head "
                      << d["peaks_smoothed"].value("head_tilt_rate_deg_s", 0.0) << " deg/s, max deviation "
                      << d["max_deviation_deg"].value("extrusion", 0.0) << " deg";
        std::cout << "\n";
    }
    if (r.fallback)
        std::cout << "  fallback reason: " << r.fallback_reason << "\n";
    return r.fallback ? 3 : 0;
}
