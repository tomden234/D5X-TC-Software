# D5X: D5XSlicer (DTC) extension modules.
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
# AP7: 5-axis module (algorithms, CLI, tests). The GUI tab (src/d5x/gui) is compiled into libslic3r_gui
# by a marked hook in src/slic3r/CMakeLists.txt (see docs/d5x/UPSTREAM.md).
add_subdirectory(fiveaxis)
# AP3: theme colours and their hooks.
add_subdirectory(theme)
# Speed modes of the sidebar (scaling maths, GUI bar, tests in tests/d5x/speed).
add_subdirectory(speed)
# 1.3-1.5 (12-09): nozzle and colour per purpose, support interface pairs, tool change events.
add_subdirectory(purpose)
if (TARGET libslic3r_gui)
    target_link_libraries(libslic3r_gui d5x_purpose)
endif ()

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
    add_executable(d5x_segment_paint_test tests/test_segment_paint.cpp segmentation/SegmentPaint.cpp tools/nanosvg_impl.cpp)
    target_include_directories(d5x_segment_paint_test PRIVATE ${CMAKE_CURRENT_SOURCE_DIR}/..)
    target_link_libraries(d5x_segment_paint_test PRIVATE libslic3r)
    set_target_properties(d5x_segment_paint_test PROPERTIES FOLDER "d5x" RUNTIME_OUTPUT_DIRECTORY ${CMAKE_BINARY_DIR}/src)
    add_test(NAME d5x_segment_paint COMMAND d5x_segment_paint_test)
endif ()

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
# ---------------------------------------------------------------------------------------------------
# AP8: tilt slicing and I3 G-code (see docs/d5x/KIPP_SLICING.md)
# d5x_kinematics: 3-PRS bed, RTCP, tilt split - Eigen + nlohmann only, no libslic3r.
add_library(d5x_kinematics STATIC
    kinematics/D5XKinematics.hpp
    kinematics/D5XKinematics.cpp
)
target_include_directories(d5x_kinematics PUBLIC ${CMAKE_CURRENT_SOURCE_DIR}/..)
# nlohmann headers are included as "nlohmann/json.hpp" (as in libslic3r)
target_include_directories(d5x_kinematics SYSTEM PUBLIC ${CMAKE_SOURCE_DIR}/deps_src)
target_link_libraries(d5x_kinematics PUBLIC Eigen3::Eigen nlohmann_json)
set_target_properties(d5x_kinematics PROPERTIES FOLDER "d5x")

# AP10: dynamic tilting - smooth angle profiles over the print time (Eigen + nlohmann only, no libslic3r).
add_library(d5x_dynamics STATIC
    dynamics/TiltDynamics.hpp
    dynamics/TiltDynamics.cpp
)
target_link_libraries(d5x_dynamics PUBLIC d5x_kinematics)
set_target_properties(d5x_dynamics PROPERTIES FOLDER "d5x")

# d5x_tilt: tilted regions, Orca run per region, twin client, I3 writer (links libslic3r).
add_library(d5x_tilt STATIC
    tilt/TiltPlan.hpp
    tilt/TiltPlan.cpp
    tilt/TiltGeometry.hpp
    tilt/TiltGeometry.cpp
    tilt/OrcaRegionRunner.hpp
    tilt/OrcaRegionRunner.cpp
    tilt/TwinClient.hpp
    tilt/TwinClient.cpp
    tilt/TiltSlicer.hpp
    tilt/TiltSlicer.cpp
    tilt/TestModels.hpp
)
target_link_libraries(d5x_tilt PUBLIC d5x_kinematics d5x_dynamics libslic3r boost_headeronly libcurl nlohmann_json)
target_compile_definitions(d5x_tilt PUBLIC -DBOOST_ALL_NO_LIB -DBOOST_USE_WINAPI_VERSION=0x602 -DBOOST_SYSTEM_USE_UTF8)
set_target_properties(d5x_tilt PROPERTIES FOLDER "d5x")

# Executables that link libslic3r go next to orca-slicer(.exe), where its runtime DLLs are.
set(D5X_RUNTIME_DIR ${CMAKE_BINARY_DIR}/src)

