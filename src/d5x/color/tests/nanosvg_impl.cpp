// D5XSlicer (D5X-TC) - the header-only nanosvg implementation for D5X executables that link libslic3r.
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
// libslic3r's SVG/emboss objects reference nanosvg; each executable has to provide the implementation
// exactly once (same pattern as OrcaSlicer_profile_validator.cpp and the Orca test mains).
#define NANOSVG_IMPLEMENTATION
#include "nanosvg/nanosvg.h"
#define NANOSVGRAST_IMPLEMENTATION
#include "nanosvg/nanosvgrast.h"
