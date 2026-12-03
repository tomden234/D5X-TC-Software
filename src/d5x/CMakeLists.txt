# D5X: D5XSlicer (D5X-TC) extension modules.
# Added by the top-level CMakeLists.txt only when D5X_ENABLE=ON. With D5X_ENABLE=OFF (the default)
# nothing in this directory is configured and the build stays identical to upstream OrcaSlicer.
# License: AGPL-3.0, same as OrcaSlicer (see LICENSE.txt).

add_library(d5x_core STATIC
    AppIdentity.hpp
    d5x_core.hpp
    d5x_core.cpp
)

# Headers are included as "d5x/<file>.hpp". <repo>/src is already a global include directory
# (top-level CMakeLists.txt: include_directories(SYSTEM ${LIBDIR})); this makes the target self-contained.
target_include_directories(d5x_core PUBLIC ${CMAKE_CURRENT_SOURCE_DIR}/..)
set_target_properties(d5x_core PROPERTIES FOLDER "d5x")

# AP4: colour tools (algorithm library, tests, demo CLI; GUI dialog and painting bridge inside the GUI build).
add_subdirectory(color)

# AP0 only provides the scaffold: d5x_core is not linked into the OrcaSlicer executable yet.
# The first work package that calls into it links it with one marked line, listed in docs/d5x/UPSTREAM.md.

# Self-check of the fork identity (no Catch2 needed, so it also runs when BUILD_TESTS=OFF).
# Run with: ctest --test-dir <build dir> -C Release -R "^d5x_" --output-on-failure
add_executable(d5x_app_identity_test tests/test_app_identity.cpp)
target_link_libraries(d5x_app_identity_test PRIVATE d5x_core)
target_compile_definitions(d5x_app_identity_test PRIVATE "ORCA_APP_KEY=\"${SLIC3R_APP_KEY}\"")
set_target_properties(d5x_app_identity_test PROPERTIES FOLDER "d5x")
add_test(NAME d5x_app_identity COMMAND d5x_app_identity_test)

# AP12 (CMYK-like colour printing): colour model, recipes, layer planner (linked into libslic3r), tests, CLI.
add_subdirectory(cmyk)
# ---------------------------------------------------------------------------------------------------
# AP11: multi-nozzle slicing (different nozzle sizes in one print), see docs/d5x/MEHRDUESEN.md.
# Pure C++17, no libslic3r types: libslic3r links it (src/libslic3r/CMakeLists.txt, # D5X: hook) and
# calls it from the D5X hooks in PrintObject.cpp / Print.cpp through multinozzle/OrcaAdapter.hpp.
add_library(d5x_multinozzle STATIC
    multinozzle/MultiNozzle.hpp
    multinozzle/MultiNozzle.cpp
    multinozzle/ToolSequence.hpp
    multinozzle/ToolSequence.cpp
    multinozzle/GCodeTrace.hpp
    multinozzle/GCodeTrace.cpp
    multinozzle/OrcaAdapter.hpp
)
target_include_directories(d5x_multinozzle PUBLIC ${CMAKE_CURRENT_SOURCE_DIR}/..)
set_target_properties(d5x_multinozzle PROPERTIES FOLDER "d5x")

# Report tool: tool changes, layer plan, height rule and change cost of a G-code file (JSON).
add_executable(d5x_multinozzle_report tools/d5x_multinozzle_report.cpp)
target_link_libraries(d5x_multinozzle_report PRIVATE d5x_multinozzle)
set_target_properties(d5x_multinozzle_report PROPERTIES FOLDER "d5x")
# The Catch2 tests are in tests/d5x/multinozzle (they need Orca's test fixtures and Catch2).
