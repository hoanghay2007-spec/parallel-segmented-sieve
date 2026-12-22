
#include "sieve/cache_opt.hpp"
#include "sieve/segmented.hpp"

#include <cstdint>
#include <iostream>
#include <stdexcept>
#include <string>
#include <vector>
#include <utility>

using namespace sieve;

// Sieve tham chiếu độc lập.
PrimeList reference_sieve(Limit n) {
    if (n < 2) {
        return {};
    }

    std::vector<bool> composite(
        static_cast<std::size_t>(n + 1), false
    );

    for (Limit p = 2; p <= n / p; ++p) {
        if (composite[static_cast<std::size_t>(p)]) {
            continue;
        }

        for (Limit j = p * p; j <= n; j += p) {
            composite[static_cast<std::size_t>(j)] = true;
        }
    }

    PrimeList primes;

    for (Limit i = 2; i <= n; ++i) {
        if (!composite[static_cast<std::size_t>(i)]) {
            primes.push_back(static_cast<Prime>(i));
        }
    }

    return primes;
}

void require(bool condition, const std::string& message) {
    if (!condition) {
        throw std::runtime_error(message);
    }
}

void check_case(Limit n, std::size_t segment_bytes, int threads = 4) {
    const PrimeList expected = reference_sieve(n);

    for (OutputMode mode : {
        OutputMode::CountOnly,
        OutputMode::CollectPrimes
    }) {
        SieveConfig config;
        config.n = n;
        config.segment_bytes = segment_bytes;
        config.num_threads = threads;
        config.output_mode = mode;

        // Kiểm tra Cache-S.
        const SieveResult cache_serial =
            segmented_sieve_cache_serial(config);

        require(
            cache_serial.count == expected.size(),
            "Cache-S count mismatch: N=" + std::to_string(n)
        );
        require(cache_serial.actual_threads == 1,
                "Cache-S must report one actual thread");

        // Kiểm tra Cache-P với Static/Dynamic và nhiều chunk size.
        for (SchedulePolicy policy : {
            SchedulePolicy::Static,
            SchedulePolicy::Dynamic
        }) {
          for (int chunk : {1, 2, 4, 8}) {
            config.schedule = policy;
            config.v3_segment_chunk_size = chunk;

            const SieveResult cache_parallel =
                segmented_sieve_cache_omp(config);

            require(
                cache_parallel.count == expected.size(),
                "Cache-P count mismatch: N=" + std::to_string(n)
            );
            require(cache_parallel.actual_threads >= 1 &&
                    cache_parallel.actual_threads <= config.num_threads,
                    "Cache-P actual thread count is outside [1, requested]");

            require(
                cache_parallel.count == cache_serial.count,
                "Cache-S and Cache-P count mismatch"
            );

            if (mode == OutputMode::CollectPrimes) {
                require(
                    cache_serial.primes == expected,
                    "Cache-S prime list mismatch"
                );

                require(
                    cache_parallel.primes == expected,
                    "Cache-P prime list mismatch"
                );
            } else {
                require(
                    cache_serial.primes.empty(),
                    "Cache-S CountOnly returned primes"
                );

                require(
                    cache_parallel.primes.empty(),
                    "Cache-P CountOnly returned primes"
                );
            }
          }
        }
    }
}

int main() {
    try {
        const Limit edge_cases[] = {
            0, 1, 2, 3, 4, 5, 8, 9,
            10, 24, 25, 26, 48, 49, 50
        };

        for (Limit n : edge_cases) {
            check_case(n, 4);
        }

        const std::size_t segment_sizes[] = {
            1, 2, 3, 7, 32, 1024, 32768
        };

        for (std::size_t bytes : segment_sizes) {
            check_case(10000, bytes);
        }

        check_case(100000, 32);
        check_case(100000, 1024);
        check_case(1000000, 32768);
        check_case(49, 1);
        check_case(50, 3);
        check_case(100, 7);


        const std::pair<Limit, std::uint64_t> known_answers[] = {
            {0, 0}, {1, 0}, {2, 1}, {3, 2}, {10, 4},
            {97, 25}, {100, 25}, {1000000, 78498}
        };
        for (const auto& item : known_answers) {
            SieveConfig cfg;
            cfg.n = item.first; cfg.segment_bytes = 32768; cfg.num_threads = 12;
            cfg.schedule = SchedulePolicy::Dynamic;
            cfg.output_mode = OutputMode::CollectPrimes;
            const auto got = segmented_sieve_cache_omp(cfg);
            require(got.count == item.second, "Cache-P known-answer count mismatch");
            require(got.primes.size() == item.second, "Cache-P known-answer list-size mismatch");
        }
        for (int threads : {1, 2, 4, 8, 12}) {
            check_case(10000, 1, threads);
            check_case(100000, 32768, threads);
        }

        // Systematic checks immediately before, at and after odd-only
        // segment boundaries for several segment widths.
        for (std::size_t width : {1U, 2U, 7U, 32U}) {
            const Limit boundary = static_cast<Limit>(2 * 3 * width + 3);
            check_case(boundary - 2, width, 8);
            check_case(boundary, width, 8);
            check_case(boundary + 2, width, 8);
        }

        SieveConfig stress;
        stress.n = 100000; stress.segment_bytes = 7; stress.num_threads = 12;
        stress.schedule = SchedulePolicy::Dynamic; stress.v3_segment_chunk_size = 1;
        stress.output_mode = OutputMode::CollectPrimes;
        const auto expected_stress = reference_sieve(stress.n);
        for (int repeat = 0; repeat < 20; ++repeat) {
            require(segmented_sieve_cache_omp(stress).primes == expected_stress,
                    "Cache-P repeated Dynamic stress mismatch");
        }
        auto expect_invalid = [](const SieveConfig& cfg, const std::string& msg) {
            bool thrown = false;
            try { (void)segmented_sieve_cache_omp(cfg); }
            catch (const std::invalid_argument&) { thrown = true; }
            require(thrown, msg);
        };
        SieveConfig invalid;
        invalid.n = 100; invalid.segment_bytes = 0;
        expect_invalid(invalid, "Cache-P must reject segment_bytes=0");
        invalid.segment_bytes = 4; invalid.num_threads = 0;
        expect_invalid(invalid, "Cache-P must reject num_threads=0");
        invalid.num_threads = 4; invalid.v3_segment_chunk_size = 0;
        expect_invalid(invalid, "Cache-P must reject chunk_size=0");
        invalid.v3_segment_chunk_size = 1;
        invalid.schedule = static_cast<SchedulePolicy>(99);
        expect_invalid(invalid, "Cache-P must reject invalid schedule");
        invalid.schedule = SchedulePolicy::Static;
        invalid.output_mode = static_cast<OutputMode>(99);
        expect_invalid(invalid, "Cache-P must reject invalid output mode");

        std::cout << "All Cache Sieve tests passed.\n";
        return 0;
    } catch (const std::exception& e) {
        std::cerr << "TEST FAILED: " << e.what() << '\n';
        return 1;
    }
}
