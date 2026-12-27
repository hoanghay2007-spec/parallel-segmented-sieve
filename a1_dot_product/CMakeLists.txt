cmake_minimum_required(VERSION 3.20)

if(CMAKE_SOURCE_DIR STREQUAL CMAKE_CURRENT_SOURCE_DIR)
    project(
        ParallelDotProduct
        VERSION 1.0.0
        DESCRIPTION "A1 - Parallel Vector Dot Product using OpenMP"
        LANGUAGES CXX
    )

    set(CMAKE_CXX_STANDARD 17)
    set(CMAKE_CXX_STANDARD_REQUIRED ON)
    set(CMAKE_CXX_EXTENSIONS OFF)

    find_package(OpenMP REQUIRED)
    find_package(Python3 COMPONENTS Interpreter REQUIRED)

    if(CMAKE_CXX_COMPILER_ID STREQUAL "GNU")
        add_compile_options(-Wall -Wextra -Wpedantic)
    endif()

    enable_testing()
endif()

add_library(a1_dot_product_lib STATIC
    src/dot_product_seq.cpp
    src/dot_product_omp.cpp
)
target_include_directories(a1_dot_product_lib PUBLIC
    ${CMAKE_CURRENT_SOURCE_DIR}/include
)
target_link_libraries(a1_dot_product_lib PUBLIC
    OpenMP::OpenMP_CXX
)

add_executable(a1_dot_product
    src/main.cpp
)
target_link_libraries(a1_dot_product PRIVATE
    a1_dot_product_lib
)

add_executable(test_dot_product
    tests/test_dot_product.cpp
)
target_link_libraries(test_dot_product PRIVATE
    a1_dot_product_lib
)

add_test(NAME A1_DotProductUnit COMMAND test_dot_product)
add_test(
    NAME A1_DotProductBenchmarkSmoke
    COMMAND
        ${Python3_EXECUTABLE}
        ${CMAKE_CURRENT_SOURCE_DIR}/tests/run_a1_smoke.py
        --mode benchmark
        --executable $<TARGET_FILE:a1_dot_product>
)

add_test(
    NAME A1_DotProductAnalyzerSmoke
    COMMAND
        ${Python3_EXECUTABLE}
        ${CMAKE_CURRENT_SOURCE_DIR}/tests/run_a1_smoke.py
        --mode analyze
        --executable $<TARGET_FILE:a1_dot_product>
        --analyzer ${CMAKE_CURRENT_SOURCE_DIR}/benchmarks/analyze_dot_product.py
)

add_test(
    NAME A1_PythonScriptsSyntax
    COMMAND
        ${Python3_EXECUTABLE} -m py_compile
        ${CMAKE_CURRENT_SOURCE_DIR}/tests/run_a1_smoke.py
        ${CMAKE_CURRENT_SOURCE_DIR}/benchmarks/run_benchmark.py
        ${CMAKE_CURRENT_SOURCE_DIR}/benchmarks/analyze_dot_product.py
)

add_test(
    NAME A1_BenchmarkRunnerDryRun
    COMMAND
        ${Python3_EXECUTABLE}
        ${CMAKE_CURRENT_SOURCE_DIR}/benchmarks/run_benchmark.py
        --executable $<TARGET_FILE:a1_dot_product>
        --output ${CMAKE_CURRENT_BINARY_DIR}/a1_dry_run.csv
        --sweep threads
        --values 1 2 4
        --dry-run
)