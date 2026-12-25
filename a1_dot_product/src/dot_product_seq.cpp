#include "dot_product.h"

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

std::uint64_t splitmix64(std::uint64_t x) {
    x += 0x9E3779B97F4A7C15ULL;
    x = (x ^ (x >> 30)) * 0xBF58476D1CE4E5B9ULL;
    x = (x ^ (x >> 27)) * 0x94D049BB133111EBULL;
    return x ^ (x >> 31);
}

}  // namespace

void validate_dot_product_config(const DotProductConfig& config) {
    if (config.n > static_cast<std::size_t>(std::numeric_limits<std::int64_t>::max())) {
        throw std::invalid_argument("Vector size n exceeds supported int64_t OpenMP index range");
    }

    if (config.num_threads <= 0) {
        throw std::invalid_argument("num_threads must be greater than zero");
    }

    if (config.chunk_size < 0) {
        throw std::invalid_argument("chunk_size must be >= 0 (0 means OpenMP default)");
    }

    if (config.schedule != SchedulePolicy::Static &&
        config.schedule != SchedulePolicy::Dynamic) {
        throw std::invalid_argument("Invalid schedule policy");
    }
}

void initialize_vectors(
    std::vector<double>& a,
    std::vector<double>& b,
    std::size_t n,
    std::uint64_t seed
) {
    a.resize(n);
    b.resize(n);

    constexpr double kInv65536 = 1.0 / 65536.0;
    for (std::size_t i = 0; i < n; ++i) {
        const std::uint64_t h = splitmix64(static_cast<std::uint64_t>(i) ^ (seed * 0x9E3779B97F4A7C15ULL));
        a[i] = 0.25 + static_cast<double>(h & 0xFFFFULL) * kInv65536;
        b[i] = 0.25 + static_cast<double>((h >> 16) & 0xFFFFULL) * kInv65536;
    }
}

double compute_dot_product_seq(const double* a, const double* b, std::size_t n) {
    if (n == 0) {
        return 0.0;
    }
    if (a == nullptr || b == nullptr) {
        throw std::invalid_argument("Input vector pointers must not be null when n > 0");
    }

    double sum = 0.0;
    for (std::size_t i = 0; i < n; ++i) {
        sum += a[i] * b[i];
    }
    return sum;
}

long double compute_dot_product_reference(const double* a, const double* b, std::size_t n) {
    if (n == 0) {
        return 0.0L;
    }
    if (a == nullptr || b == nullptr) {
        throw std::invalid_argument("Input vector pointers must not be null when n > 0");
    }

    // Kahan compensated summation tren long double de giam thieu sai so lam tron.
    long double sum = 0.0L;
    long double compensation = 0.0L;
    for (std::size_t i = 0; i < n; ++i) {
        const long double prod =
            static_cast<long double>(a[i]) * static_cast<long double>(b[i]);
        const long double y = prod - compensation;
        const long double t = sum + y;
        compensation = (t - sum) - y;
        sum = t;
    }
    return sum;
}

DotProductResult dot_product_seq(const DotProductConfig& config) {
    validate_dot_product_config(config);

    DotProductResult result;
    result.actual_threads = 1;

    // =========================
    // INIT PHASE
    // =========================
    const auto init_start = Clock::now();
    std::vector<double> a;
    std::vector<double> b;
    initialize_vectors(a, b, config.n, config.seed);
    const auto init_end = Clock::now();
    result.init_ms = elapsed_ms(init_start, init_end);

    // =========================
    // COMPUTE PHASE
    // =========================
    const auto compute_start = Clock::now();
    result.value = compute_dot_product_seq(a.data(), b.data(), config.n);
    const auto compute_end = Clock::now();
    result.compute_ms = elapsed_ms(compute_start, compute_end);

    return result;
}

}  // namespace dotprod