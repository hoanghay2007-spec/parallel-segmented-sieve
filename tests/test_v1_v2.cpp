#include "sieve/openmp.hpp"
#include "sieve/sequential.hpp"
#include "sieve/scheduling.hpp"

#include <cstdint>
#include <omp.h>
#include <iostream>
#include <stdexcept>
#include <string>
#include <vector>
#include <utility>

using namespace sieve;

namespace {

void require(bool condition, const std::string& message) {
    if (!condition) {
        throw std::runtime_error(message);
    }
}

PrimeList reference_sieve(Limit n) {
    if (n < 2) {
        return {};
    }

    std::vector<bool> composite(static_cast<std::size_t>(n + 1), false);

    for (Limit p = 2; p <= n / p; ++p) {
        if (composite[static_cast<std::size_t>(p)]) {
            continue;
        }

        for (Limit j = p * p; j <= n; j += p) {
            composite[static_cast<std::size_t>(j)] = true;
        }
    }

    PrimeList primes;
    for (Limit value = 2; value <= n; ++value) {
        if (!composite[static_cast<std::size_t>(value)]) {
            primes.push_back(static_cast<Prime>(value));
        }
    }
    return primes;
}

void check_case(Limit n, int threads, SchedulePolicy schedule,
                int chunk_size, OutputMode mode) {
    SieveConfig config;
    config.n = n;
    config.num_threads = threads;
    config.schedule = schedule;
    config.v2_mark_chunk_size = chunk_size;
    config.output_mode = mode;

    const PrimeList expected = reference_sieve(n);
    const SieveResult serial = sequential_sieve(config);
    const SieveResult parallel = openmp_sieve(config);

    require(serial.count == expected.size(),
            "V1 count mismatch at N=" + std::to_string(n));
    require(parallel.count == expected.size(),
            "V2 count mismatch at N=" + std::to_string(n));
    require(parallel.count == serial.count,
            "V1/V2 count mismatch at N=" + std::to_string(n));
    require(serial.actual_threads == 1,
            "V1 must report one actual thread");
    require(parallel.actual_threads >= 1 &&
            parallel.actual_threads <= threads,
            "V2 actual thread count is outside [1, requested]");

    if (mode == OutputMode::CollectPrimes) {
        require(serial.primes == expected,
                "V1 prime list mismatch at N=" + std::to_string(n));
        require(parallel.primes == expected,
                "V2 prime list mismatch at N=" + std::to_string(n));
    } else {
        require(serial.primes.empty(), "V1 CountOnly returned prime list");
        require(parallel.primes.empty(), "V2 CountOnly returned prime list");
    }
}

template <typename Fn>
void require_invalid_argument(Fn&& fn, const std::string& message) {
    bool thrown = false;
    try {
        fn();
    } catch (const std::invalid_argument&) {
        thrown = true;
    }
    require(thrown, message);
}

} // namespace

int main() {
    try {
        omp_set_schedule(omp_sched_static, 7);
        {
            sieve::OpenMpScheduleGuard guard(
                SchedulePolicy::Dynamic,
                3
            );
            omp_sched_t guard_kind = omp_sched_static;
            int guard_chunk = 0;
            omp_get_schedule(&guard_kind, &guard_chunk);
            require(
                guard_kind == omp_sched_dynamic && guard_chunk == 3,
                "OpenMP scheduling guard did not set dynamic/3"
            );
        }
        omp_sched_t restored_kind = omp_sched_static;
        int restored_chunk = 0;
        omp_get_schedule(&restored_kind, &restored_chunk);
        require(
            restored_kind == omp_sched_static && restored_chunk == 7,
            "OpenMP scheduling guard did not restore static/7"
        );

        const Limit cases[] = {
            0, 1, 2, 3, 4, 5, 8, 9, 10, 24, 25, 26,
            48, 49, 50, 100, 997, 10000, 99991, 100000, 1000000
        };

        for (Limit n : cases) {
            for (OutputMode mode : {
                     OutputMode::CountOnly, OutputMode::CollectPrimes}) {
                check_case(n, 1, SchedulePolicy::Static, 1, mode);
                check_case(n, 2, SchedulePolicy::Static, 1, mode);
                check_case(n, 4, SchedulePolicy::Dynamic, 1, mode);
                check_case(n, 4, SchedulePolicy::Dynamic, 8, mode);
            }
        }

        SieveConfig invalid;
        invalid.n = 100;
        invalid.num_threads = 2;
        invalid.v2_mark_chunk_size = 0;
        require_invalid_argument(
            [&] { (void)openmp_sieve(invalid); },
            "V2 must reject a non-positive chunk size");

        invalid.v2_mark_chunk_size = 1;
        invalid.num_threads = 0;
        require_invalid_argument(
            [&] { (void)openmp_sieve(invalid); },
            "V2 must reject a non-positive thread count");


        const std::pair<Limit, std::uint64_t> known_answers[] = {
            {0, 0}, {1, 0}, {2, 1}, {3, 2}, {10, 4},
            {97, 25}, {100, 25}, {1000000, 78498}
        };
        for (const auto& item : known_answers) {
            SieveConfig cfg;
            cfg.n = item.first;
            cfg.num_threads = 12;
            cfg.schedule = SchedulePolicy::Dynamic;
            cfg.output_mode = OutputMode::CollectPrimes;
            const auto got = openmp_sieve(cfg);
            require(got.count == item.second, "V2 known-answer count mismatch");
            require(got.primes.size() == item.second, "V2 known-answer list-size mismatch");
        }
        for (int threads : {1, 2, 4, 8, 12}) {
            for (SchedulePolicy policy : {SchedulePolicy::Static, SchedulePolicy::Dynamic}) {
                for (int chunk : {1, 8}) {
                    check_case(100000, threads, policy, chunk, OutputMode::CollectPrimes);
                }
            }
        }

        std::cout << "All V1/V2 Sieve tests passed.\n";
        return 0;
    } catch (const std::exception& error) {
        std::cerr << "TEST FAILED: " << error.what() << '\n';
        return 1;
    }
}
