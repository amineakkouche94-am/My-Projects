cmake_minimum_required(VERSION 3.8)
project(inspection_sim)
find_package(ament_cmake REQUIRED)
install(DIRECTORY worlds worlds_src maps config launch scenarios DESTINATION share/${PROJECT_NAME})
if(BUILD_TESTING)
  # worlds, map and scenarios must agree (generated from one spec; checked again here)
  find_package(Python3 REQUIRED COMPONENTS Interpreter)
  add_test(NAME worlds_consistent
    COMMAND ${Python3_EXECUTABLE} -m pytest -q ${CMAKE_CURRENT_SOURCE_DIR}/test
    WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR})
endif()
ament_package()
