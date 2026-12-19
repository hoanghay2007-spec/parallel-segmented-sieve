
#include "sieve/segmented.hpp"

#include <cmath>
#include <stdexcept>
#include <vector>
#include <limits>

namespace sieve {

PrimeList generate_base_primes(Limit n) {
    // Project policy: reject N outside the supported Prime range.
   if (n > static_cast<Limit>(
// std::numeric_limits<Prime>::max: lấy giới hạn trực tiếp từ kiểu dữ liệu, k phụ thuộc macro
            std::numeric_limits<Prime>::max())) {
        throw std::invalid_argument(
            "N exceeds the supported Prime range"
    );
}

    // Compute floor(sqrt(n)).
    // Correct the floating-point approximation using integer division.
    Limit limit = static_cast<Limit>(
        std::sqrt(static_cast<long double>(n))
    );

    while (limit + 1 <= n / (limit + 1)) {
        ++limit;
    }

    while (limit > 0 && limit > n / limit) {
        --limit;
    }

    PrimeList primes;

    if (limit < 2) {
        return primes;
    }

    // Handle prime number 2 separately.
    primes.push_back(2);

    if (limit < 3) {
        return primes;
    }

    // Odd-only representation:
    // index i represents the odd number 2*i + 3.
    const std::size_t odd_count =
        static_cast<std::size_t>((limit - 1) / 2);

    // 0: potentially prime, 1: composite.
    std::vector<std::uint8_t> is_composite(odd_count, 0);

    // Sieve only odd candidates.
    for (std::size_t i = 0; i < odd_count; ++i) {
        const Limit p = static_cast<Limit>(2 * i + 3);

        // Stop when p*p would exceed limit.
        // Division avoids multiplication overflow.
        if (p > limit / p) {
            break;
        }

        if (is_composite[i]) {
            continue;
        }

        // Start at p*p. In odd-only index space,
        // the next multiples differ by p positions.
        const std::size_t start =
            static_cast<std::size_t>((p * p - 3) / 2);

        for (std::size_t j = start; j < odd_count; j += p) {
            is_composite[j] = 1;
        }
    }

    // Collect all remaining odd primes.
    for (std::size_t i = 0; i < odd_count; ++i) {
        if (!is_composite[i]) {
            const Limit p = static_cast<Limit>(2 * i + 3);
            primes.push_back(static_cast<Prime>(p));
        }
    }

    return primes;
}

} // namespace sieve
