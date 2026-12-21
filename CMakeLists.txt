cmake_minimum_required(VERSION 3.20)

project(ParallelSegmentedSieve
    VERSION 1.0.0
    DESCRIPTION "Parallel Segmented Sieve using OpenMP"
    LANGUAGES CXX
)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)

find_package(OpenMP REQUIRED)

add_library(sieve_headers INTERFACE)
target_include_directories(sieve_headers
    INTERFACE
        ${PROJECT_SOURCE_DIR}/include
)

add_library(sieve_openmp INTERFACE)
target_link_libraries(sieve_openmp
    INTERFACE
        OpenMP::OpenMP_CXX
)

if(CMAKE_CXX_COMPILER_ID STREQUAL "GNU")
    add_compile_options(-Wall -Wextra -Wpedantic)
endif()

message(STATUS "Project: ${PROJECT_NAME}")
message(STATUS "C++ standard: ${CMAKE_CXX_STANDARD}")
message(STATUS "Compiler: ${CMAKE_CXX_COMPILER_ID}")
message(STATUS "OpenMP found: ${OpenMP_CXX_FOUND}")

# V1/V2: sequential and OpenMP baseline implementations.
add_executable(test_v1_v2
    tests/test_v1_v2.cpp
    src/sequential/sequential_sieve.cpp
    src/openmp/openmp_sieve.cpp
)


target_link_libraries(test_v1_v2 PRIVATE sieve_headers sieve_openmp)

# The same test executable validates both versions against an independent reference.

add_executable(test_base_primes
    tests/test_base_primes.cpp
    src/common/base_primes.cpp
)
target_link_libraries(test_base_primes PRIVATE sieve_headers)

add_executable(test_segmented
    tests/test_segmented.cpp
    src/common/base_primes.cpp
    src/segmented/segmented_sieve.cpp
)
target_link_libraries(test_segmented
    PRIVATE
        sieve_headers
        sieve_openmp
)

add_executable(test_cache_opt
    tests/test_cache_opt.cpp
    src/common/base_primes.cpp
    src/segmented/cache_opt.cpp
)
target_link_libraries(test_cache_opt
    PRIVATE
        sieve_headers
        sieve_openmp
)

# Benchmark driver: compare V1, V2, V3-S, V3-P, Cache-S and Cache-P.
add_executable(sieve_benchmark
    benchmarks/benchmark.cpp
    src/sequential/sequential_sieve.cpp
    src/openmp/openmp_sieve.cpp
    src/common/base_primes.cpp
    src/segmented/segmented_sieve.cpp
    src/segmented/cache_opt.cpp
)

target_link_libraries(sieve_benchmark
    PRIVATE
        sieve_headers
        sieve_openmp
)

# Bat che do kiem tra so OpenMP threads thuc te.
target_compile_definitions(
    sieve_benchmark
    PRIVATE
        SIEVE_REPORT_THREADS
)

enable_testing()
add_test(NAME SequentialAndOpenMPSieve COMMAND test_v1_v2)
add_test(NAME BasePrimes COMMAND test_base_primes)
add_test(NAME SegmentedSieve COMMAND test_segmented)
add_test(NAME CacheSieve COMMAND test_cache_opt)
