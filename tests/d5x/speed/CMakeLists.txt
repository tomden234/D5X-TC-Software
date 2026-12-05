# D5XSlicer (D5X-TC) - Catch2 tests of the speed modes (src/d5x/speed).
# License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
# Added by tests/CMakeLists.txt only with D5X_ENABLE=ON and BUILD_TESTS=ON.
# Run: ctest --test-dir <build dir> -C Release -R "^d5x_speed" --output-on-failure

add_executable(d5x_speed_tests test_speed_modes.cpp test_time_estimate.cpp)
target_link_libraries(d5x_speed_tests d5x_speed Catch2::Catch2WithMain)
target_compile_definitions(d5x_speed_tests PRIVATE "D5X_I1_PATH=\"${CMAKE_SOURCE_DIR}/resources/d5x/machine/d5x_machine.json\"")
set_property(TARGET d5x_speed_tests PROPERTY FOLDER "d5x")

add_test(NAME d5x_speed COMMAND d5x_speed_tests)
