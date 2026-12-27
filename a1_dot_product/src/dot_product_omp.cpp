#include "dot_product.h"

#include <omp.h>

#include <chrono>
#include <cstddef>
#include <cstdint>
#include <limits>
#include <stdexcept>
#include <vector>

namespace dotprod {

namespace {

using Clock = std::chrono::steady_clock;

double elapsed_ms(Clock::time_point start, Clock::time_point end) {
    return std::chrono::duration<double, std::milli>(end - start).count();
}

void configure_dot_product_schedule(SchedulePolicy policy, int chunk_size) {
    if (chunk_size < 0) {
        throw std::invalid_argument("chunk_size must be >= 0");
    }

    switch (policy) {
        case SchedulePolicy::Static:
            omp_set_schedule(omp_sched_static, chunk_size);
            return;
        case SchedulePolicy::Dynamic:
            omp_set_schedule(omp_sched_dynamic, chunk_size);
            return;
    }

    throw std::invalid_argument("Unknown schedule policy");
}

}  // namespace

double compute_dot_product_omp(
    const double* a,
    const double* b,
    std::size_t n,
    int num_threads,
    SchedulePolicy schedule,
    int chunk_size,
    int& actual_threads_out
) {
    if (n > static_cast<std::size_t>(std::numeric_limits<std::int64_t>::max())) {
        throw std::invalid_argument("Vector size n exceeds supported int64_t OpenMP index range");
    }
    if (num_threads <= 0) {
        throw std::invalid_argument("num_threads must be greater than zero");
    }
    if (chunk_size < 0) {
        throw std::invalid_argument("chunk_size must be >= 0");
    }
    if (schedule != SchedulePolicy::Static && schedule != SchedulePolicy::Dynamic) {
        throw std::invalid_argument("Invalid schedule policy");
    }

    if (n == 0) {
        actual_threads_out = 1;
        return 0.0;
    }
    if (a == nullptr || b == nullptr) {
        throw std::invalid_argument("Input vector pointers must not be null when n > 0");
    }

    configure_dot_product_schedule(schedule, chunk_size);

    const std::int64_t count = static_cast<std::int64_t>(n);
    double sum = 0.0;
    int observed_threads = 1;

    #pragma omp parallel num_threads(num_threads) reduction(+ : sum)
    {
        #pragma omp single nowait
        {
            observed_threads = omp_get_num_threads();
        }

        #pragma omp for schedule(runtime)
        for (std::int64_t i = 0; i < count; ++i) {
            const std::size_t idx = static_cast<std::size_t>(i);
            sum += a[idx] * b[idx];
        }
    }

    actual_threads_out = observed_threads;
    return sum;
}

DotProductResult dot_product_omp(const DotProductConfig& config) {
    validate_dot_product_config(config);

    DotProductResult result;

    // =========================
    // INIT PHASE
    // =========================
    const auto init_start = Clock::now();
    std::vector<double> a;
    std::vector<double> b;
    initialize_vectors(a, b, config.n, config.seed);
    configure_dot_product_schedule(config.schedule, config.chunk_size);
    const auto init_end = Clock::now();
    result.init_ms = elapsed_ms(init_start, init_end);

    // =========================
    // COMPUTE PHASE
    // =========================
    const auto compute_start = Clock::now();
    int observed_threads = 1;
    result.value = compute_dot_product_omp(
        a.data(),
        b.data(),
        config.n,
        config.num_threads,
        config.schedule,
        config.chunk_size,
        observed_threads
    );
    const auto compute_end = Clock::now();

    result.actual_threads = observed_threads;
    result.compute_ms = elapsed_ms(compute_start, compute_end);
    return result;
}

}  // namespace dotprod