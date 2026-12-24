#include "sieve/openmp.hpp"
#include "sieve/scheduling.hpp"

#include <algorithm>
#include <atomic>
#include <chrono>
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <cstring>
#include <exception>
#include <limits>
#include <new>
#include <stdexcept>
#include <utility>
#include <vector>

#include <omp.h>

namespace sieve {
namespace {

using Clock = std::chrono::steady_clock;

// Giả định kích thước cache line 64 byte cho kiến trúc x86-64 mục tiêu
// (đây là căn chỉnh hướng hiệu năng theo nền tảng benchmark, không phải bảo đảm
// cố định trên mọi kiến trúc phần cứng).
constexpr std::size_t kTargetCacheLineBytes = 64;

double elapsed_ms(Clock::time_point start, Clock::time_point end) {
    return std::chrono::duration<double, std::milli>(end - start).count();
}

// Vùng đệm byte căn chỉnh chuẩn C++17 (RAII, zero-initialized, không copy).
class AlignedByteBuffer {
public:
    AlignedByteBuffer() = default;

    explicit AlignedByteBuffer(std::size_t count) : size_(count) {
        if (size_ == 0) {
            return;
        }
        void* raw = ::operator new(size_, std::align_val_t{kTargetCacheLineBytes});
        data_ = static_cast<std::uint8_t*>(raw);
        std::memset(data_, 0, size_);
    }

    ~AlignedByteBuffer() {
        if (data_ != nullptr) {
            ::operator delete(data_, std::align_val_t{kTargetCacheLineBytes});
        }
    }

    AlignedByteBuffer(const AlignedByteBuffer&) = delete;
    AlignedByteBuffer& operator=(const AlignedByteBuffer&) = delete;

    AlignedByteBuffer(AlignedByteBuffer&& other) noexcept
        : data_(other.data_), size_(other.size_) {
        other.data_ = nullptr;
        other.size_ = 0;
    }

    AlignedByteBuffer& operator=(AlignedByteBuffer&& other) noexcept {
        if (this != &other) {
            if (data_ != nullptr) {
                ::operator delete(data_, std::align_val_t{kTargetCacheLineBytes});
            }
            data_ = other.data_;
            size_ = other.size_;
            other.data_ = nullptr;
            other.size_ = 0;
        }
        return *this;
    }

