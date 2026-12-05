# D5X: speed modes "silent / standard / sport / turbo" of the sidebar (License: AGPL-3.0).
# d5x_speed   the scaling maths (standard library + nlohmann/json, no libslic3r, no wxWidgets)
# Tests: tests/d5x/speed (Catch2) -> ctest -R "^d5x_speed$"
add_library(d5x_speed STATIC SpeedModes.hpp SpeedModes.cpp TimeEstimate.hpp TimeEstimate.cpp)
target_include_directories(d5x_speed PUBLIC ${CMAKE_CURRENT_SOURCE_DIR}/../..)
target_include_directories(d5x_speed SYSTEM PRIVATE ${CMAKE_SOURCE_DIR}/deps_src)
target_compile_features(d5x_speed PUBLIC cxx_std_17)
if (MSVC)
    target_compile_options(d5x_speed PRIVATE /utf-8)
endif ()
set_target_properties(d5x_speed PROPERTIES FOLDER "d5x")

if (TARGET libslic3r_gui)
    target_sources(libslic3r_gui PRIVATE
        ${CMAKE_CURRENT_SOURCE_DIR}/gui/SpeedBar.hpp
        ${CMAKE_CURRENT_SOURCE_DIR}/gui/SpeedBar.cpp
    )
    target_link_libraries(libslic3r_gui d5x_speed)
endif ()
