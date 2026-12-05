# D5X: AP3 theme ("V3 Luftig": off-white, petrol, orange, light and dark). License: AGPL-3.0.
# d5x_theme       colour table and token file reader (standard library + nlohmann/json, no wxWidgets)
# d5x_theme_test  table, token file and contrast checks -> ctest -R "^d5x_theme$"
add_library(d5x_theme STATIC Theme.hpp Theme.cpp)
target_include_directories(d5x_theme PRIVATE ${CMAKE_CURRENT_SOURCE_DIR}/../..)
target_include_directories(d5x_theme SYSTEM PRIVATE ${CMAKE_CURRENT_SOURCE_DIR}/../../../deps_src)
target_compile_features(d5x_theme PRIVATE cxx_std_17)

add_executable(d5x_theme_test tests/test_theme.cpp)
target_include_directories(d5x_theme_test PRIVATE ${CMAKE_CURRENT_SOURCE_DIR}/../..)
target_link_libraries(d5x_theme_test PRIVATE d5x_theme)
if (MSVC)
    target_compile_options(d5x_theme PRIVATE /utf-8)
    target_compile_options(d5x_theme_test PRIVATE /utf-8)
endif ()
set_target_properties(d5x_theme d5x_theme_test PROPERTIES FOLDER "d5x")
add_test(NAME d5x_theme COMMAND d5x_theme_test ${CMAKE_SOURCE_DIR}/resources/d5x/themes/d5x_theme.json)

if (TARGET libslic3r_gui)
    target_sources(libslic3r_gui PRIVATE
        ${CMAKE_CURRENT_SOURCE_DIR}/gui/ColorMode.hpp
        ${CMAKE_CURRENT_SOURCE_DIR}/gui/ColorMode.cpp
        ${CMAKE_CURRENT_SOURCE_DIR}/gui/RestartHint.hpp
        ${CMAKE_CURRENT_SOURCE_DIR}/gui/RestartHint.cpp
        ${CMAKE_CURRENT_SOURCE_DIR}/gui/SidebarLayout.hpp
        ${CMAKE_CURRENT_SOURCE_DIR}/gui/SidebarLayout.cpp
        ${CMAKE_CURRENT_SOURCE_DIR}/gui/SegmentedControl.hpp
        ${CMAKE_CURRENT_SOURCE_DIR}/gui/SegmentedControl.cpp
        ${CMAKE_CURRENT_SOURCE_DIR}/UiScale.hpp
        ${CMAKE_CURRENT_SOURCE_DIR}/gui/WebTheme.hpp
        ${CMAKE_CURRENT_SOURCE_DIR}/gui/WebTheme.cpp
    )
    target_link_libraries(libslic3r_gui d5x_theme)
endif ()
