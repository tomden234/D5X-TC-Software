// D5XSlicer (DTC) - relief_cli: runs the relief detection over STL files and prints JSON (for the test models).
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
#include "d5x/toolheads/Relief.hpp"
#include "d5x/toolheads/Holes.hpp"
#include "d5x/toolheads/Curves.hpp"

#include "libslic3r/Model.hpp"
#include "libslic3r/TriangleMesh.hpp"

#include <cstdio>
#include <cstdlib>
#include <string>

int main(int argc, char **argv)
{
    using namespace Slic3r;
    std::printf("[");
    for (int i = 1; i < argc; ++i) {
        TriangleMesh mesh;
        const std::string name = argv[i];
        bool ok = false;
        if (name.size() > 4 && (name.substr(name.size() - 4) == ".stl" || name.substr(name.size() - 4) == ".STL"))
            ok = mesh.ReadSTLFile(argv[i], true);
        else // STEP, 3MF, OBJ: through the model loader
            try {
                const std::string ext = name.size() > 4 ? name.substr(name.size() - 4) : "";
                Model m = (ext == "step" || ext == "STEP" || ext == ".stp" || ext == ".STP") ? Model::read_from_step(name, LoadStrategy::AddDefaultInstances, nullptr, nullptr, nullptr, 0.003, 0.5, false) : Model::read_from_file(name);
                mesh = m.mesh(); ok = !mesh.empty();
            } catch (const std::exception &e) { std::fprintf(stderr, "%s\n", e.what()); ok = false; }
        std::printf("%s\n {\"file\":\"%s\",\"ok\":%s,\"features\":[", i > 1 ? "," : "", argv[i], ok ? "true" : "false");
        if (ok && std::getenv("RELIEF_DEBUG")) {
            size_t up = 0;
            for (const auto &t : mesh.its.indices) { const Vec3f n = (mesh.its.vertices[t[1]] - mesh.its.vertices[t[0]]).cross(mesh.its.vertices[t[2]] - mesh.its.vertices[t[0]]); if (n.z() > 0) ++up; }
            std::fprintf(stderr, "%s: %zu faces, %zu up, %zu vertices\n", argv[i], mesh.its.indices.size(), up, mesh.its.vertices.size());
        }
        if (ok) {
            const auto found = (std::getenv("D5X_ALL") ? D5X::Toolheads::find_reliefs_all(mesh.its) : D5X::Toolheads::find_reliefs(mesh.its));
            bool       first = true;
            for (const auto &f : found) {
                std::printf("%s{\"kind\":\"%s\",\"engraved\":%s,\"bbox\":[%.2f,%.2f,%.2f,%.2f],\"z\":%.2f,\"height\":%.2f,\"detail\":%.2f,\"patches\":%d,\"sure\":%s,\"face\":%d}", first ? "" : ",",
                            f.kind == D5X::Toolheads::ReliefKind::Text ? "Text" : "Logo", f.engraved ? "true" : "false", f.min_x, f.min_y, f.max_x, f.max_y,
                            f.z, f.height, f.detail_mm, f.patches, f.sure ? "true" : "false", f.face);
                first = false;
                if (std::getenv("D5X_PREVIEW")) // the preview as text, first row on top
                    for (int y = 0; y < f.ph; ++y) {
                        for (int x = 0; x < f.pw; ++x) {
                            const unsigned char v = f.preview[size_t(y) * size_t(f.pw) + size_t(x)];
                            std::fputc(v == 0 ? ' ' : v < 120 ? '#' : '.', stderr);
                        }
                        std::fputc('\n', stderr);
                    }
            }
        }
        std::printf("],\"holes\":[");
        if (ok) {
            bool first = true;
            for (const auto &h : D5X::Toolheads::find_holes(mesh.its)) {
                std::printf("%s{\"pin\":%s,\"through\":%s,\"cx\":%.2f,\"cy\":%.2f,\"zmin\":%.2f,\"zmax\":%.2f,\"d\":%.2f,\"depth\":%.2f,\"thread\":%s,\"minor\":%.2f}", first ? "" : ",", h.pin ? "true" : "false", h.through ? "true" : "false", h.cx, h.cy, h.z_min, h.z_max, h.diameter, h.depth, h.thread ? "true" : "false", h.minor_diameter);
                first = false;
            }
        }
        std::printf("],\"curves\":[");
        if (ok) {
            bool first = true;
            for (const auto &c : D5X::Toolheads::find_curves(mesh.its)) {
                std::printf("%s{\"bbox\":[%.2f,%.2f,%.2f,%.2f],\"zmin\":%.2f,\"zmax\":%.2f,\"area\":%.1f,\"flat\":%.1f}", first ? "" : ",", c.min_x, c.min_y, c.max_x, c.max_y, c.z_min, c.z_max, c.area, c.flattest_deg);
                first = false;
            }
        }
        std::printf("]}");
    }
    std::printf("\n]\n");
    return 0;
}
