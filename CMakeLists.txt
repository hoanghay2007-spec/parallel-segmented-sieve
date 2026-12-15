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

# Benchmark driver. Off by default until V1, V2, V3-S and V3-P are implemented,
# because the driver links against all four.
option(SIEVE_BUILD_BENCHMARK "Build the benchmark driver" OFF)

if(SIEVE_BUILD_BENCHMARK)
    if(NOT CMAKE_BUILD_TYPE AND NOT CMAKE_CONFIGURATION_TYPES)
        set(CMAKE_BUILD_TYPE Release CACHE STRING "Build type" FORCE)
    endif()

    add_executable(benchmark
        benchmarks/benchmark.cpp
        src/common/base_primes.cpp
        src/common/scheduling.cpp
        src/sequential/sequential_sieve.cpp
        src/openmp/openmp_sieve.cpp
        src/segmented/segmented_sieve.cpp
        src/segmented/cache_opt.cpp
    )
    target_link_libraries(benchmark PRIVATE sieve_headers sieve_openmp)

    # Record the actual flags in every result row.
    string(TOUPPER "${CMAKE_BUILD_TYPE}" SIEVE_BUILD_TYPE)
    string(JOIN " " SIEVE_FLAGS
        ${CMAKE_CXX_FLAGS} ${CMAKE_CXX_FLAGS_${SIEVE_BUILD_TYPE}} ${OpenMP_CXX_FLAGS}
    )
    target_compile_definitions(benchmark
        PRIVATE "SIEVE_COMPILER_FLAGS=\"${SIEVE_FLAGS}\""
    )
endif()

message(STATUS "Project: ${PROJECT_NAME}")
message(STATUS "C++ standard: ${CMAKE_CXX_STANDARD}")
message(STATUS "Compiler: ${CMAKE_CXX_COMPILER_ID}")
message(STATUS "OpenMP found: ${OpenMP_CXX_FOUND}")