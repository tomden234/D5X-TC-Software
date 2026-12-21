# D5X: AP4 colour tools (colour editor for 8 tools, colour reduction, island merging, tool change
# estimate, mixed colour recipes). License: AGPL-3.0.
#
# d5x_color            algorithms, C++17 standard library + nlohmann/json only (unit tested without OrcaSlicer)
# d5x_color_testmodels procedural test models (minifigure, gradient vase, cube with patch)
# d5x_color_test       unit tests            -> ctest -R "^d5x_color$"
# d5x_color_demo       CLI: runs the pipeline on the test models and writes JSON for the report images
# PaintingBridge       OrcaSlicer painting <-> labelled mesh, 3MF metadata, mixed slots (needs libslic3r)
# gui/                 colour tools dialog (needs libslic3r_gui), registered by one marked hook in MainFrame.cpp
#
# The directory can also be configured on its own (only the parts without OrcaSlicer targets), e.g. for a
# quick test build: a CMake project with add_subdirectory(<repo>/src/d5x/color color).
cmake_minimum_required(VERSION 3.13)

set(D5X_DEPS_SRC "${CMAKE_CURRENT_SOURCE_DIR}/../../../deps_src" CACHE PATH "OrcaSlicer deps_src (nlohmann/json)")

add_library(d5x_color STATIC
    ColorSpace.hpp      ColorSpace.cpp
    ColorReduction.hpp  ColorReduction.cpp
    ImportColours.hpp
    LabeledMesh.hpp     LabeledMesh.cpp
    ToolChanges.hpp     ToolChanges.cpp
    IslandMerge.hpp     IslandMerge.cpp
    MixRecipe.hpp       MixRecipe.cpp
    ColorPlan.hpp       ColorPlan.cpp
    ColorJson.hpp       ColorJson.cpp
)
# Headers are included as "d5x/color/<file>.hpp" (<repo>/src). Inside the OrcaSlicer build <repo>/src is a
# global include directory already, so nothing is propagated to the consumers there: changing the compile
# flags of libslic3r_gui would rebuild all of it.
if (TARGET libslic3r)
    set(D5X_COLOR_USAGE PRIVATE)
else ()
    set(D5X_COLOR_USAGE PUBLIC)
endif ()
target_include_directories(d5x_color ${D5X_COLOR_USAGE} ${CMAKE_CURRENT_SOURCE_DIR}/../..)
target_include_directories(d5x_color SYSTEM PRIVATE ${D5X_DEPS_SRC})
target_compile_features(d5x_color ${D5X_COLOR_USAGE} cxx_std_17)
if (MSVC)
    target_compile_options(d5x_color PRIVATE /utf-8)
endif ()
set_target_properties(d5x_color PROPERTIES FOLDER "d5x")

add_library(d5x_color_testmodels STATIC testmodels/TestModels.hpp testmodels/TestModels.cpp)
target_link_libraries(d5x_color_testmodels PUBLIC d5x_color)
target_include_directories(d5x_color_testmodels PRIVATE ${CMAKE_CURRENT_SOURCE_DIR}/../..)
if (MSVC)
    target_compile_options(d5x_color_testmodels PRIVATE /utf-8)
endif ()
set_target_properties(d5x_color_testmodels PROPERTIES FOLDER "d5x")

add_executable(d5x_color_test tests/test_color.cpp)
target_link_libraries(d5x_color_test PRIVATE d5x_color d5x_color_testmodels)
if (MSVC)
    target_compile_options(d5x_color_test PRIVATE /utf-8)
endif ()
set_target_properties(d5x_color_test PROPERTIES FOLDER "d5x")
add_test(NAME d5x_color COMMAND d5x_color_test)

add_executable(d5x_color_demo tools/d5x_color_demo.cpp)
target_link_libraries(d5x_color_demo PRIVATE d5x_color d5x_color_testmodels)
target_include_directories(d5x_color_demo SYSTEM PRIVATE ${D5X_DEPS_SRC})
if (MSVC)
    target_compile_options(d5x_color_demo PRIVATE /utf-8)
endif ()
set_target_properties(d5x_color_demo PROPERTIES FOLDER "d5x")

# Parts that need OrcaSlicer (only inside the full D5X_ENABLE build).
if (TARGET libslic3r)
    # Self-check of the painting bridge against real OrcaSlicer objects (TriangleSelector, 3MF).
    add_executable(d5x_color_bridge_test tests/test_painting_bridge.cpp PaintingBridge.hpp PaintingBridge.cpp tests/nanosvg_impl.cpp)
    target_link_libraries(d5x_color_bridge_test PRIVATE libslic3r d5x_color d5x_color_testmodels)
    # next to orca-slicer(.exe), where the runtime DLLs of libslic3r are
    set_target_properties(d5x_color_bridge_test PROPERTIES FOLDER "d5x" RUNTIME_OUTPUT_DIRECTORY ${CMAKE_BINARY_DIR}/src)
    add_test(NAME d5x_color_bridge COMMAND d5x_color_bridge_test)
endif ()
if (TARGET libslic3r_gui)
    target_sources(libslic3r_gui PRIVATE
        ${CMAKE_CURRENT_SOURCE_DIR}/PaintingBridge.hpp
        ${CMAKE_CURRENT_SOURCE_DIR}/PaintingBridge.cpp
        ${CMAKE_CURRENT_SOURCE_DIR}/gui/ColorToolsDialog.hpp
        ${CMAKE_CURRENT_SOURCE_DIR}/gui/ColorToolsDialog.cpp
        ${CMAKE_CURRENT_SOURCE_DIR}/gui/ImportColoursDialog.hpp
        ${CMAKE_CURRENT_SOURCE_DIR}/gui/ImportColoursDialog.cpp
    )
    target_link_libraries(libslic3r_gui d5x_color)
endif ()
