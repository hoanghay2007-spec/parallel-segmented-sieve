#include "sieve/openmp.hpp"
#include "sieve/sequential.hpp"

#include <algorithm>
#include <cstddef>
#include <cstdint>
#include <iostream>
#include <limits>
#include <stdexcept>
#include <string>
#include <utility>
#include <vector>

using namespace sieve;

namespace {

void require(bool condition, const std::string& message) {
    if (!condition) {
        throw std::runtime_error(message);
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

bool is_prime_trial(Limit x) {
    if (x < 2) {
        return false;
    }
    for (Limit d = 2; d <= x / d; ++d) {
        if (x % d == 0) {
            return false;
        }
    }
    return true;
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
    for (Limit v = 2; v <= n; ++v) {
        if (!composite[static_cast<std::size_t>(v)]) {
            primes.push_back(static_cast<Prime>(v));
        }
    }
    return primes;
}

// 1. Unit tests độc lập cho make_domain_blocks (phủ kín, không overlap, không rỗng, alignment).
void test_partition_invariants() {
    require(make_domain_blocks(0, 4, 64).empty(), "odd_count=0 must yield 0 blocks");

    require_invalid_argument(
        [] { (void)make_domain_blocks(100, 0, 64); },
        "requested_blocks=0 must throw invalid_argument"
    );

    const std::size_t odd_counts[] = {
        1, 2, 3, 7, 12, 63, 64, 65, 127, 128, 129, 255, 256, 257, 1000, 10000
    };
    const std::size_t req_blocks[] = {1, 2, 3, 4, 8, 12, 16, 48, 192};

    for (std::size_t odd_count : odd_counts) {
        for (std::size_t req : req_blocks) {
            const auto blocks = make_domain_blocks(odd_count, req, 64);
            const std::size_t expected_count = std::min(odd_count, req);
            require(
                blocks.size() == expected_count,
                "Unexpected block count for odd_count=" + std::to_string(odd_count)
            );
            require(blocks.front().begin == 0, "First block must start at 0");
            require(blocks.back().end == odd_count, "Last block must end at odd_count");

            const std::size_t total_units = 1 + (odd_count - 1) / 64;
            const bool expect_aligned = (total_units >= expected_count);

            for (std::size_t i = 0; i < blocks.size(); ++i) {
                require(blocks[i].begin < blocks[i].end, "Empty or inverted block detected");
                if (i > 0) {
                    require(
                        blocks[i - 1].end == blocks[i].begin,
                        "Non-contiguous or overlapping blocks detected"
                    );
                }
                if (expect_aligned) {
                    require(
                        blocks[i].begin % 64 == 0,
                        "Block begin is not 64-byte aligned when alignment is feasible"
                    );
                    if (i + 1 < blocks.size()) {
                        require(
                            blocks[i].end % 64 == 0,
                            "Interior block end is not 64-byte aligned"
                        );
                    }
                }
            }
        }
    }
}

// 2. Unit tests độc lập cho find_first_odd_multiple_in_range và mark_domain_block / scan_domain_block.
void test_first_odd_multiple_and_marking() {
    Limit first = 0;

    // Block bắt đầu trước p*p (p = 5 -> p*p = 25).
    require(find_first_odd_multiple_in_range(3, 51, 5, first) && first == 25,
            "Block before p*p failed for p=5");

    // p*p nằm đúng ở phần tử đầu block (block 1 phần tử chứa đúng 25).
    require(find_first_odd_multiple_in_range(25, 27, 5, first) && first == 25,
            "p*p at first element of 1-element block failed");

    // Block kết thúc ngay trước p*p ([3, 25) không chứa 25).
    require(!find_first_odd_multiple_in_range(3, 25, 5, first),
            "Block ending right before p*p must return false");

    // Bội lẻ ngay trước ranh giới block (35 trước low=37 -> bội lẻ tiếp theo là 45).
    require(find_first_odd_multiple_in_range(37, 47, 5, first) && first == 45,
            "First odd multiple after boundary failed for p=5");

    // Bội đầu tiên >= low là số chẵn (low=27, p=5 -> 30 chẵn -> phải nhảy sang 35 lẻ).
    require(find_first_odd_multiple_in_range(27, 37, 5, first) && first == 35,
            "Parity adjustment from even multiple failed for p=5");

    // Không có bội lẻ nào của p trong block ([27, 35) cho p=5 chỉ có 30 chẵn).
    require(!find_first_odd_multiple_in_range(27, 35, 5, first),
            "Block containing only even multiple must return false");

    // Kiểm tra chống overflow gần giới hạn UINT32_MAX (Prime max = 4294967295).
    // p = 65521 là số nguyên tố lớn nhất <= sqrt(UINT32_MAX); p*p = 4293001441.
    const Limit max_prime = static_cast<Limit>(std::numeric_limits<Prime>::max());
    const Limit near_low = max_prime - 2000; // lẻ: 4294965295
    const Limit near_high = max_prime + 2;   // 4294967297 (exclusive)
    const bool found_near_max =
        find_first_odd_multiple_in_range(near_low, near_high, 65521, first);
    if (found_near_max) {
        require(first >= near_low && first < near_high, "Near-max multiple out of bounds");
        require(first % 65521 == 0 && (first & Limit{1}) == 1,
                "Near-max multiple failed divisibility or parity");
    }

    // Kiểm tra mark_domain_block + scan_domain_block trên block cuối chỉ có 1 phần tử (N = 25).
    // odd_count = 12 (các số lẻ 3..25), chỉ số 11 ứng với 25 = 5^2.
    std::vector<std::uint8_t> buf(12, 0);
    const PrimeList base_primes = {3, 5};
    const DomainBlock last_one{11, 12};
    mark_domain_block(buf.data(), buf.size(), last_one, base_primes);
    require(buf[11] == 1, "Single-element last block (25=5^2) was not marked composite");
    for (std::size_t i = 0; i < 11; ++i) {
        require(buf[i] == 0, "mark_domain_block modified element outside its block");
    }
    const auto scan_last = scan_domain_block(buf.data(), last_one, true);
    require(scan_last.count == 0 && scan_last.primes.empty(),
            "scan_domain_block failed on composite single-element block");

    // Block rỗng phải an toàn (MINOR-2).
    const DomainBlock empty_block{5, 5};
    mark_domain_block(buf.data(), buf.size(), empty_block, base_primes);
    const auto scan_empty = scan_domain_block(buf.data(), empty_block, true);
    require(scan_empty.count == 0 && scan_empty.primes.empty(),
            "Empty block handling failed");
}

// 3. Đối chiếu toàn diện V2-domain với V1 và reference_sieve (count + full prime list).
void check_case(
    Limit n,
    int threads,
    std::size_t blocks_per_thread,
    SchedulePolicy schedule,
    int chunk_blocks,
    OutputMode mode,
    bool verify_with_trial_oracle = false
) {
    SieveConfig cfg;
    cfg.n = n;
    cfg.num_threads = threads;
    cfg.schedule = schedule;
    cfg.v2_domain_blocks_per_thread = blocks_per_thread;
    cfg.v2_domain_chunk_blocks = chunk_blocks;
    cfg.output_mode = mode;

    const SieveResult v1 = sequential_sieve(cfg);
    const SieveResult v2d = openmp_sieve_domain(cfg);
    const PrimeList expected = reference_sieve(n);

    require(v1.count == expected.size(), "V1 baseline mismatch at N=" + std::to_string(n));
    require(v2d.count == expected.size(), "V2-domain count mismatch at N=" + std::to_string(n));
    require(v2d.count == v1.count, "V1 vs V2-domain count mismatch at N=" + std::to_string(n));
    require(v2d.actual_threads >= 1 && v2d.actual_threads <= threads,
            "V2-domain actual_threads out of [1, requested]");
    if (threads == 1) {
        require(v2d.actual_threads == 1, "V2-domain with 1 thread must report actual_threads=1");
    }

    if (mode == OutputMode::CollectPrimes) {
        require(v2d.primes.size() == v2d.count, "V2-domain primes.size() != count");
        require(v2d.primes == v1.primes, "V2-domain full prime list differs from V1 at N=" + std::to_string(n));
        require(v2d.primes == expected, "V2-domain full prime list differs from reference");

        // Kiểm tra tăng nghiêm ngặt, không trùng lặp và nguyên tố (trên mẫu nhỏ).
        for (std::size_t i = 0; i < v2d.primes.size(); ++i) {
            if (i > 0) {
                require(v2d.primes[i - 1] < v2d.primes[i],
                        "V2-domain prime list is not strictly increasing");
            }
            if (verify_with_trial_oracle) {
                require(is_prime_trial(v2d.primes[i]),
                        "V2-domain returned a non-prime value");
            }
        }
    } else {
        require(v2d.primes.empty(), "V2-domain CountOnly must return empty prime list");
    }
}

void test_invalid_configs() {
    SieveConfig bad;
    bad.n = static_cast<Limit>(std::numeric_limits<Prime>::max()) + 1;
    require_invalid_argument(
        [&] { (void)openmp_sieve_domain(bad); },
        "Must reject N > UINT32_MAX"
    );

    bad = SieveConfig{};
    bad.n = 100;
    bad.num_threads = 0;
    require_invalid_argument(
        [&] { (void)openmp_sieve_domain(bad); },
        "Must reject num_threads=0"
    );

    bad.num_threads = 4;
    bad.v2_domain_blocks_per_thread = 0;
    require_invalid_argument(
        [&] { (void)openmp_sieve_domain(bad); },
        "Must reject v2_domain_blocks_per_thread=0"
    );

    bad.v2_domain_blocks_per_thread = 4;
    bad.v2_domain_chunk_blocks = 0;
    require_invalid_argument(
        [&] { (void)openmp_sieve_domain(bad); },
        "Must reject v2_domain_chunk_blocks=0"
    );

    bad.v2_domain_chunk_blocks = 1;
    bad.schedule = static_cast<SchedulePolicy>(99);
    require_invalid_argument(
        [&] { (void)openmp_sieve_domain(bad); },
        "Must reject invalid schedule policy"
    );

    bad.schedule = SchedulePolicy::Static;
    bad.output_mode = static_cast<OutputMode>(99);
    require_invalid_argument(
        [&] { (void)openmp_sieve_domain(bad); },
        "Must reject invalid output mode"
    );
}

} // namespace

int main() {
    try {
        test_partition_invariants();
        test_first_odd_multiple_and_marking();
        test_invalid_configs();

        // Các trường hợp biên cơ bản, chẵn/lẻ và quanh bình phương số nguyên tố (p^2 - 1, p^2, p^2 + 1).
        const Limit edge_cases[] = {
            0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10,
            24, 25, 26, 48, 49, 50,
            120, 121, 122, 168, 169, 170,
            960, 961, 962, 997, 1000,
            // Quanh ranh giới căn chỉnh 64 byte odd-only (64*2 + 3 = 131; 128*2 + 3 = 259; 256*2 + 3 = 515).
            129, 130, 131, 132, 133,
            257, 258, 259, 260, 261,
            513, 514, 515, 516, 517
        };

        for (Limit n : edge_cases) {
            for (OutputMode mode : {OutputMode::CountOnly, OutputMode::CollectPrimes}) {
                check_case(n, 1, 1, SchedulePolicy::Static, 1, mode, true);
                check_case(n, 4, 1, SchedulePolicy::Static, 1, mode, true);
                check_case(n, 4, 4, SchedulePolicy::Dynamic, 1, mode, true);
                check_case(n, 12, 8, SchedulePolicy::Dynamic, 2, mode, true);
            }
        }

        // Kiểm tra giá trị chuẩn đã biết (bao gồm N = 1,000,000 -> pi(10^6) = 78,498).
        const std::pair<Limit, std::uint64_t> known_answers[] = {
            {0, 0}, {1, 0}, {2, 1}, {3, 2}, {10, 4},
            {97, 25}, {100, 25},
            {1000000, 78498},
            {10000000, 664579},
            {100000000, 5761455}
        };
        for (const auto& item : known_answers) {
            SieveConfig cfg;
            cfg.n = item.first;
            cfg.num_threads = 12;
            cfg.schedule = SchedulePolicy::Dynamic;
            cfg.v2_domain_blocks_per_thread = 4;
            cfg.v2_domain_chunk_blocks = 1;
            cfg.output_mode = OutputMode::CollectPrimes;

            const SieveResult got = openmp_sieve_domain(cfg);
            require(got.count == item.second, "Known-answer count mismatch");
            require(got.primes.size() == item.second, "Known-answer list size mismatch");
        }

        // Ma trận thread, blocks_per_thread (B/T ∈ {1, 2, 4, 8, 16}), schedule và chunk_blocks.
        for (int threads : {1, 2, 4, 8, 12}) {
            for (std::size_t bpt : {std::size_t{1}, std::size_t{2}, std::size_t{4}, std::size_t{8}, std::size_t{16}}) {
                for (SchedulePolicy policy : {SchedulePolicy::Static, SchedulePolicy::Dynamic}) {
                    for (int chunk : {1, 2, 4, 8}) {
                        check_case(20000, threads, bpt, policy, chunk, OutputMode::CollectPrimes, false);
                    }
                }
            }
        }

        // Kiểm tra quy mô lớn hơn (N = 1,000,000) đối chiếu full prime list với V1.
        for (SchedulePolicy policy : {SchedulePolicy::Static, SchedulePolicy::Dynamic}) {
            check_case(1000000, 12, 4, policy, 1, OutputMode::CountOnly, false);
            check_case(1000000, 12, 8, policy, 2, OutputMode::CollectPrimes, false);
        }

        // Stress test lặp lại 20 lần với Dynamic + nhiều block nhỏ để phát hiện race/non-determinism.
        SieveConfig stress;
        stress.n = 100000;
        stress.num_threads = 12;
        stress.schedule = SchedulePolicy::Dynamic;
        stress.v2_domain_blocks_per_thread = 16;
        stress.v2_domain_chunk_blocks = 1;
        stress.output_mode = OutputMode::CollectPrimes;
        const PrimeList expected_stress = sequential_sieve(stress).primes;
        for (int repeat = 0; repeat < 20; ++repeat) {
            const SieveResult got = openmp_sieve_domain(stress);
            require(got.primes == expected_stress, "Repeated Dynamic stress mismatch");
        }

        std::cout << "All V2-domain Sieve tests passed.\n";
        return 0;
    } catch (const std::exception& error) {
        std::cerr << "TEST FAILED: " << error.what() << '\n';
        return 1;
    }
}