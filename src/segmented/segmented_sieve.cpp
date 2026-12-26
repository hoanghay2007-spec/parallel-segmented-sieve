
#include "sieve/segmented.hpp"
#include "sieve/scheduling.hpp"

#include <algorithm>
#include <chrono>
#include <cstdint>
#include <limits>
#include <stdexcept>
#include <vector>
#include <utility>

#include <omp.h>


namespace sieve {
namespace {

using Clock = std::chrono::steady_clock;

// Kết quả xử lý của một segment.
struct SegmentResult {
    std::uint64_t count = 0;
    PrimeList primes;
    double marker_alloc_ms = 0.0;
    double marker_init_ms = 0.0;
};

struct alignas(64) SegmentCount {
    std::uint64_t value = 0;
};

// Per-worker instrumentation avoids adjacent threads updating packed doubles.
struct alignas(64) BufferTiming {
    double alloc_ms = 0.0;
    double init_ms = 0.0;
    std::uint64_t alloc_count = 0;
};

// Chuyển thời lượng sang milliseconds.
double elapsed_ms(Clock::time_point start, Clock::time_point end) {
    return std::chrono::duration<double, std::milli>(end - start).count();
}

// Kiểm tra cấu hình đầu vào.
void validate_config(const SieveConfig& config, bool parallel) {
    if (config.n > static_cast<Limit>(
            std::numeric_limits<Prime>::max())) {
        throw std::invalid_argument(
            "N exceeds the supported Prime range"
        );
    }

    if (config.segment_bytes == 0) {
        throw std::invalid_argument(
            "segment_bytes must be greater than zero"
        );
    }

    if (parallel && config.num_threads <= 0) {
        throw std::invalid_argument(
            "num_threads must be greater than zero"
        );
    }

    if (parallel && config.v3_segment_chunk_size <= 0) {
        throw std::invalid_argument(
            "v3_segment_chunk_size must be greater than zero"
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

// Xử lý một segment chứa các ứng viên số lẻ.
// segment_index là chỉ số segment, không phải giá trị số bắt đầu.
SegmentResult process_segment(
    Limit n,
    std::size_t segment_index,
    std::size_t segment_bytes,
    const PrimeList& base_primes,
    bool collect_primes
) {
    SegmentResult result;

    // Mỗi segment quản lý các chỉ số ứng viên trong [begin, end).
    const std::size_t begin = segment_index * segment_bytes;

    const std::size_t odd_count =
        static_cast<std::size_t>((n - 1) / 2);

    const std::size_t end =
        begin + std::min(segment_bytes, odd_count - begin);

    // Chỉ số i tương ứng với số lẻ 2*i + 3.
    const Limit low = static_cast<Limit>(2) * begin + 3;
    const Limit high_exclusive = static_cast<Limit>(2) * end + 3;

    // 0: chưa bị đánh dấu hợp số; 1: hợp số.
    std::vector<std::uint8_t> is_composite;
    auto alloc_start = Clock::now();
    is_composite.reserve(end - begin);
    auto alloc_end = Clock::now();
    result.marker_alloc_ms = elapsed_ms(alloc_start, alloc_end);

    auto init_start = Clock::now();
    is_composite.resize(end - begin, 0);
    auto init_end = Clock::now();
    result.marker_init_ms = elapsed_ms(init_start, init_end);

    // Đánh dấu các bội lẻ của từng Base Prime.
    for (Prime base_prime : base_primes) {
        if (base_prime == 2) {
            continue;
        }

        const Limit p = base_prime;

        // Không cần xét p nếu p*p nằm ngoài segment.
        if (p > (high_exclusive - 1) / p) {
            break;
        }

        // Tìm bội đầu tiên của p không nhỏ hơn low.
        Limit first = ((low + p - 1) / p) * p;

        // Chỉ đánh dấu bội lẻ.
        if (first % 2 == 0) {
            first += p;
        }

        // Không đánh dấu các số nhỏ hơn p*p.
        const Limit square = p * p;

        if (first < square) {
            first = square;
        }

        if (first >= high_exclusive) {
            continue;
        }

        // Trong không gian chỉ số odd-only, bước nhảy là p.
        std::size_t index =
            static_cast<std::size_t>((first - low) / 2);

        for (; index < is_composite.size(); index += p) {
            is_composite[index] = 1;
        }
    }

    // Đếm và thu thập các số nguyên tố trong segment.
    for (std::size_t i = 0; i < is_composite.size(); ++i) {
        if (is_composite[i]) {
            continue;
        }

        const Limit value = low + static_cast<Limit>(2) * i;

        ++result.count;

        if (collect_primes) {
            result.primes.push_back(static_cast<Prime>(value));
        }
    }

    return result;
}

// Cài đặt dùng chung cho V3-S và V3-P.
SieveResult run_segmented_sieve(
    const SieveConfig& config,
    bool parallel
) {
    validate_config(config, parallel);

    SieveResult result;

    // Hai số nhỏ hơn 2 không có số nguyên tố.
    if (config.n < 2) {
        return result;
    }

    const auto init_start = Clock::now();

    // Sinh Base Primes một lần đến floor(sqrt(N)).
    const PrimeList base_primes = generate_base_primes(config.n);

    // Số ứng viên lẻ trong đoạn [3, N].
    const std::size_t odd_count =
        config.n >= 3
            ? static_cast<std::size_t>((config.n - 1) / 2)
            : 0;

    const std::size_t segment_bytes = config.segment_bytes;

    // Tính số segment, tránh phép cộng có thể gây overflow.
    const std::size_t segment_count =
        odd_count == 0
            ? 0
            : 1 + (odd_count - 1) / segment_bytes;

    // Mỗi segment ghi vào một vị trí riêng.
    std::vector<SegmentCount> segment_counts(segment_count);
    std::vector<BufferTiming> worker_timings(
        static_cast<std::size_t>(parallel ? config.num_threads : 1)
    );

    const bool collect_primes =
        config.output_mode == OutputMode::CollectPrimes;

    // Chỉ cấp phát danh sách prime theo segment khi cần thu thập.
    std::vector<PrimeList> segment_primes;

    if (collect_primes) {
        segment_primes.resize(segment_count);
    }

    const auto init_end = Clock::now();
    result.init_ms = elapsed_ms(init_start, init_end);

    const auto compute_start = Clock::now();

    // Mỗi iteration xử lý độc lập một segment.
    auto process_one = [&](std::size_t segment_index, BufferTiming& timing) {
        SegmentResult segment_result = process_segment(
            config.n,
            segment_index,
            segment_bytes,
            base_primes,
            collect_primes
        );

        segment_counts[segment_index].value = segment_result.count;
        timing.alloc_ms += segment_result.marker_alloc_ms;
        timing.init_ms += segment_result.marker_init_ms;
        ++timing.alloc_count;

        if (collect_primes) {
            segment_primes[segment_index] =
                std::move(segment_result.primes);
        }
    };

    if (parallel && segment_count > 0) {
        OpenMpScheduleGuard schedule_guard(
            config.schedule,
            config.v3_segment_chunk_size
        );
        const std::int64_t total_segments =
            static_cast<std::int64_t>(segment_count);

        // Tạo parallel region để có thể ghi nhận số thread thực tế.
        #pragma omp parallel num_threads(config.num_threads)
        {
            #pragma omp single
            {
                result.actual_threads = omp_get_num_threads();
            }



            #pragma omp for schedule(runtime)
            for (std::int64_t i = 0; i < total_segments; ++i) {
                process_one(
                    static_cast<std::size_t>(i),
                    worker_timings[static_cast<std::size_t>(omp_get_thread_num())]
                );
            }
        }
    } else {
        // V3-S: xử lý tuần tự các segment.
        for (std::size_t i = 0; i < segment_count; ++i) {
            process_one(i, worker_timings[0]);
        }
    }

    // Tổng thời gian thao tác buffer là tổng các lần reserve/resize.
    // Với V3-P đây là aggregate worker time, không phải wall-clock phase.
    for (const BufferTiming& timing : worker_timings) {
        result.marker_alloc_ms += timing.alloc_ms;
        result.marker_init_ms += timing.init_ms;
        result.marker_alloc_count += timing.alloc_count;
    }

    // Số 2 được xử lý riêng vì segment chỉ lưu số lẻ.
    result.count = config.n >= 2 ? 1 : 0;

    if (collect_primes && config.n >= 2) {
        result.primes.push_back(2);
    }

    // Gộp kết quả theo thứ tự segment để giữ danh sách tăng dần.
    for (std::size_t i = 0; i < segment_count; ++i) {
        result.count += segment_counts[i].value;

        if (collect_primes) {
            result.primes.insert(
                result.primes.end(),
                segment_primes[i].begin(),
                segment_primes[i].end()
            );
        }
    }

    const auto compute_end = Clock::now();
    result.compute_ms = elapsed_ms(compute_start, compute_end);



    return result;
}

} // namespace

// V3-S: Segmented Sieve tuần tự.
SieveResult segmented_sieve_serial(const SieveConfig& config) {
    return run_segmented_sieve(config, false);
}

// V3-P: Segmented Sieve song song bằng OpenMP.
SieveResult segmented_sieve_omp(const SieveConfig& config) {
    return run_segmented_sieve(config, true);
}

} // namespace sieve
