#ifndef SIEVE_OPENMP_HPP
#define SIEVE_OPENMP_HPP

#include "sieve/common.hpp"

#include <cstddef>
#include <cstdint>
#include <vector>

namespace sieve {

// V2-legacy: OpenMP Baseline Sieve (song song hóa vòng đánh dấu theo từng base prime).
SieveResult openmp_sieve(const SieveConfig& config);

// Mô tả một block chỉ số nửa mở [begin, end) trên không gian odd-only.
struct DomainBlock {
    std::size_t begin = 0;
    std::size_t end = 0;
};

// Kết quả đếm/thu thập của một block sau khi đã hoàn tất đánh dấu.
struct DomainBlockResult {
    std::uint64_t count = 0;
    PrimeList primes;
};

// Tạo phân hoạch phủ kín [0, odd_count), không chồng lấn và không sinh block rỗng.
// Khi đủ số đơn vị align_bytes, ranh giới nội bộ được căn chỉnh theo bội số align_bytes.
std::vector<DomainBlock> make_domain_blocks(
    std::size_t odd_count,
    std::size_t requested_blocks,
    std::size_t align_bytes = 64
);

// Tìm bội lẻ nhỏ nhất first của số nguyên tố lẻ p thỏa mãn:
//   first >= low, first >= p*p, first % p == 0, first lẻ, first < high_exclusive.
// Trả về true và ghi kết quả vào first_out nếu tồn tại; ngược lại trả về false.
bool find_first_odd_multiple_in_range(
    Limit low,
    Limit high_exclusive,
    Limit p,
    Limit& first_out
);

// Đánh dấu toàn bộ hợp số lẻ bên trong block [block.begin, block.end) trên mảng odd-only.
void mark_domain_block(
    std::uint8_t* is_composite,
    std::size_t odd_count,
    const DomainBlock& block,
    const PrimeList& odd_base_primes
);

// Đếm (và thu thập nếu collect_primes=true) các số nguyên tố lẻ trong block đã đánh dấu xong.
DomainBlockResult scan_domain_block(
    const std::uint8_t* is_composite,
    const DomainBlock& block,
    bool collect_primes
);

// V2-domain: OpenMP Global-Array Sieve theo phân hoạch miền dữ liệu.
SieveResult openmp_sieve_domain(const SieveConfig& config);

} // namespace sieve

#endif // SIEVE_OPENMP_HPP