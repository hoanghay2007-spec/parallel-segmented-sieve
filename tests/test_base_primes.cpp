
#include "sieve/segmented.hpp"

#include <cassert>
#include <cstdint>
#include <iostream>
#include <stdexcept>

using namespace sieve;

// Kiểm tra một số có phải số nguyên tố hay không.
bool is_prime_reference(Prime n) {
    if (n < 2) {
        return false;
    }

    for (Prime i = 2; i <= n / i; ++i) {
        if (n % i == 0) {
            return false;
        }
    }

    return true;
}

// Kiểm tra danh sách Base Primes.
void verify_base_primes(Limit n) {
    const PrimeList primes = generate_base_primes(n);

    // Tính căn bậc hai nguyên của n.
    Limit limit = 0;

    while (limit + 1 <= n / (limit + 1)) {
        ++limit;
    }

    // Kiểm tra thứ tự tăng dần và tính nguyên tố.
    for (std::size_t i = 0; i < primes.size(); ++i) {
        assert(is_prime_reference(primes[i]));

        if (i > 0) {
            assert(primes[i - 1] < primes[i]);
        }
    }

    // Kiểm tra không bỏ sót số nguyên tố.
    std::size_t index = 0;

    for (Limit x = 2; x <= limit; ++x) {
        if (is_prime_reference(static_cast<Prime>(x))) {
            assert(index < primes.size());
            assert(primes[index] == x);
            ++index;
        }
    }

    // Đảm bảo không có phần tử thừa.
    assert(index == primes.size());
}

int main() {
    // Kiểm tra các trường hợp nhỏ.
    assert(generate_base_primes(0) == PrimeList{});
    assert(generate_base_primes(1) == PrimeList{});
    assert(generate_base_primes(2) == PrimeList{});
    assert(generate_base_primes(3) == PrimeList{});
    assert(generate_base_primes(4) == PrimeList{2});
    assert(generate_base_primes(9) == (PrimeList{2, 3}));
    assert(generate_base_primes(25) == (PrimeList{2, 3, 5}));
    assert(generate_base_primes(100) == (PrimeList{2, 3, 5, 7}));

    // Kiểm tra tính đúng đắn với nhiều giới hạn.
    verify_base_primes(100);
    verify_base_primes(10000);
    verify_base_primes(1000000);

    // Kiểm tra chính sách từ chối đầu vào vượt giới hạn.
    bool exception_thrown = false;

    try {
        generate_base_primes(
            static_cast<Limit>(UINT32_MAX) + 1
        );
    } catch (const std::invalid_argument&) {
        exception_thrown = true;
    }

    assert(exception_thrown);

    std::cout << "All Base Primes tests passed.\n";

    return 0;
}
