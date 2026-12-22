add_executable(j_messen main.cpp ${CMAKE_SOURCE_DIR}/src/d5x/color/tests/nanosvg_impl.cpp)
target_link_libraries(j_messen PRIVATE libslic3r d5x_color)
target_include_directories(j_messen SYSTEM PRIVATE ${CMAKE_SOURCE_DIR}/deps_src)
