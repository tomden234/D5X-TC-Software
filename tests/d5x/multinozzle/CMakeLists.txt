# D5XSlicer (D5X-TC) - AP11 Catch2 tests of the multi-nozzle module (src/d5x/multinozzle).
# License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
# Added by tests/CMakeLists.txt only with D5X_ENABLE=ON and BUILD_TESTS=ON.
# Run: ctest --test-dir <build dir> -C Release -R "^d5x_multinozzle" --output-on-failure
#  or: <build dir>/tests/d5x/multinozzle/Release/d5x_multinozzle_tests.exe [tag]

add_executable(d5x_multinozzle_tests
    test_layer_plan.cpp
    test_tool_sequence.cpp
    test_gcode_trace.cpp
    test_multinozzle_print.cpp
    mn_test_models.hpp
    mn_test_models.cpp
    nanosvg_impl.cpp
    # Orca's print fixtures (mesh(), gcode(), ...), shared with tests/fff_print.
    ${CMAKE_SOURCE_DIR}/tests/fff_print/test_helpers.cpp
    ${CMAKE_SOURCE_DIR}/tests/fff_print/test_helpers.hpp
)
target_include_directories(d5x_multinozzle_tests PRIVATE ${CMAKE_SOURCE_DIR}/tests/fff_print)
target_link_libraries(d5x_multinozzle_tests test_common libslic3r d5x_multinozzle Catch2::Catch2WithMain)
target_compile_definitions(d5x_multinozzle_tests PRIVATE "D5X_PROFILES_DIR=R\"(${CMAKE_SOURCE_DIR}/resources/profiles/D5X)\"")
if (SLIC3R_PCH AND NOT SLIC3R_SYNTAXONLY)
    add_precompiled_header(d5x_multinozzle_tests ${CMAKE_SOURCE_DIR}/src/libslic3r/pchheader.hpp FORCEINCLUDE)
endif ()
set_property(TARGET d5x_multinozzle_tests PROPERTY FOLDER "d5x")

orcaslicer_copy_test_dlls(d5x_multinozzle_tests)

# One CTest entry named d5x_* (found by ctest -R "^d5x_"), the comparison report goes to the build dir.
add_test(NAME d5x_multinozzle COMMAND d5x_multinozzle_tests)
set_tests_properties(d5x_multinozzle PROPERTIES
    ENVIRONMENT "D5X_MN_REPORT_DIR=${CMAKE_CURRENT_BINARY_DIR}/report"
    TIMEOUT 1800)