add_executable(d5x_tilt_slice tools/d5x_tilt_slice.cpp tools/nanosvg_impl.cpp)
target_link_libraries(d5x_tilt_slice PRIVATE d5x_tilt OpenSSL::SSL OpenSSL::Crypto)
target_compile_definitions(d5x_tilt_slice PRIVATE "D5X_SOURCE_RESOURCES=\"${CMAKE_SOURCE_DIR}/resources\"")
set_target_properties(d5x_tilt_slice PROPERTIES FOLDER "d5x" RUNTIME_OUTPUT_DIRECTORY ${D5X_RUNTIME_DIR})

# Tests (no Catch2 needed): ctest --test-dir <build dir> -C Release -R "^d5x_" --output-on-failure
add_executable(d5x_kinematics_test tests/test_kinematics.cpp)
target_link_libraries(d5x_kinematics_test PRIVATE d5x_kinematics)
set_target_properties(d5x_kinematics_test PROPERTIES FOLDER "d5x")
# The tilt modules are tested with the archived tilting machine (v12) and once with the current fixed bed.
add_test(NAME d5x_kinematics COMMAND d5x_kinematics_test
    ${CMAKE_CURRENT_SOURCE_DIR}/tests/data/kinematics_reference.json
    ${CMAKE_CURRENT_SOURCE_DIR}/tests/data/d5x_machine_v12_tilt.json
    ${CMAKE_SOURCE_DIR}/resources/d5x/machine/d5x_machine.json)

add_executable(d5x_dynamics_test tests/test_dynamics.cpp)
target_link_libraries(d5x_dynamics_test PRIVATE d5x_dynamics)
set_target_properties(d5x_dynamics_test PROPERTIES FOLDER "d5x")
add_test(NAME d5x_dynamics COMMAND d5x_dynamics_test
    ${CMAKE_CURRENT_SOURCE_DIR}/tests/data/d5x_machine_v12_tilt.json
    ${CMAKE_CURRENT_SOURCE_DIR}/tests/data/d5x_tilt_limits_v12.json)

add_executable(d5x_tilt_test tests/test_tilt.cpp tools/nanosvg_impl.cpp)
target_link_libraries(d5x_tilt_test PRIVATE d5x_tilt OpenSSL::SSL OpenSSL::Crypto)
target_compile_definitions(d5x_tilt_test PRIVATE "D5X_SOURCE_RESOURCES=\"${CMAKE_SOURCE_DIR}/resources\"")
set_target_properties(d5x_tilt_test PROPERTIES FOLDER "d5x" RUNTIME_OUTPUT_DIRECTORY ${D5X_RUNTIME_DIR})
add_test(NAME d5x_tilt COMMAND d5x_tilt_test
    ${CMAKE_CURRENT_SOURCE_DIR}/tests/data/d5x_machine_v12_tilt.json
    ${CMAKE_CURRENT_SOURCE_DIR}/tests/data/d5x_settings_0.20mm_pla.json)
# AP2 (printer hub "Druckerzentrale"): core library, GUI sources for libslic3r_gui, tests.
add_subdirectory(printer_hub)

# Tab "Toolheads": eight tools, nozzles, spools, detail detection (src/d5x/toolheads).
add_subdirectory(toolheads)

# German D5X texts. resources/i18n/<language>/OrcaSlicer.mo is a build result, written by tools/build_translations.py
# from OrcaSlicer's .po files and resources/d5x/i18n/de.json. build_win.bat ran the script, a build started in
# another way (cmake --build, Visual Studio) did not: the German interface then kept the texts of an older run and
# showed the newer ones in English (Tom 2026-12-20). So every build of the D5X tree runs it, about two seconds.
if (Python3_EXECUTABLE)
    add_custom_target(d5x_translations ALL
        COMMAND ${Python3_EXECUTABLE} ${CMAKE_SOURCE_DIR}/src/d5x/tools/build_translations.py --lenient
        WORKING_DIRECTORY ${CMAKE_SOURCE_DIR}
        COMMENT "D5X: translation catalogs with the German D5X texts"
        VERBATIM)
    set_target_properties(d5x_translations PROPERTIES FOLDER "d5x")
else ()
    message(WARNING "D5X: no Python found, run src/d5x/tools/build_translations.py by hand for the German D5X texts")
endif ()
