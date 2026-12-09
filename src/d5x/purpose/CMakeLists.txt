# D5X 1.3-1.5 (Übergabe JETZT 2026-12-09): nozzle/colour per purpose, support interface pairs, tool change events.
# Pure C++17 (no libslic3r, no wx). Linked into the GUI by the Toolheads tab and the preview time line (see
# docs/d5x/ZWECK_DUESEN.md). License: AGPL-3.0, same as OrcaSlicer.
add_library(d5x_purpose STATIC
    Purpose.hpp
    Purpose.cpp
    ToolEvents.hpp
    ToolEvents.cpp
)
target_include_directories(d5x_purpose PUBLIC ${CMAKE_CURRENT_SOURCE_DIR}/../..)
set_target_properties(d5x_purpose PROPERTIES FOLDER "d5x")

add_executable(d5x_tool_events tools/d5x_tool_events.cpp)
target_link_libraries(d5x_tool_events PRIVATE d5x_purpose)
set_target_properties(d5x_tool_events PROPERTIES FOLDER "d5x")

add_executable(d5x_purpose_test tests/test_purpose.cpp)
target_link_libraries(d5x_purpose_test PRIVATE d5x_purpose)
set_target_properties(d5x_purpose_test PROPERTIES FOLDER "d5x")
add_test(NAME d5x_purpose COMMAND d5x_purpose_test)
