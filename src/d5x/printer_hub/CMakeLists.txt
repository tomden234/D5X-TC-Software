# D5X: printer hub "Druckerzentrale" (AP2): Moonraker status/WebSocket, webcams, print start,
# anteach assistant with dry run and digital-twin check of every move.
# Added by src/d5x/CMakeLists.txt (only with D5X_ENABLE=ON). License: AGPL-3.0.

# Core without wxWidgets: HTTP/WebSocket client, status model, twin client, anteach data, safety rules.
add_library(d5x_printer_hub STATIC
    HubCore.hpp
    DrawJob.hpp
    HubBridge.hpp
    HubBridge.cpp
    HttpTransport.hpp
    HttpTransport.cpp
    MoonrakerClient.hpp
    MoonrakerClient.cpp
    StatusStream.hpp
    StatusStream.cpp
    TwinClient.hpp
    TwinClient.cpp
    Anteach.hpp
    Anteach.cpp
    SafeMotion.hpp
    SafeMotion.cpp
    Station.hpp
    Station.cpp
)
# Usage requirements stay PRIVATE: libslic3r_gui already has boost, nlohmann_json and src/ (Orca's own
# Moonraker agent uses the same libraries), so linking this library does not change how Orca compiles.
set(D5X_HUB_DEFS "")
if (WIN32)
    set(D5X_HUB_DEFS "WIN32_LEAN_AND_MEAN=" "NOMINMAX")
endif ()
target_include_directories(d5x_printer_hub PRIVATE ${CMAKE_CURRENT_SOURCE_DIR}/../..)
# "nlohmann/json.hpp" as in Orca (deps_src is on libslic3r_gui's include path through admesh)
target_include_directories(d5x_printer_hub SYSTEM PRIVATE ${CMAKE_SOURCE_DIR}/deps_src)
target_link_libraries(d5x_printer_hub PRIVATE boost_libs)
target_compile_definitions(d5x_printer_hub PRIVATE ${D5X_HUB_DEFS})
if (WIN32)
    target_link_libraries(d5x_printer_hub PRIVATE ws2_32 mswsock)
endif ()
set_target_properties(d5x_printer_hub PROPERTIES FOLDER "d5x")

# GUI (tab "Druckerzentrale", anteach dialog): needs Orca's GUI, so it is compiled into libslic3r_gui.
# The tab is added by one hook in src/slic3r/GUI/MainFrame.cpp (docs/d5x/UPSTREAM.md).
if (TARGET libslic3r_gui)
    target_sources(libslic3r_gui PRIVATE
        ${CMAKE_CURRENT_SOURCE_DIR}/gui/HubText.hpp
        ${CMAKE_CURRENT_SOURCE_DIR}/gui/HubText.cpp
        ${CMAKE_CURRENT_SOURCE_DIR}/gui/HubConnection.hpp
        ${CMAKE_CURRENT_SOURCE_DIR}/gui/HubConnection.cpp
        ${CMAKE_CURRENT_SOURCE_DIR}/gui/CameraView.hpp
        ${CMAKE_CURRENT_SOURCE_DIR}/gui/CameraView.cpp
        ${CMAKE_CURRENT_SOURCE_DIR}/gui/AnteachDialog.hpp
        ${CMAKE_CURRENT_SOURCE_DIR}/gui/AnteachDialog.cpp
        ${CMAKE_CURRENT_SOURCE_DIR}/gui/DrawPanel.hpp
        ${CMAKE_CURRENT_SOURCE_DIR}/gui/DrawPanel.cpp
        ${CMAKE_CURRENT_SOURCE_DIR}/gui/BambuInfoPanel.cpp
        ${CMAKE_CURRENT_SOURCE_DIR}/gui/PrinterHubPanel.hpp
        ${CMAKE_CURRENT_SOURCE_DIR}/gui/PrinterHubPanel.cpp
        ${CMAKE_CURRENT_SOURCE_DIR}/gui/PrintDialog.hpp
        ${CMAKE_CURRENT_SOURCE_DIR}/gui/PrintDialog.cpp
        ${CMAKE_CURRENT_SOURCE_DIR}/gui/ServiceDialog.hpp
        ${CMAKE_CURRENT_SOURCE_DIR}/gui/ServiceDialog.cpp
        ${CMAKE_CURRENT_SOURCE_DIR}/gui/TwinAutostart.hpp
        ${CMAKE_CURRENT_SOURCE_DIR}/gui/TwinAutostart.cpp
    )
    target_link_libraries(libslic3r_gui d5x_printer_hub)
endif ()

# Unit tests without printer and without twin (fake transport, local sockets): ctest -R "^d5x_"
add_executable(d5x_printer_hub_test tests/test_printer_hub.cpp)
target_include_directories(d5x_printer_hub_test PRIVATE ${CMAKE_CURRENT_SOURCE_DIR}/../.. ${CMAKE_SOURCE_DIR}/deps_src)
target_link_libraries(d5x_printer_hub_test PRIVATE d5x_printer_hub boost_libs)
target_compile_definitions(d5x_printer_hub_test PRIVATE ${D5X_HUB_DEFS}
    "D5X_I1_PATH=\"${CMAKE_SOURCE_DIR}/resources/d5x/machine/d5x_machine.json\"")
set_target_properties(d5x_printer_hub_test PROPERTIES FOLDER "d5x")
add_test(NAME d5x_printer_hub COMMAND d5x_printer_hub_test)

# Command line tool for the integration tests against the Moonraker mock and the twin service
# (d5x_services/printer_hub/tests/test_integration.py) and for Tom's first tests at the printer.
add_executable(d5x_hub_cli tests/hub_cli.cpp)
target_include_directories(d5x_hub_cli PRIVATE ${CMAKE_CURRENT_SOURCE_DIR}/../.. ${CMAKE_SOURCE_DIR}/deps_src)
target_link_libraries(d5x_hub_cli PRIVATE d5x_printer_hub boost_libs)
target_compile_definitions(d5x_hub_cli PRIVATE ${D5X_HUB_DEFS}
    "D5X_I1_PATH=\"${CMAKE_SOURCE_DIR}/resources/d5x/machine/d5x_machine.json\"")
set_target_properties(d5x_hub_cli PROPERTIES FOLDER "d5x")
