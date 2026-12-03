# D5X: 5-axis module (AP7): overhang analysis, tilt proposal, orientation, twin verdict, I5 report.
# License: AGPL-3.0, same as OrcaSlicer (see LICENSE.txt).
#
# Two ways to build:
#  1. Inside D5XSlicer (D5X_ENABLE=ON): added by src/d5x/CMakeLists.txt; the GUI links d5x_fiveaxis.
#     The Catch2 tests are built with BUILD_TESTS=ON (ctest -R "^d5x_").
#  2. Standalone (fast, minutes): only Eigen and the vendored Catch2/nlohmann are needed:
#       cmake -S src/d5x/fiveaxis -B build_fiveaxis -DCMAKE_PREFIX_PATH=<deps>/usr/local
#       cmake --build build_fiveaxis --config Release
#       ctest --test-dir build_fiveaxis -C Release --output-on-failure
cmake_minimum_required(VERSION 3.16)

if (CMAKE_SOURCE_DIR STREQUAL CMAKE_CURRENT_SOURCE_DIR)
    project(d5x_fiveaxis_standalone CXX)
    set(CMAKE_CXX_STANDARD 17)
    set(CMAKE_CXX_STANDARD_REQUIRED ON)
    set(D5X_FIVEAXIS_STANDALONE ON)
    get_filename_component(D5X_REPO_ROOT "${CMAKE_CURRENT_SOURCE_DIR}/../../.." ABSOLUTE)
    find_package(Eigen3 REQUIRED)
    if (MSVC)
        add_compile_options(/utf-8 /bigobj /W3)
        add_compile_definitions(_CRT_SECURE_NO_WARNINGS NOMINMAX)
    endif ()
    enable_testing()
    add_subdirectory("${D5X_REPO_ROOT}/tests/catch2" "${CMAKE_BINARY_DIR}/catch2" EXCLUDE_FROM_ALL)
else ()
    set(D5X_FIVEAXIS_STANDALONE OFF)
    set(D5X_REPO_ROOT "${CMAKE_SOURCE_DIR}")
endif ()

add_library(d5x_fiveaxis STATIC
    Geometry.hpp Geometry.cpp
    Machine.hpp Machine.cpp
    Overhang.hpp Overhang.cpp
    PoseSplit.hpp PoseSplit.cpp
    TiltPlanner.hpp TiltPlanner.cpp
    Orient.hpp Orient.cpp
    Twin.hpp Twin.cpp
    Feasibility.hpp Feasibility.cpp
    Report.hpp Report.cpp
    FiveAxis.hpp FiveAxis.cpp
)
# "d5x/fiveaxis/<file>.hpp" from <repo>/src, nlohmann/json.hpp from <repo>/deps_src
target_include_directories(d5x_fiveaxis PUBLIC "${D5X_REPO_ROOT}/src" "${D5X_REPO_ROOT}/deps_src")
target_link_libraries(d5x_fiveaxis PUBLIC Eigen3::Eigen)
if (WIN32)
    target_link_libraries(d5x_fiveaxis PUBLIC ws2_32)
endif ()
set_target_properties(d5x_fiveaxis PROPERTIES FOLDER "d5x")

# Command line front end (twin integration test, images, batch analysis)
add_executable(d5x_fiveaxis_cli cli/d5x_fiveaxis_cli.cpp)
target_link_libraries(d5x_fiveaxis_cli PRIVATE d5x_fiveaxis)
set_target_properties(d5x_fiveaxis_cli PROPERTIES FOLDER "d5x")

# Unit tests (Catch2 v3, vendored in tests/catch2). In the Orca build Catch2 exists with BUILD_TESTS=ON
# (tests/ is added after src/d5x, the alias target is resolved at generate time).
if (D5X_FIVEAXIS_STANDALONE OR BUILD_TESTS)
    add_executable(d5x_fiveaxis_tests tests/test_fiveaxis.cpp)
    target_link_libraries(d5x_fiveaxis_tests PRIVATE d5x_fiveaxis Catch2::Catch2WithMain)
    target_compile_definitions(d5x_fiveaxis_tests PRIVATE
        "D5X_I1_PATH=\"${D5X_REPO_ROOT}/src/d5x/tests/data/d5x_machine_v12_tilt.json\""
        "D5X_I1_FIXED_PATH=\"${D5X_REPO_ROOT}/resources/d5x/machine/d5x_machine.json\"")
    set_target_properties(d5x_fiveaxis_tests PROPERTIES FOLDER "d5x")
    add_test(NAME d5x_fiveaxis COMMAND d5x_fiveaxis_tests)
endif ()
