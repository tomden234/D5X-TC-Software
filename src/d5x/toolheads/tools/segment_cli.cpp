// D5XSlicer (DTC) - segment_cli: runs the purpose detection (Segmentation.hpp) over STL files.
// Prints one JSON line per file; with D5X_LABELS_DIR set it also writes <dir>/<name>.labels (one digit
// per input triangle) so the test bench can compare it with its Python reference.
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
#include "d5x/toolheads/Segmentation.hpp"

#include "libslic3r/TriangleMesh.hpp"

#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <string>

int main(int argc, char **argv)
{
    using namespace Slic3r;
    using namespace Slic3r::D5X::Toolheads;
    const char *dir = std::getenv("D5X_LABELS_DIR");
    for (int i = 1; i < argc; ++i) {
        TriangleMesh mesh;
        if (!mesh.ReadSTLFile(argv[i], false)) {
            std::printf("{\"file\":\"%s\",\"ok\":false}\n", argv[i]);
            continue;
        }
        const auto         t0  = std::chrono::steady_clock::now();
        const Segmentation s   = segment(mesh.its);
        const double       ms  = std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now() - t0).count();
        std::printf("{\"file\":\"%s\",\"ok\":true,\"triangles\":%zu,\"ms\":%.1f,\"area\":[", argv[i], s.purpose.size(), ms);
        for (int k = 0; k < PURPOSE_COUNT; ++k)
            std::printf("%s%.2f", k ? "," : "", s.area[k]);
        std::printf("],\"holes\":%zu,\"fillets\":%zu,\"texts\":%zu,\"logos\":%zu,\"finest_stroke\":%.3f}\n", s.holes.size(), s.fillets.size(),
                    s.texts.size(), s.logos.size(), s.finest_stroke());
        if (dir) {
            std::string name = argv[i];
            const auto  cut  = name.find_last_of("/\\");
            if (cut != std::string::npos)
                name = name.substr(cut + 1);
            if (FILE *f = std::fopen((std::string(dir) + "/" + name + ".labels").c_str(), "wb")) {
                for (Purpose p : s.purpose)
                    std::fputc('0' + int(p), f);
                std::fclose(f);
            }
        }
    }
    return 0;
}
