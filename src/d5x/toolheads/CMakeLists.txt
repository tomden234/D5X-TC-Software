# D5X: tab "Toolheads" - detail detection, proposals, spool bookkeeping, tool swap; GUI inside
# libslic3r_gui. Hooked into OrcaSlicer by two marked blocks in MainFrame.cpp (docs/d5x/UPSTREAM.md).
# License: AGPL-3.0, same as OrcaSlicer (see LICENSE.txt).

add_library(d5x_toolheads STATIC
    DetailAnalysis.hpp  DetailAnalysis.cpp
    Proposals.hpp       Proposals.cpp
    Relief.hpp          Relief.cpp
    Holes.hpp           Holes.cpp
    Curves.hpp          Curves.cpp
    Segmentation.hpp    Segmentation.cpp
    SpoolCheck.hpp      SpoolCheck.cpp
    SpoolStore.hpp      SpoolStore.cpp
    ToolSwap.hpp        ToolSwap.cpp
    ErrorFix.hpp
)
target_include_directories(d5x_toolheads PUBLIC ${CMAKE_CURRENT_SOURCE_DIR}/../..)
# nlohmann headers are included as <nlohmann/json.hpp> (as in libslic3r)
target_include_directories(d5x_toolheads SYSTEM PUBLIC ${CMAKE_SOURCE_DIR}/deps_src)
target_link_libraries(d5x_toolheads PUBLIC libslic3r)
if (MSVC)
    target_compile_options(d5x_toolheads PRIVATE /utf-8)
endif ()
set_target_properties(d5x_toolheads PROPERTIES FOLDER "d5x")

if (TARGET libslic3r_gui)
    target_sources(libslic3r_gui PRIVATE
        ${CMAKE_CURRENT_SOURCE_DIR}/gui/DetailOverlay.hpp
        ${CMAKE_CURRENT_SOURCE_DIR}/gui/DetailOverlay.cpp
        ${CMAKE_CURRENT_SOURCE_DIR}/gui/DetailPanel.hpp
        ${CMAKE_CURRENT_SOURCE_DIR}/gui/DetailPanel.cpp
        ${CMAKE_CURRENT_SOURCE_DIR}/gui/DetailSwitch.hpp
        ${CMAKE_CURRENT_SOURCE_DIR}/gui/ErrorHelp.hpp
        ${CMAKE_CURRENT_SOURCE_DIR}/gui/ErrorHelp.cpp
        ${CMAKE_CURRENT_SOURCE_DIR}/gui/NozzleFitCheck.hpp
        ${CMAKE_CURRENT_SOURCE_DIR}/gui/NozzleFitCheck.cpp
        ${CMAKE_CURRENT_SOURCE_DIR}/gui/ObjectStrip.hpp
        ${CMAKE_CURRENT_SOURCE_DIR}/gui/ObjectStrip.cpp
        ${CMAKE_CURRENT_SOURCE_DIR}/gui/SpoolBooking.hpp
        ${CMAKE_CURRENT_SOURCE_DIR}/gui/SpoolBooking.cpp
        ${CMAKE_CURRENT_SOURCE_DIR}/gui/ToolheadsBridge.hpp
        ${CMAKE_CURRENT_SOURCE_DIR}/gui/ToolheadsBridge.cpp
        ${CMAKE_CURRENT_SOURCE_DIR}/gui/ToolheadsPanel.hpp
        ${CMAKE_CURRENT_SOURCE_DIR}/gui/ToolheadsPanel.cpp
    )
    target_link_libraries(libslic3r_gui d5x_toolheads)
endif ()

# command line runner of the relief detection (test models)
add_executable(d5x_relief_cli tools/relief_cli.cpp ../tools/nanosvg_impl.cpp)
target_link_libraries(d5x_relief_cli PRIVATE d5x_toolheads libslic3r)
set_target_properties(d5x_relief_cli PROPERTIES FOLDER "d5x" RUNTIME_OUTPUT_DIRECTORY ${CMAKE_BINARY_DIR}/src)
# the same for the purpose detection (compared with the test bench d5x-pruefstand)
add_executable(d5x_segment_cli tools/segment_cli.cpp)
target_link_libraries(d5x_segment_cli PRIVATE d5x_toolheads libslic3r)
set_target_properties(d5x_segment_cli PROPERTIES FOLDER "d5x" RUNTIME_OUTPUT_DIRECTORY ${CMAKE_BINARY_DIR}/src)

# Catch2 tests: ctest -R "^d5x_toolheads$" (tests/ is added after src/d5x, the Catch2 alias target
# is resolved at generate time)
if (BUILD_TESTS)
    add_executable(d5x_toolheads_tests tests/test_toolheads.cpp ../tools/nanosvg_impl.cpp)
    target_link_libraries(d5x_toolheads_tests PRIVATE d5x_toolheads libslic3r Catch2::Catch2WithMain)
    # next to orca-slicer(.exe), where the runtime DLLs of libslic3r are
    set_target_properties(d5x_toolheads_tests PROPERTIES FOLDER "d5x" RUNTIME_OUTPUT_DIRECTORY ${CMAKE_BINARY_DIR}/src)
    add_test(NAME d5x_toolheads COMMAND d5x_toolheads_tests)
endif ()
