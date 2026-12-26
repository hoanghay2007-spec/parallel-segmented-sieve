#ifndef SIEVE_COMMON_HPP
#define SIEVE_COMMON_HPP

#include <cstddef>
#include <cstdint>
#include <vector>

namespace sieve {

// Kiểu dữ liệu chung
using Limit = std::uint64_t;
using Prime = std::uint32_t;
using PrimeList = std::vector<Prime>;

// Chính sách phân phối công việc
enum class SchedulePolicy {
    Static,
    Dynamic
};

// Chế độ xuất kết quả
enum class OutputMode {
    CountOnly,
    CollectPrimes
};

// Cấu hình đầu vào cho các thuật toán
struct SieveConfig {
    Limit n = 0;

    // Dung lượng marker buffer của mỗi segment, tính bằng byte.
    // Với odd-only representation và uint8_t marker, mỗi byte biểu diễn
    // một candidate lẻ; khoảng cách số học giữa hai candidate liên tiếp là 2.
    // Vì vậy segment_bytes không phải số lượng số nguyên liên tiếp trong segment.
    std::size_t segment_bytes = 32 * 1024;

    // Số luồng OpenMP
    int num_threads = 1;

    SchedulePolicy schedule = SchedulePolicy::Static;

    // Chunk size dành riêng cho V2 (legacy)
    int v2_mark_chunk_size = 1;

    // Số block mục tiêu trên mỗi thread dành riêng cho V2-domain
    std::size_t v2_domain_blocks_per_thread = 4;

    // Số block mỗi lần dispatch khi lập lịch OpenMP cho V2-domain
    int v2_domain_chunk_blocks = 1;

    // Chunk size dành riêng cho V3-P
    int v3_segment_chunk_size = 1;

    OutputMode output_mode = OutputMode::CountOnly;
};

// Kết quả và thời gian của thuật toán
struct SieveResult {
    std::uint64_t count = 0;
    PrimeList primes;

    double init_ms = 0.0;
    double compute_ms = 0.0;

    // Marker-buffer instrumentation. Durations are summed time spent inside
    // reserve()/resize() calls; in parallel V3-P this is the sum across
    // segment workers, not elapsed wall-clock time.
    double marker_alloc_ms = 0.0;
    double marker_init_ms = 0.0;
    std::uint64_t marker_alloc_count = 0;
    std::uint64_t marker_reuse_count = 0;

    // Actual OpenMP team size used by this invocation; serial variants use 1.
    int actual_threads = 1;
};

} // namespace sieve

#endif // SIEVE_COMMON_HPP