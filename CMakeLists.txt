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


# Kiem thu module Base Primes
add_executable(test_base_primes
    tests/test_base_primes.cpp
    src/common/base_primes.cpp
)

target_link_libraries(test_base_primes
    PRIVATE
        sieve_headers
)


add_executable(test_segmented
    tests/test_segmented.cpp
    src/common/base_primes.cpp
    src/segmented/segmented_sieve.cpp
)

target_link_libraries(test_segmented
    PRIVATE
    sieve_headers
    OpenMP::OpenMP_CXX
)

add_executable(test_cache_opt
    tests/test_cache_opt.cpp
    src/common/base_primes.cpp
    src/segmented/cache_opt.cpp
)

target_link_libraries(test_cache_opt
    PRIVATE
    sieve_headers
    OpenMP::OpenMP_CXX
)

# Enable CTest
enable_testing()

add_test(
    NAME BasePrimes
    COMMAND test_base_primes
)

add_test(
    NAME SegmentedSieve
    COMMAND test_segmented
)

add_test(
    NAME CacheSieve
    COMMAND test_cache_opt
)