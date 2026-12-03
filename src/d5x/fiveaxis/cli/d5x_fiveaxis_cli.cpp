// D5XSlicer (D5X-TC) - command line front end of the 5-axis module (tests, twin integration, images).
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
//
//   d5x_fiveaxis_cli make-sample <name> <out.stl> [--place X,Y]
//   d5x_fiveaxis_cli analyse <in.stl> [--out report.json] [--threshold 45] [--quality 0.5] [--no-tilt]
//                    [--no-supports] [--machine d5x_machine.json] [--twin http://127.0.0.1:8765]
//                    [--no-printed-part] [--no-collision] [--orient normal|five_axis] [--place X,Y]
//                    [--with-faces] [--name NAME] [--save-mesh out.stl] [--created ISO8601]
//   d5x_fiveaxis_cli samples
#include "d5x/fiveaxis/FiveAxis.hpp"

#include <cstdio>
#include <cstdlib>
#include <fstream>
#include <iostream>
#include <memory>
#include <string>
#include <vector>

using namespace Slic3r::D5X::FiveAxis;

namespace {
int usage()
{
    std::fprintf(stderr,
                 "usage:\n"
                 "  d5x_fiveaxis_cli samples\n"
                 "  d5x_fiveaxis_cli make-sample <name> <out.stl> [--place X,Y]\n"
                 "  d5x_fiveaxis_cli analyse <in.stl> [--out report.json] [--threshold DEG] [--quality 0..1]\n"
                 "       [--no-tilt] [--no-supports] [--machine I1.json] [--twin http://127.0.0.1:8765]\n"
                 "       [--no-printed-part] [--no-collision] [--orient normal|five_axis] [--place X,Y]\n"
                 "       [--with-faces] [--name NAME] [--save-mesh out.stl] [--created ISO8601]\n");
    return 2;
}

bool parse_xy(const std::string &s, double &x, double &y)
{
    auto c = s.find(',');
    if (c == std::string::npos)
        return false;
    x = std::atof(s.substr(0, c).c_str());
    y = std::atof(s.substr(c + 1).c_str());
    return true;
}
} // namespace

int main(int argc, char **argv)
{
    std::vector<std::string> a(argv + 1, argv + argc);
    if (a.empty())
        return usage();
    const std::string cmd = a[0];

    if (cmd == "samples") {
        for (const auto &n : sample_names())
            std::printf("%s\n", n.c_str());
        return 0;
    }

    if (cmd == "make-sample") {
        if (a.size() < 3)
            return usage();
        Mesh m = make_sample(a[1]);
        if (m.empty()) {
            std::fprintf(stderr, "unknown sample '%s'\n", a[1].c_str());
            return 2;
        }
        for (size_t i = 3; i + 1 < a.size(); ++i)
            if (a[i] == "--place") {
                double x, y;
                if (parse_xy(a[i + 1], x, y))
                    place_on_bed(m, x, y);
            }
        std::string err;
        if (!save_stl(a[2], m, err)) {
            std::fprintf(stderr, "%s\n", err.c_str());
            return 1;
        }
        return 0;
    }

    if (cmd != "analyse" && cmd != "analyze")
        return usage();
    if (a.size() < 2)
        return usage();

    std::string      in = a[1], out, machine, twin_url, name, save_mesh, created;
    AnalysisSettings s;
    bool             with_faces = false, place = false;
    double           px = 0, py = 0;
    for (size_t i = 2; i < a.size(); ++i) {
        const std::string &o    = a[i];
        auto               next = [&](std::string &dst) {
            if (i + 1 >= a.size())
                return false;
            dst = a[++i];
            return true;
        };
        std::string v;
        if (o == "--out" && next(out)) {
        } else if (o == "--threshold" && next(v))
            s.planner.threshold_deg = std::atof(v.c_str());
        else if (o == "--quality" && next(v))
            s.planner.quality = std::atof(v.c_str());
        else if (o == "--no-tilt")
            s.planner.tilt_enabled = false;
        else if (o == "--no-supports")
            s.planner.supports_enabled = false;
        else if (o == "--machine" && next(machine)) {
        } else if (o == "--twin" && next(twin_url)) {
        } else if (o == "--no-printed-part") {
            s.verify_auto                  = false;
            s.verify_settings              = verify_settings_for_quality(s.planner.quality);
            s.verify_settings.printed_part = false;
        } else if (o == "--no-collision") {
            s.verify_auto               = false;
            s.verify_settings           = verify_settings_for_quality(s.planner.quality);
            s.verify_settings.collision = false;
        } else if (o == "--orient" && next(v)) {
            s.orient      = true;
            s.orient_mode = (v == "five_axis" || v == "5") ? OrientMode::FiveAxis : OrientMode::Normal;
        } else if (o == "--place" && next(v))
            place = parse_xy(v, px, py);
        else if (o == "--with-faces")
            with_faces = true;
        else if (o == "--name" && next(name)) {
        } else if (o == "--save-mesh" && next(save_mesh)) {
        } else if (o == "--created" && next(created)) {
        } else {
            std::fprintf(stderr, "unknown or incomplete option %s\n", o.c_str());
            return usage();
        }
    }
    if (!s.verify_auto) {
        // options given before --quality must still follow the quality for the rest
        VerifySettings q              = verify_settings_for_quality(s.planner.quality);
        q.printed_part                = s.verify_settings.printed_part;
        q.collision                   = s.verify_settings.collision;
        s.verify_settings             = q;
    }

    MachineLimits limits;
    if (!machine.empty()) {
        std::string err;
        if (!MachineLimits::load_i1(machine, limits, err)) {
            std::fprintf(stderr, "I1: %s\n", err.c_str());
            return 1;
        }
    }
    Mesh        mesh;
    std::string err;
    if (!load_stl(in, mesh, err)) {
        std::fprintf(stderr, "%s\n", err.c_str());
        return 1;
    }
    if (place)
        place_on_bed(mesh, px, py);
    else
        drop_to_bed(mesh);

    std::unique_ptr<LocalHttpTransport> twin;
    if (!twin_url.empty())
        twin = std::make_unique<LocalHttpTransport>(twin_url);
    s.verify = bool(twin);

    Analysis an = run_analysis(mesh, s, limits, twin.get());

    ReportInput ri;
    ri.object_name         = name.empty() ? in : name;
    ri.source_file         = in;
    ri.created_utc         = created;
    ri.mesh                = &an.mesh;
    ri.overhang            = &an.overhang;
    ri.plan                = &an.plan;
    ri.verdict             = &an.verdict;
    ri.limits              = &limits;
    ri.orient              = s.orient ? &an.orient : nullptr;
    ri.orientation_applied = an.orientation_applied;
    ri.include_face_angles = with_faces;
    const std::string js   = build_report_json(ri);
    if (out.empty())
        std::cout << js << std::endl;
    else {
        std::ofstream f(out, std::ios::binary);
        f << js;
        if (!f) {
            std::fprintf(stderr, "cannot write %s\n", out.c_str());
            return 1;
        }
    }
    if (!save_mesh.empty() && !save_stl(save_mesh, an.mesh, err)) {
        std::fprintf(stderr, "%s\n", err.c_str());
        return 1;
    }
    std::fprintf(stderr, "%s: level=%s segments=%zu critical=%.0f mm2 residual=%.0f mm2 twin=%s requests=%d (%.1f s)\n", in.c_str(),
                 to_string(an.verdict.level), an.plan.segments.size(), an.overhang.area_critical, an.plan.area_residual,
                 an.verdict.twin_checked ? "yes" : "no", an.verdict.requests, an.verdict.duration_s);
    return 0;
}
