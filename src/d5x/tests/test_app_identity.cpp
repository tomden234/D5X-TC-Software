// D5XSlicer (D5X-TC) - minimal self-check of the fork identity, registered with CTest as "d5x_app_identity".
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
//
// Deliberately without a test framework so it builds even when BUILD_TESTS (Catch2) is OFF.
// ORCA_APP_KEY is passed in by src/d5x/CMakeLists.txt from SLIC3R_APP_KEY in version.inc.
#include "d5x/AppIdentity.hpp"
#include "d5x/d5x_core.hpp"

#include <cstdio>
#include <cstring>

#ifndef ORCA_APP_KEY
#error "ORCA_APP_KEY must be defined by the build"
#endif

static int g_failures = 0;

static void check(bool condition, const char *what)
{
    if (!condition) {
        std::fprintf(stderr, "FAILED: %s\n", what);
        ++g_failures;
    } else {
        std::printf("ok: %s\n", what);
    }
}

int main()
{
    const char *name = Slic3r::D5X::DATA_DIR_NAME;

    check(std::strlen(name) > 0, "data folder name is not empty");
    // The whole point of the separate name: never share the data folder with an installed OrcaSlicer.
    check(std::strcmp(name, ORCA_APP_KEY) != 0, "data folder name differs from OrcaSlicer's SLIC3R_APP_KEY");
    // The name is appended to %APPDATA%, ~/Library/Application Support or ~/.config as a single folder.
    check(std::strpbrk(name, "/\\:*?\"<>|") == nullptr, "data folder name is a single, portable folder name");
    check(std::strlen(Slic3r::D5X::module_version()) > 0, "d5x_core links and reports a module version");

    if (g_failures != 0) {
        std::fprintf(stderr, "%d check(s) failed\n", g_failures);
        return 1;
    }
    return 0;
}
