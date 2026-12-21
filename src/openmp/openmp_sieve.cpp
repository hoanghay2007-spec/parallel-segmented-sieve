
#include "sieve/openmp.hpp"

#include <chrono>
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <limits>
#include <stdexcept>
#include <vector>

#ifdef SIEVE_REPORT_THREADS
#include <iostream>
#endif

#include <omp.h>

namespace sieve {
namespace {

using Clock = std::chrono::steady_clock;

double elapsed_ms(Clock::time_point start, Clock::time_point end) {
    return std::chrono::duration<double, std::milli>(end - start).count();
}

void validate_openmp_config(const SieveConfig& config) {
    if (config.n > static_cast<Limit>(std::numeric_limits<Prime>::max())) {
        throw std::invalid_argument("N exceeds the supported Prime range");
    }

    if (config.num_threads <= 0) {
        throw std::invalid_argument("num_threads must be greater than zero");
    }

    if (config.v2_mark_chunk_size <= 0) {
        throw std::invalid_argument(
            "v2_mark_chunk_size must be greater than zero"
        );
    }

    if (config.schedule != SchedulePolicy::Static &&
        config.schedule != SchedulePolicy::Dynamic) {
        throw std::invalid_argument("Invalid schedule policy");
    }

    if (config.output_mode != OutputMode::CountOnly &&
        config.output_mode != OutputMode::CollectPrimes) {
        throw std::invalid_argument("Invalid output mode");
    }
}

Limit integer_sqrt(Limit n) {
    if (n < 2) {
        return n;
    }

    Limit r = static_cast<Limit>(std::sqrt(static_cast<double>(n)));

    while ((r + 1) <= n / (r + 1)) {
        ++r;
    }

    while (r > n / r) {
        --r;
    }

    return r;
}

PrimeList generate_odd_base_primes(Limit limit) {
    if (limit < 3) {
        return {};
    }

    const std::size_t odd_count =
        static_cast<std::size_t>((limit - 1) / 2);

    std::vector<std::uint8_t> is_composite(odd_count, 0);

    for (std::size_t i = 0; i < odd_count; ++i) {
        if (is_composite[i]) {
            continue;
        }

        const Limit p = static_cast<Limit>(2) * i + 3;

        if (p > limit / p) {
            break;
        }

        std::size_t idx =
            static_cast<std::size_t>((p * p - 3) / 2);

        const std::size_t step = static_cast<std::size_t>(p);

        for (; idx < odd_count; idx += step) {
            is_composite[idx] = 1;
        }
    }

    PrimeList primes;

    for (std::size_t i = 0; i < odd_count; ++i) {
        if (!is_composite[i]) {
            primes.push_back(static_cast<Prime>(2 * i + 3));
        }
    }

    return primes;
}

} // namespace

SieveResult openmp_sieve(const SieveConfig& config) {
    validate_openmp_config(config);

    SieveResult result;

    if (config.n < 2) {
        return result;
    }

    const bool collect_primes =
        config.output_mode == OutputMode::CollectPrimes;

    // =========================
    // INIT PHASE
    // =========================
    const auto init_start = Clock::now();

    const std::size_t odd_count =
        config.n >= 3
            ? static_cast<std::size_t>((config.n - 1) / 2)
            : 0;

    // Cấp phát và khởi tạo mảng đánh dấu hợp số.
    std::vector<std::uint8_t> is_composite(odd_count, 0);

    // Chuẩn bị buffer riêng cho từng thread nếu cần thu thập số nguyên tố.
    std::vector<PrimeList> thread_primes;

    if (collect_primes) {
        thread_primes.resize(
            static_cast<std::size_t>(config.num_threads)
        );
    }

    // Sinh Base Primes trong Init Phase.
    const Limit sqrt_n = integer_sqrt(config.n);
    const PrimeList odd_base_primes =
        generate_odd_base_primes(sqrt_n);

    const auto init_end = Clock::now();
    result.init_ms = elapsed_ms(init_start, init_end);

    // =========================
    // COMPUTE PHASE
    // =========================
    const auto compute_start = Clock::now();

    const int num_threads = config.num_threads;
    const int chunk_size = config.v2_mark_chunk_size;

    const bool use_static =
        (config.schedule == SchedulePolicy::Static);

    const std::int64_t total_odds =
        static_cast<std::int64_t>(odd_count);

    std::uint64_t odd_prime_count = 0;

#ifdef SIEVE_REPORT_THREADS
    int actual_threads = 1;
#endif

    #pragma omp parallel num_threads(num_threads)
    {
#ifdef SIEVE_REPORT_THREADS
        // Ghi nhận số thread thực tế của team OpenMP.
        #pragma omp single
        {
            actual_threads = omp_get_num_threads();
        }
#endif

        for (Prime base_p : odd_base_primes) {
            const Limit p = base_p;

            const std::size_t start =
                static_cast<std::size_t>((p * p - 3) / 2);

            if (start >= odd_count) {
                continue;
            }

            const std::int64_t steps =
                static_cast<std::int64_t>(
                    (odd_count - 1 - start) / p + 1
                );

            const std::size_t step =
                static_cast<std::size_t>(p);

            if (use_static) {
                #pragma omp for schedule(static, chunk_size)
                for (std::int64_t k = 0; k < steps; ++k) {
                    is_composite[
                        start + static_cast<std::size_t>(k) * step
                    ] = 1;
                }
            } else {
                #pragma omp for schedule(dynamic, chunk_size)
                for (std::int64_t k = 0; k < steps; ++k) {
                    is_composite[
                        start + static_cast<std::size_t>(k) * step
                    ] = 1;
                }
            }
        }

        if (!collect_primes) {
            #pragma omp for reduction(+ : odd_prime_count) schedule(static)
            for (std::int64_t i = 0; i < total_odds; ++i) {
                if (!is_composite[static_cast<std::size_t>(i)]) {
                    ++odd_prime_count;
                }
            }
        } else {
            const int tid = omp_get_thread_num();

            PrimeList& local =
                thread_primes[static_cast<std::size_t>(tid)];

            #pragma omp for schedule(static)
            for (std::int64_t i = 0; i < total_odds; ++i) {
                if (!is_composite[static_cast<std::size_t>(i)]) {
                    local.push_back(
                        static_cast<Prime>(2 * i + 3)
                    );
                }
            }
        }
    }

    // Thêm số nguyên tố 2 và gộp kết quả từ các thread.
    result.count = 1;

    if (collect_primes) {
        std::size_t total_primes = 1;

        for (const auto& local : thread_primes) {
            total_primes += local.size();
        }

        result.primes.reserve(total_primes);
        result.primes.push_back(2);

        for (const auto& local : thread_primes) {
            result.count += local.size();

            result.primes.insert(
                result.primes.end(),
                local.begin(),
                local.end()
            );
        }
    } else {
        result.count += odd_prime_count;
    }

    const auto compute_end = Clock::now();
    result.compute_ms =
        elapsed_ms(compute_start, compute_end);

#ifdef SIEVE_REPORT_THREADS
    // In sau khi kết thúc Compute để không ảnh hưởng compute_ms.
    std::cout << "[OpenMP] Requested threads: " << num_threads
              << ", actual threads: " << actual_threads << '\n';
#endif

    return result;
}

} // namespace sieve
