
#include "sieve/segmented.hpp"

#include <cstdint>
#include <iostream>
#include <stdexcept>
#include <string>
#include <vector>

using namespace sieve;

// Sieve tham chiếu đơn giản, dùng để đối chiếu kết quả.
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

void check_one_case(Limit n, std::size_t segment_bytes, int threads = 4) {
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

        // Kiểm tra V3-S.
        const SieveResult serial =
            segmented_sieve_serial(config);

        require(
            serial.count == expected.size(),
            "V3-S count mismatch: N=" + std::to_string(n)
        );
        require(serial.actual_threads == 1,
                "V3-S must report one actual thread");

        if (mode == OutputMode::CollectPrimes) {
            require(
                serial.primes == expected,
                "V3-S prime list mismatch: N=" + std::to_string(n)
            );
        } else {
            require(
                serial.primes.empty(),
                "V3-S CountOnly must return an empty prime list"
            );
        }

        // Kiểm tra V3-P với Static/Dynamic và nhiều chunk size.
        for (SchedulePolicy policy : {
            SchedulePolicy::Static,
            SchedulePolicy::Dynamic
        }) {
          for (int chunk : {1, 2, 4, 8}) {
            config.schedule = policy;
            config.v3_segment_chunk_size = chunk;

            const SieveResult parallel =
                segmented_sieve_omp(config);

            require(
                parallel.count == expected.size(),
                "V3-P count mismatch: N=" + std::to_string(n)
            );
            require(parallel.actual_threads >= 1 &&
                    parallel.actual_threads <= config.num_threads,
                    "V3-P actual thread count is outside [1, requested]");

            require(
                parallel.count == serial.count,
                "V3-S and V3-P count mismatch"
            );

            if (mode == OutputMode::CollectPrimes) {
                require(
                    parallel.primes == expected,
                    "V3-P prime list mismatch: N=" +
                    std::to_string(n)
                );

                require(
                    parallel.primes == serial.primes,
                    "V3-S and V3-P prime lists differ"
                );
            } else {
                require(
                    parallel.primes.empty(),
                    "V3-P CountOnly must return an empty prime list"
                );
            }
          }
        }
    }
}

int main() {
    try {
        // Kiểm tra các trường hợp biên.
        const Limit edge_cases[] = {
            0, 1, 2, 3, 4, 5, 8, 9, 10,
            24, 25, 26, 48, 49, 50, 100
        };

        for (Limit n : edge_cases) {
            check_one_case(n, 4);
        }

        // Kiểm tra nhiều kích thước segment.
        const std::size_t segment_sizes[] = {
            1, 2, 3, 7, 32, 1024, 32768
        };

        for (std::size_t segment_bytes : segment_sizes) {
            check_one_case(10000, segment_bytes);
        }

        // Giới hạn cuối segment, perfect square và số thread vượt segment.
        check_one_case(49, 1);
        check_one_case(50, 3);
        check_one_case(100, 7);
        check_one_case(100000, 1);

        // Kiểm tra dữ liệu lớn hơn.
        check_one_case(100000, 32);
        check_one_case(100000, 1024);
        check_one_case(1000000, 32768);

        std::cout << "All Segmented Sieve tests passed.\n";
        return 0;
    } catch (const std::exception& e) {
        std::cerr << "TEST FAILED: " << e.what() << '\n';
        return 1;
    }
}
