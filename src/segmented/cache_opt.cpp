
#include "sieve/cache_opt.hpp"
#include "sieve/scheduling.hpp"
#include "sieve/segmented.hpp"

#include <algorithm>
#include <chrono>
#include <cstdint>
#include <limits>
#include <stdexcept>
#include <utility>
#include <vector>

#include <omp.h>


namespace sieve {
namespace {

using Clock = std::chrono::steady_clock;

// Căn chỉnh bộ đếm theo giả định cache line 64 byte của CPU mục tiêu.
// Đây là tối ưu hiệu năng, không phải yêu cầu về tính đúng đắn hay bảo đảm
// portable của C++ trên mọi kiến trúc.
struct alignas(64) ThreadCount {
    std::uint64_t value = 0;
};

// Chuyển thời lượng sang milliseconds.
double elapsed_ms(Clock::time_point start, Clock::time_point end) {
    return std::chrono::duration<double, std::milli>(end - start).count();
}

// Kiểm tra cấu hình đầu vào.
void validate_cache_config(const SieveConfig& config, bool parallel) {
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

// Xử lý một segment bằng marker buffer được tái sử dụng.
// begin và end là chỉ số trong không gian odd-only: [begin, end).
std::uint64_t process_cache_segment(
    std::size_t begin,
    std::size_t end,
    const PrimeList& base_primes,
    std::vector<std::uint8_t>& marker,
    PrimeList* output
) {
    const std::size_t length = end - begin;

    // Chỉ xóa phần buffer được sử dụng trong segment hiện tại.
    std::fill(marker.begin(), marker.begin() + length, 0);

    // Chỉ số i tương ứng với số lẻ 2*i + 3.
    const Limit low = static_cast<Limit>(2) * begin + 3;
    const Limit high_exclusive = static_cast<Limit>(2) * end + 3;

    // Đánh dấu các bội lẻ của Base Primes.
    for (Prime base_prime : base_primes) {
        if (base_prime == 2) {
            continue;
        }

        const Limit p = base_prime;

        // Nếu p*p nằm ngoài segment thì các Base Primes tiếp theo
        // cũng không cần được xét.
        if (p > (high_exclusive - 1) / p) {
            break;
        }

        // Tìm bội đầu tiên của p không nhỏ hơn low.
        const Limit remainder = low % p;

        Limit first = low;

        if (remainder != 0) {
            first += p - remainder;
        }

        // Chỉ đánh dấu các bội lẻ.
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

        // Trong không gian odd-only, bước nhảy chỉ số là p.
        std::size_t index =
            static_cast<std::size_t>((first - low) / 2);

        for (; index < length; index += p) {
            marker[index] = 1;
        }
    }

    // Đếm và thu thập các số nguyên tố.
    std::uint64_t count = 0;

    for (std::size_t i = 0; i < length; ++i) {
        if (marker[i]) {
            continue;
        }

        const Limit value = low + static_cast<Limit>(2) * i;

        ++count;

        if (output != nullptr) {
            output->push_back(static_cast<Prime>(value));
        }
    }

    return count;
}

// Cài đặt dùng chung cho Cache-S và Cache-P.
SieveResult run_cache_sieve(
    const SieveConfig& config,
    bool parallel
) {
    validate_cache_config(config, parallel);

    SieveResult result;

    if (config.n < 2) {
        return result;
    }

    const auto init_start = Clock::now();

    // Sinh Base Primes một lần và dùng chung dạng read-only.
    const PrimeList base_primes = generate_base_primes(config.n);

    // Số ứng viên lẻ trong [3, N].
    const std::size_t odd_count =
        config.n >= 3
            ? static_cast<std::size_t>((config.n - 1) / 2)
            : 0;

    const std::size_t segment_bytes = config.segment_bytes;

    // Tính số segment.
    const std::size_t segment_count =
        odd_count == 0
            ? 0
            : 1 + (odd_count - 1) / segment_bytes;

    const bool collect_primes =
        config.output_mode == OutputMode::CollectPrimes;

    // Mỗi segment có một vector kết quả riêng.
    // Metadata của các vector nằm liên tiếp trong mảng; false sharing
    // là khả năng cần profiling, không thể kết luận chỉ từ layout này.
    // Không padding trước khi đo.
    std::vector<PrimeList> segment_primes;

    if (collect_primes) {
        segment_primes.resize(segment_count);
    }

    // Số buffer cần dùng. Việc cấp phát marker buffer được đặt trong
    // Compute để cùng phase với V3, nơi marker buffer được cấp phát
    // khi xử lý từng segment. Nhờ vậy Compute ratio không chuyển chi phí
    // allocation giữa hai phase khác nhau.
    const int thread_count = parallel
        ? config.num_threads
        : 1;

    const std::size_t marker_capacity =
        std::min(segment_bytes, odd_count);

    // Cấp phát bộ đếm riêng cho từng thread trong Init.
    // Tránh đưa chi phí cấp phát này vào Compute.
    std::vector<ThreadCount> thread_counts;

    if (parallel && segment_count > 0) {
        thread_counts.resize(static_cast<std::size_t>(thread_count));
    }

    const auto init_end = Clock::now();
    result.init_ms = elapsed_ms(init_start, init_end);

    const auto compute_start = Clock::now();

    // Cấp phát và zero-initialize marker buffers trong Compute.
    // Cache vẫn tái sử dụng một buffer cho mỗi thread qua các segment,
    // nhưng chi phí allocation được tính cùng phase với V3.
    std::vector<std::vector<std::uint8_t>> thread_buffers;
    thread_buffers.reserve(static_cast<std::size_t>(thread_count));

    for (int tid = 0; tid < thread_count; ++tid) {
        thread_buffers.emplace_back();
        std::vector<std::uint8_t>& buffer = thread_buffers.back();

        if (marker_capacity > 0) {
            const auto alloc_start = Clock::now();
            buffer.reserve(marker_capacity);
            const auto alloc_end = Clock::now();
            result.marker_alloc_ms += elapsed_ms(alloc_start, alloc_end);
            ++result.marker_alloc_count;

            const auto init_start = Clock::now();
            buffer.resize(marker_capacity, std::uint8_t{0});
            const auto init_end = Clock::now();
            result.marker_init_ms += elapsed_ms(init_start, init_end);
        }
    }

    // Xử lý một segment bằng buffer của thread tương ứng.
    auto process_one = [&](std::size_t segment_index,
                           std::vector<std::uint8_t>& marker,
                           std::uint64_t& local_count) {
        const std::size_t begin =
            segment_index * segment_bytes;

        const std::size_t end =
            begin + std::min(
                segment_bytes,
                odd_count - begin
            );

        PrimeList* output = collect_primes
            ? &segment_primes[segment_index]
            : nullptr;

        const std::uint64_t count = process_cache_segment(
            begin,
            end,
            base_primes,
            marker,
            output
        );

        local_count += count;
    };

    if (parallel && segment_count > 0) {
        OpenMpScheduleGuard schedule_guard(
            config.schedule,
            config.v3_segment_chunk_size
        );
        const std::int64_t total_segments =
            static_cast<std::int64_t>(segment_count);

        // Mỗi thread có marker buffer và bộ đếm riêng.
        #pragma omp parallel num_threads(thread_count)
        {
            #pragma omp single
            {
                result.actual_threads = omp_get_num_threads();
            }



            const int tid = omp_get_thread_num();

            std::vector<std::uint8_t>& marker =
                thread_buffers[static_cast<std::size_t>(tid)];

            std::uint64_t local_count = 0;

            #pragma omp for schedule(runtime)
            for (std::int64_t i = 0; i < total_segments; ++i) {
                process_one(
                    static_cast<std::size_t>(i),
                    marker,
                    local_count
                );
            }

            // Mỗi thread chỉ ghi vào bộ đếm của chính nó.
            thread_counts[static_cast<std::size_t>(tid)].value =
                local_count;
        }

        // Gộp bộ đếm sau khi toàn bộ thread đã hoàn thành.
        for (const ThreadCount& item : thread_counts) {
            result.count += item.value;
        }
    } else {
        // Cache-S: một buffer được tái sử dụng qua tất cả segment.
        std::uint64_t local_count = 0;

        std::vector<std::uint8_t>& marker = thread_buffers[0];

        for (std::size_t i = 0; i < segment_count; ++i) {
            process_one(i, marker, local_count);
        }

        result.count = local_count;
    }

    // Đếm số segment được xử lý sau lần dùng buffer đầu tiên của mỗi worker.
    // Dùng actual team size để không tính nhầm buffer dự phòng khi OpenMP
    // tạo ít thread hơn requested_threads.
    const std::size_t used_buffers = parallel
        ? static_cast<std::size_t>(result.actual_threads)
        : 1;
    result.marker_reuse_count = segment_count > used_buffers
        ? static_cast<std::uint64_t>(segment_count - used_buffers)
        : 0;

    // Số 2 được xử lý riêng vì segment chỉ lưu số lẻ.
    ++result.count;

    if (collect_primes) {
        result.primes.reserve(
            static_cast<std::size_t>(result.count)
        );

        result.primes.push_back(2);

        // Gộp theo thứ tự segment để bảo đảm danh sách tăng dần.
        for (const PrimeList& segment : segment_primes) {
            result.primes.insert(
                result.primes.end(),
                segment.begin(),
                segment.end()
            );
        }
    }

    const auto compute_end = Clock::now();
    result.compute_ms = elapsed_ms(compute_start, compute_end);



    return result;
}

} // namespace

// Cache-S: Segmented Sieve tuần tự có tái sử dụng marker buffer.
SieveResult segmented_sieve_cache_serial(
    const SieveConfig& config
) {
    return run_cache_sieve(config, false);
}

// Cache-P: Segmented Sieve song song, mỗi thread có marker buffer riêng.
SieveResult segmented_sieve_cache_omp(
    const SieveConfig& config
) {
    return run_cache_sieve(config, true);
}

} // namespace sieve
