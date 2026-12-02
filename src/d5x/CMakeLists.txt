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

# Self-check of the fork identity (no Catch2 needed, so it also runs when BUILD_TESTS=OFF).
# Run with: ctest --test-dir <build dir> -C Release -R "^d5x_" --output-on-failure
add_executable(d5x_app_identity_test tests/test_app_identity.cpp)
target_link_libraries(d5x_app_identity_test PRIVATE d5x_core)
target_compile_definitions(d5x_app_identity_test PRIVATE "ORCA_APP_KEY=\"${SLIC3R_APP_KEY}\"")
set_target_properties(d5x_app_identity_test PROPERTIES FOLDER "d5x")
add_test(NAME d5x_app_identity COMMAND d5x_app_identity_test)

# ---------------------------------------------------------------------------------------------------
# AP8: tilt slicing and I3 G-code (see docs/d5x/KIPP_SLICING.md)
# d5x_kinematics: 3-PRS bed, RTCP, tilt split - Eigen + nlohmann only, no libslic3r.
add_library(d5x_kinematics STATIC
    kinematics/D5XKinematics.hpp
    kinematics/D5XKinematics.cpp
)
target_include_directories(d5x_kinematics PUBLIC ${CMAKE_CURRENT_SOURCE_DIR}/..)
target_link_libraries(d5x_kinematics PUBLIC Eigen3::Eigen nlohmann_json)
set_target_properties(d5x_kinematics PROPERTIES FOLDER "d5x")

# Tests (no Catch2 needed): ctest --test-dir <build dir> -C Release -R "^d5x_" --output-on-failure
add_executable(d5x_kinematics_test tests/test_kinematics.cpp)
target_link_libraries(d5x_kinematics_test PRIVATE d5x_kinematics)
set_target_properties(d5x_kinematics_test PROPERTIES FOLDER "d5x")
add_test(NAME d5x_kinematics COMMAND d5x_kinematics_test
    ${CMAKE_CURRENT_SOURCE_DIR}/tests/data/kinematics_reference.json
    ${CMAKE_SOURCE_DIR}/resources/d5x/machine/d5x_machine.json)