    std::uint8_t* data() noexcept { return data_; }
    const std::uint8_t* data() const noexcept { return data_; }
    std::size_t size() const noexcept { return size_; }

private:
    std::uint8_t* data_ = nullptr;
    std::size_t size_ = 0;
};

// Tách vector kết quả theo từng block lên các ranh giới 64 byte riêng biệt.
struct alignas(kTargetCacheLineBytes) AlignedPrimeSlot {
    PrimeList primes;
};

void validate_domain_config(const SieveConfig& config) {
    if (config.n > static_cast<Limit>(std::numeric_limits<Prime>::max())) {
        throw std::invalid_argument("N exceeds the supported Prime range");
    }

    if (config.num_threads <= 0) {
        throw std::invalid_argument("num_threads must be greater than zero");
    }

    if (config.v2_domain_blocks_per_thread == 0) {
        throw std::invalid_argument(
            "v2_domain_blocks_per_thread must be greater than zero"
        );
    }

    if (config.v2_domain_chunk_blocks <= 0) {
        throw std::invalid_argument(
            "v2_domain_chunk_blocks must be greater than zero"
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

    Limit r = static_cast<Limit>(std::sqrt(static_cast<long double>(n)));
    while (r < std::numeric_limits<Limit>::max() && (r + 1) <= n / (r + 1)) {
        ++r;
    }
    while (r > 0 && r > n / r) {
        --r;
    }
    return r;
}

// Sinh danh sách số nguyên tố lẻ <= limit dùng nội bộ (tương đương V2-legacy).
PrimeList generate_odd_base_primes(Limit limit) {
    if (limit < 3) {
        return {};
    }

    const std::size_t odd_count = static_cast<std::size_t>((limit - 1) / 2);
    std::vector<std::uint8_t> is_composite(odd_count, 0);

    for (std::size_t i = 0; i < odd_count; ++i) {
        if (is_composite[i]) {
            continue;
        }

        const Limit p = static_cast<Limit>(2) * i + 3;
        if (p > limit / p) {
            break;
        }

        std::size_t idx = static_cast<std::size_t>((p * p - 3) / 2);
        const std::size_t step = static_cast<std::size_t>(p);

        while (idx < odd_count) {
            is_composite[idx] = 1;
            if (odd_count - idx <= step) {
                break;
            }
            idx += step;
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

std::size_t estimate_block_primes(const DomainBlock& block) {
    const std::size_t block_len = block.end - block.begin;
    if (block_len <= 16) {
        return block_len;
    }
    const Limit low = static_cast<Limit>(2) * block.begin + 3;
    // Khoảng giá trị số học là ~2 * block_len; mật độ prime quanh low là ~1 / ln(low).
    const double approx =
        (2.2 * static_cast<double>(block_len)) / std::log(static_cast<double>(low + 2));
    const std::size_t estimated = static_cast<std::size_t>(approx) + 8;
    return std::min(block_len, estimated);
}

} // namespace

std::vector<DomainBlock> make_domain_blocks(
    std::size_t odd_count,
    std::size_t requested_blocks,
    std::size_t align_bytes
) {
    if (requested_blocks == 0) {
        throw std::invalid_argument("requested_blocks must be greater than zero");
    }

    if (odd_count == 0) {
        return {};
    }

    const std::size_t block_count = std::min(odd_count, requested_blocks);
    std::vector<DomainBlock> blocks;
    blocks.reserve(block_count);

    const std::size_t unit = (align_bytes > 1) ? align_bytes : 1;
    // Tính ceil(odd_count / unit) không gây overflow khi cộng.
    const std::size_t total_units = 1 + (odd_count - 1) / unit;

    if (unit > 1 && total_units >= block_count) {
        const std::size_t q = total_units / block_count;
        const std::size_t r = total_units % block_count;

        for (std::size_t b = 0; b < block_count; ++b) {
            const std::size_t unit_begin = b * q + std::min(b, r);
            const std::size_t unit_len = q + (b < r ? 1 : 0);
            const std::size_t unit_end = unit_begin + unit_len;

            const std::size_t begin = unit_begin * unit;
            const std::size_t end =
                (b + 1 == block_count) ? odd_count : (unit_end * unit);

            blocks.push_back(DomainBlock{begin, end});
        }
    } else {
        // Khi miền dữ liệu nhỏ hơn block_count * unit, chia trực tiếp theo quotient/remainder
        // để bảo đảm vẫn đủ block_count block không rỗng và phủ kín [0, odd_count).
        const std::size_t q = odd_count / block_count;
        const std::size_t r = odd_count % block_count;

        for (std::size_t b = 0; b < block_count; ++b) {
            const std::size_t begin = b * q + std::min(b, r);
            const std::size_t len = q + (b < r ? 1 : 0);
            blocks.push_back(DomainBlock{begin, begin + len});
        }
    }

    return blocks;
}

bool find_first_odd_multiple_in_range(
    Limit low,
    Limit high_exclusive,
    Limit p,
    Limit& first_out
) {
    if (p < 3 || (p & Limit{1}) == 0 || low >= high_exclusive ||
        low < 3 || (low & Limit{1}) == 0) {
        return false;
    }

    // Dừng an toàn không tràn số khi p * p >= high_exclusive.
    if (p > (high_exclusive - 1) / p) {
        return false;
    }

    // Tìm bội nhỏ nhất của p không nhỏ hơn low mà không tính low + p - 1 (tránh overflow).
    const Limit rem = low % p;
    Limit first = low;
    if (rem != 0) {
        const Limit add = p - rem;
        if (first > std::numeric_limits<Limit>::max() - add) {
            return false;
        }
        first += add;
    }

    // Chỉ xét bội lẻ của số nguyên tố lẻ p.
    if ((first & Limit{1}) == 0) {
        if (first > std::numeric_limits<Limit>::max() - p) {
            return false;
        }
        first += p;
    }

    // Không đánh dấu bội nhỏ hơn p*p (p*p an toàn do điều kiện dừng ở trên).
    const Limit square = p * p;
    if (first < square) {
        first = square;
    }

    if (first >= high_exclusive) {
        return false;
    }

    first_out = first;
    return true;
}

void mark_domain_block(
    std::uint8_t* is_composite,
    std::size_t odd_count,
    const DomainBlock& block,
    const PrimeList& odd_base_primes
) {
    if (block.begin > block.end || block.end > odd_count) {
        throw std::out_of_range("DomainBlock is out of range for odd_count");
    }

    if (block.begin == block.end) {
        return;
    }

    if (is_composite == nullptr) {
        throw std::invalid_argument("is_composite buffer must not be null");
    }

    const Limit low = static_cast<Limit>(2) * block.begin + 3;
    const Limit high_exclusive = static_cast<Limit>(2) * block.end + 3;

    for (Prime base_p : odd_base_primes) {
        const Limit p = base_p;

        // Danh sách odd_base_primes tăng dần: khi p*p >= high_exclusive có thể dừng ngay.
        if (p > (high_exclusive - 1) / p) {
            break;
        }

        Limit first = 0;
        if (!find_first_odd_multiple_in_range(low, high_exclusive, p, first)) {
            continue;
        }

        // Trong không gian chỉ số odd-only, bước nhảy giữa hai bội lẻ liên tiếp của p là p.
        std::size_t idx =
            block.begin + static_cast<std::size_t>((first - low) / 2);
        const std::size_t step = static_cast<std::size_t>(p);

        while (idx < block.end) {
            is_composite[idx] = 1;
            if (block.end - idx <= step) {
                break;
            }
            idx += step;
        }
    }
}

DomainBlockResult scan_domain_block(
    const std::uint8_t* is_composite,
    const DomainBlock& block,
    bool collect_primes
) {
    DomainBlockResult result;
    if (block.begin > block.end) {
        throw std::out_of_range("DomainBlock has begin > end");
    }

    if (block.begin == block.end) {
        return result;
    }

    if (is_composite == nullptr) {
        throw std::invalid_argument("is_composite buffer must not be null");
    }

    if (collect_primes) {
        result.primes.reserve(estimate_block_primes(block));
    }

    std::uint64_t local_count = 0;
    for (std::size_t idx = block.begin; idx < block.end; ++idx) {
        if (!is_composite[idx]) {
            ++local_count;
            if (collect_primes) {
                result.primes.push_back(static_cast<Prime>(2 * idx + 3));
            }
        }
    }

    result.count = local_count;
    return result;
}

SieveResult openmp_sieve_domain(const SieveConfig& config) {
    validate_domain_config(config);

    SieveResult result;
    result.actual_threads = 1;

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

    // Cấp phát mảng toàn cục O(N) căn chỉnh 64 byte chuẩn C++17 và khởi tạo 0.
    AlignedByteBuffer is_composite(odd_count);

    // Sinh Base Primes lẻ <= floor(sqrt(N)) trong Init Phase.
    const Limit sqrt_n = integer_sqrt(config.n);
    const PrimeList odd_base_primes = generate_odd_base_primes(sqrt_n);

    // Chỉ vào đường chạy song song khi có >= 2 thread và có đủ ứng viên để bảo đảm B >= T.
    const bool use_parallel =
        (config.num_threads > 1) &&
        (odd_count >= static_cast<std::size_t>(config.num_threads));

    std::size_t requested_blocks = 1;
    if (use_parallel) {
        const std::size_t threads_u = static_cast<std::size_t>(config.num_threads);
        if (config.v2_domain_blocks_per_thread >
            std::numeric_limits<std::size_t>::max() / threads_u) {
            throw std::overflow_error("Requested domain block count overflows size_t");
        }
        requested_blocks = threads_u * config.v2_domain_blocks_per_thread;
    }

    const std::vector<DomainBlock> blocks = make_domain_blocks(
        odd_count,
        requested_blocks,
        kTargetCacheLineBytes
    );

    if (blocks.size() >
        static_cast<std::size_t>(std::numeric_limits<std::int64_t>::max())) {
        throw std::overflow_error("Domain block count exceeds OpenMP int64_t limit");
    }

    std::vector<AlignedPrimeSlot> block_primes;
    if (collect_primes) {
        block_primes.resize(blocks.size());
    }

    if (use_parallel) {
        configure_openmp_schedule(
            config.schedule,
            config.v2_domain_chunk_blocks
        );
    }

    const auto init_end = Clock::now();
    result.init_ms = elapsed_ms(init_start, init_end);

    // =========================
    // COMPUTE PHASE
    // =========================
    const auto compute_start = Clock::now();

    std::uint64_t odd_prime_count = 0;

    if (!use_parallel) {
        result.actual_threads = 1;
        for (std::size_t b = 0; b < blocks.size(); ++b) {
            mark_domain_block(
                is_composite.data(),
                odd_count,
                blocks[b],
                odd_base_primes
            );
            DomainBlockResult local = scan_domain_block(
                is_composite.data(),
                blocks[b],
                collect_primes
            );
            odd_prime_count += local.count;
            if (collect_primes) {
                block_primes[b].primes = std::move(local.primes);
            }
        }
    } else {
        const std::int64_t total_blocks = static_cast<std::int64_t>(blocks.size());
        std::exception_ptr worker_error = nullptr;
        std::atomic<bool> has_error{false};

        #pragma omp parallel num_threads(config.num_threads) reduction(+ : odd_prime_count)
        {
            #pragma omp single nowait
            {
                result.actual_threads = omp_get_num_threads();
            }

            #pragma omp for schedule(runtime)
            for (std::int64_t b = 0; b < total_blocks; ++b) {
                if (has_error.load(std::memory_order_relaxed)) {
                    continue;
                }
                try {
                    const std::size_t bi = static_cast<std::size_t>(b);
                    mark_domain_block(
                        is_composite.data(),
                        odd_count,
                        blocks[bi],
                        odd_base_primes
                    );
                    DomainBlockResult local = scan_domain_block(
                        is_composite.data(),
                        blocks[bi],
                        collect_primes
                    );
                    odd_prime_count += local.count;
                    if (collect_primes) {
                        block_primes[bi].primes = std::move(local.primes);
                    }
                } catch (...) {
                    if (!has_error.exchange(true, std::memory_order_relaxed)) {
                        #pragma omp critical(v2_domain_error_capture)
                        {
                            worker_error = std::current_exception();
                        }
                    }
                }
            }
        }

        if (worker_error) {
            std::rethrow_exception(worker_error);
        }
    }

    // Tổng hợp cuối cùng: cộng số nguyên tố 2 đúng một lần (vì N >= 2).
    result.count = 1 + odd_prime_count;

    if (collect_primes) {
        result.primes.reserve(static_cast<std::size_t>(result.count));
        result.primes.push_back(2);

        // Nối kết quả theo đúng thứ tự block tăng dần để giữ danh sách tăng nghiêm ngặt.
        for (const AlignedPrimeSlot& slot : block_primes) {
            result.primes.insert(
                result.primes.end(),
                slot.primes.begin(),
                slot.primes.end()
            );
        }
    }

    const auto compute_end = Clock::now();
    result.compute_ms = elapsed_ms(compute_start, compute_end);

    return result;
}

} // namespace sieve