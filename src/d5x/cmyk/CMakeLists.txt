# D5X: AP12 CMYK-like colour printing with thin alternating layers (colour model, recipe solver,
# layer planner, cost model, calibration). Added by src/d5x/CMakeLists.txt (only with D5X_ENABLE=ON).
# License: AGPL-3.0.

# Pure C++17 library (JSON input/output uses the header-only nlohmann/json from deps_src).
add_library(d5x_cmyk STATIC
    ColorSpace.hpp
    ColorSpace.cpp
    FilamentSet.hpp
    FilamentSet.cpp
    Recipe.hpp
    Recipe.cpp
    MixModel.hpp
    MixModel.cpp
    RecipeSolver.hpp
    RecipeSolver.cpp
    MixPlanner.hpp
    MixPlanner.cpp
    CostModel.hpp
    CostModel.cpp
    Calibration.hpp
    Calibration.cpp
    DisplayColor.hpp
    DisplayColor.cpp
    OrcaMixedSlots.hpp
    OrcaMixedSlots.cpp
    FullSpectrum.hpp
    FullSpectrum.cpp
    CmykJson.hpp
    CmykJson.cpp
)
# Usage requirements stay PRIVATE: libslic3r already has src/ on its include path (global) and only
# includes d5x/cmyk/MixPlanner.hpp and DisplayColor.hpp (standard library only), so linking d5x_cmyk into libslic3r does not
# change how Orca's own files compile.
set(D5X_CMYK_INCLUDES ${CMAKE_CURRENT_SOURCE_DIR}/../.. ${CMAKE_SOURCE_DIR}/deps_src)
target_include_directories(d5x_cmyk PRIVATE ${D5X_CMYK_INCLUDES})
set_target_properties(d5x_cmyk PROPERTIES FOLDER "d5x")

# The slicer uses the layer planner in ToolOrdering::resolve_mixed_filaments() (one marked hook,
# docs/d5x/UPSTREAM.md). libslic3r uses the keyword signature of target_link_libraries.
if (TARGET libslic3r)
    target_link_libraries(libslic3r PRIVATE d5x_cmyk)
endif ()

# Unit tests (no Catch2 needed): ctest -R "^d5x_cmyk"
add_executable(d5x_cmyk_test tests/test_cmyk.cpp)
target_include_directories(d5x_cmyk_test PRIVATE ${D5X_CMYK_INCLUDES})
target_link_libraries(d5x_cmyk_test PRIVATE d5x_cmyk)
set_target_properties(d5x_cmyk_test PROPERTIES FOLDER "d5x")
add_test(NAME d5x_cmyk COMMAND d5x_cmyk_test)

# Command line tool for the Python tools (test models, calibration, images) and checks without the GUI.
add_executable(d5x_cmyk_cli tools/d5x_cmyk_cli.cpp)
target_include_directories(d5x_cmyk_cli PRIVATE ${D5X_CMYK_INCLUDES})
target_link_libraries(d5x_cmyk_cli PRIVATE d5x_cmyk)
set_target_properties(d5x_cmyk_cli PROPERTIES FOLDER "d5x")
