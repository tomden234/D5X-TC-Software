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

# AP0 only provides the scaffold: d5x_core is not linked into the OrcaSlicer executable yet.
# The first work package that calls into it links it with one marked line, listed in docs/d5x/UPSTREAM.md.

# AP5 (KI-Teileerkennung): write segmentation results into the colour painting and expose that to
# the Python plugin as orca.host.d5x. The files need the GUI (Plater, plugin host), so they are
# compiled into Orca's GUI library instead of d5x_core. Registered by one hook in
# src/slic3r/plugin/host/PluginHost.cpp. NOT BUILT YET (2026-12-02), see AP5 ERGEBNIS.md.
if (TARGET libslic3r_gui)
    target_sources(libslic3r_gui PRIVATE
        ${CMAKE_CURRENT_SOURCE_DIR}/segmentation/SegmentPaint.hpp
        ${CMAKE_CURRENT_SOURCE_DIR}/segmentation/SegmentPaint.cpp
        ${CMAKE_CURRENT_SOURCE_DIR}/plugin/D5XHostBindings.hpp
        ${CMAKE_CURRENT_SOURCE_DIR}/plugin/D5XHostBindings.cpp
    )
endif ()
if (TARGET libslic3r)
    # Self-check of the paint conversion (libslic3r only, no GUI): ctest -R "^d5x_"
    add_executable(d5x_segment_paint_test tests/test_segment_paint.cpp segmentation/SegmentPaint.cpp)
    target_include_directories(d5x_segment_paint_test PRIVATE ${CMAKE_CURRENT_SOURCE_DIR}/..)
    target_link_libraries(d5x_segment_paint_test PRIVATE libslic3r)
    set_target_properties(d5x_segment_paint_test PROPERTIES FOLDER "d5x")
    add_test(NAME d5x_segment_paint COMMAND d5x_segment_paint_test)
endif ()

# Self-check of the fork identity (no Catch2 needed, so it also runs when BUILD_TESTS=OFF).
# Run with: ctest --test-dir <build dir> -C Release -R "^d5x_" --output-on-failure
add_executable(d5x_app_identity_test tests/test_app_identity.cpp)
target_link_libraries(d5x_app_identity_test PRIVATE d5x_core)
target_compile_definitions(d5x_app_identity_test PRIVATE "ORCA_APP_KEY=\"${SLIC3R_APP_KEY}\"")
set_target_properties(d5x_app_identity_test PROPERTIES FOLDER "d5x")
add_test(NAME d5x_app_identity COMMAND d5x_app_identity_test)
