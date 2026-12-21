#include "sieve/sequential.hpp"

#include <chrono>
#include <cstddef>
#include <cstdint>
#include <limits>
#include <stdexcept>
#include <vector>

namespace sieve {
namespace {

using Clock = std::chrono::steady_clock;

double elapsed_ms(Clock::time_point start, Clock::time_point end) {
    return std::chrono::duration<double, std::milli>(end - start).count();
}

void validate_sequential_config(const SieveConfig& config) {
    if (config.n > static_cast<Limit>(std::numeric_limits<Prime>::max())) {
        throw std::invalid_argument("N exceeds the supported Prime range");
    }

    if (config.output_mode != OutputMode::CountOnly &&
        config.output_mode != OutputMode::CollectPrimes) {
        throw std::invalid_argument("Invalid output mode");
    }
}

}

SieveResult sequential_sieve(const SieveConfig& config) {
    validate_sequential_config(config);

    SieveResult result;

    if (config.n < 2) {
        return result;
    }

    const bool collect_primes =
        config.output_mode == OutputMode::CollectPrimes;

    const auto init_start = Clock::now();

    const std::size_t odd_count =
        config.n >= 3
            ? static_cast<std::size_t>((config.n - 1) / 2)
            : 0;

    std::vector<std::uint8_t> is_composite(odd_count, 0);

    const auto init_end = Clock::now();
    result.init_ms = elapsed_ms(init_start, init_end);

    const auto compute_start = Clock::now();

    for (std::size_t i = 0; i < odd_count; ++i) {
        if (is_composite[i]) {
            continue;
        }

        const Limit p = static_cast<Limit>(2) * i + 3;

        if (p > config.n / p) {
            break;
        }

        // Bắt đầu đánh dấu từ p * p; bước nhảy trong mảng odd-only là p.
        std::size_t idx = static_cast<std::size_t>((p * p - 3) / 2);
        const std::size_t step = static_cast<std::size_t>(p);

        for (; idx < odd_count; idx += step) {
            is_composite[idx] = 1;
        }
    }

    result.count = 1;
    if (collect_primes) {
        result.primes.push_back(2);
    }

    for (std::size_t i = 0; i < odd_count; ++i) {
        if (!is_composite[i]) {
            ++result.count;
            if (collect_primes) {
                result.primes.push_back(static_cast<Prime>(2 * i + 3));
            }
        }
    }

    const auto compute_end = Clock::now();
    result.compute_ms = elapsed_ms(compute_start, compute_end);

    return result;
}

}