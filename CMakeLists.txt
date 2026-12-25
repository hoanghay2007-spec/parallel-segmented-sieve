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
find_package(Python3 COMPONENTS Interpreter REQUIRED)

set(SANITIZER "" CACHE STRING
    "Optional GCC/Clang sanitizer: address, undefined, or address,undefined")

if(SANITIZER)
    if(NOT CMAKE_CXX_COMPILER_ID MATCHES "GNU|Clang")
        message(FATAL_ERROR "SANITIZER=${SANITIZER} is only supported by GCC/Clang")
    endif()
    if(SANITIZER MATCHES "address")
        execute_process(
            COMMAND ${CMAKE_CXX_COMPILER} -print-file-name=libasan.a
            OUTPUT_VARIABLE ASAN_RUNTIME
            OUTPUT_STRIP_TRAILING_WHITESPACE
        )
        if(ASAN_RUNTIME STREQUAL "libasan.a" OR NOT EXISTS "${ASAN_RUNTIME}")
            message(FATAL_ERROR
                "AddressSanitizer runtime is unavailable for ${CMAKE_CXX_COMPILER}. "
                "Install MinGW/Clang sanitizer packages or use a supported Linux toolchain.")
        endif()
    endif()
    if(SANITIZER MATCHES "undefined")
        execute_process(
            COMMAND ${CMAKE_CXX_COMPILER} -print-file-name=libubsan.a
            OUTPUT_VARIABLE UBSAN_RUNTIME
            OUTPUT_STRIP_TRAILING_WHITESPACE
        )
        if(UBSAN_RUNTIME STREQUAL "libubsan.a" OR NOT EXISTS "${UBSAN_RUNTIME}")
            message(FATAL_ERROR
                "UndefinedBehaviorSanitizer runtime is unavailable for ${CMAKE_CXX_COMPILER}. "
                "Install MinGW/Clang sanitizer packages or use a supported Linux toolchain.")
        endif()
    endif()
    add_compile_options(
        -fno-omit-frame-pointer
        -fsanitize=${SANITIZER}
    )
    add_link_options(-fsanitize=${SANITIZER})
endif()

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
    src/common/scheduling.cpp
)


target_link_libraries(test_v1_v2 PRIVATE sieve_headers sieve_openmp)

add_executable(test_v2_domain
    tests/test_v2_domain.cpp
    src/sequential/sequential_sieve.cpp
    src/openmp/openmp_sieve_domain.cpp
    src/common/scheduling.cpp
)
target_link_libraries(test_v2_domain PRIVATE sieve_headers sieve_openmp)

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
    src/common/scheduling.cpp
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
    src/common/scheduling.cpp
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
    src/openmp/openmp_sieve_domain.cpp
    src/common/base_primes.cpp
    src/segmented/segmented_sieve.cpp
    src/segmented/cache_opt.cpp
    src/common/scheduling.cpp
)

target_link_libraries(sieve_benchmark
    PRIVATE
        sieve_headers
        sieve_openmp
)

enable_testing()
add_test(NAME SequentialAndOpenMPSieve COMMAND test_v1_v2)
add_test(NAME OpenMPDomainSieve COMMAND test_v2_domain)
add_test(NAME BasePrimes COMMAND test_base_primes)
add_test(NAME SegmentedSieve COMMAND test_segmented)
add_test(NAME CacheSieve COMMAND test_cache_opt)

# Each smoke test uses a unique temporary output directory, so repeated
# CTest runs never reuse or overwrite a previous CSV.
add_test(
    NAME BenchmarkSmoke
    COMMAND ${Python3_EXECUTABLE}
        ${PROJECT_SOURCE_DIR}/tests/run_benchmark_smoke.py
        --mode benchmark
        --executable $<TARGET_FILE:sieve_benchmark>
)
add_test(
    NAME BenchmarkAnalyzerSmoke
    COMMAND ${Python3_EXECUTABLE}
        ${PROJECT_SOURCE_DIR}/tests/run_benchmark_smoke.py
        --mode analyze
        --executable $<TARGET_FILE:sieve_benchmark>
        --analyzer ${PROJECT_SOURCE_DIR}/benchmarks/analyze_benchmark.py
)

add_test(
    NAME PythonScriptsSyntax
    COMMAND ${Python3_EXECUTABLE} -m py_compile
        ${PROJECT_SOURCE_DIR}/benchmarks/run_benchmarks.py
        ${PROJECT_SOURCE_DIR}/benchmarks/analyze_benchmark.py
        ${PROJECT_SOURCE_DIR}/benchmarks/plot_results.py
        ${PROJECT_SOURCE_DIR}/tests/run_benchmark_smoke.py
        ${PROJECT_SOURCE_DIR}/tests/verify_benchmark_artifacts.py
)
add_test(
    NAME BenchmarkArtifactTriplets
    COMMAND ${Python3_EXECUTABLE}
        ${PROJECT_SOURCE_DIR}/tests/verify_benchmark_artifacts.py
)
add_test(
    NAME BenchmarkRunnerDryRun
    COMMAND ${Python3_EXECUTABLE}
        ${PROJECT_SOURCE_DIR}/benchmarks/run_benchmarks.py
        --executable ${CMAKE_BINARY_DIR}/sieve_benchmark
        --output ${CMAKE_BINARY_DIR}/runner_dry_run.csv
        --sweep segment-bytes --values 16384 32768 65536
        --threads 2 --dry-run
)
add_test(
    NAME AnalyzerRejectsLegacyCSV
    COMMAND ${Python3_EXECUTABLE}
        ${PROJECT_SOURCE_DIR}/tests/run_benchmark_smoke.py
        --mode reject-legacy
        --executable $<TARGET_FILE:sieve_benchmark>
        --analyzer ${PROJECT_SOURCE_DIR}/benchmarks/analyze_benchmark.py
)

add_test(
    NAME AnalyzerRejectsMalformedMetadata
    COMMAND ${Python3_EXECUTABLE}
        ${PROJECT_SOURCE_DIR}/tests/run_benchmark_smoke.py
        --mode metadata-invalid
        --executable $<TARGET_FILE:sieve_benchmark>
        --analyzer ${PROJECT_SOURCE_DIR}/benchmarks/analyze_benchmark.py
)

# A1 - Parallel Vector Dot Product (isolated subproject)
add_subdirectory(a1_dot_product)