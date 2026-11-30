cmake_minimum_required(VERSION 3.20)

project(ParallelSegmentedSieve
    VERSION 1.0.0
    DESCRIPTION "Parallel Segmented Sieve using OpenMP"
    LANGUAGES CXX
)

# C++ standard
set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)

# OpenMP
find_package(OpenMP REQUIRED)

# Header directory
include_directories(${PROJECT_SOURCE_DIR}/include)

# Common interface library
add_library(sieve_headers INTERFACE)

target_include_directories(sieve_headers
    INTERFACE
        ${PROJECT_SOURCE_DIR}/include
)

# OpenMP dependency for modules that use OpenMP
add_library(sieve_openmp INTERFACE)

target_link_libraries(sieve_openmp
    INTERFACE
        OpenMP::OpenMP_CXX
)

# Compiler warnings
if(CMAKE_CXX_COMPILER_ID STREQUAL "GNU")
    add_compile_options(
        -Wall
        -Wextra
        -Wpedantic
    )
endif()

message(STATUS "Project: ${PROJECT_NAME}")
message(STATUS "C++ standard: ${CMAKE_CXX_STANDARD}")
message(STATUS "Compiler: ${CMAKE_CXX_COMPILER_ID}")
message(STATUS "OpenMP found: ${OpenMP_CXX_FOUND}")