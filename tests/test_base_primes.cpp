
#include "sieve/segmented.hpp"

#include <cstdint>
#include <iostream>
#include <stdexcept>

using namespace sieve;

void require(bool condition, const char* message) {
    if (!condition) {
        throw std::runtime_error(message);
    }
}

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
        require(is_prime_reference(primes[i]), "Base prime list contains a composite");

        if (i > 0) {
            require(primes[i - 1] < primes[i], "Base prime list is not strictly increasing");
        }
    }

    // Kiểm tra không bỏ sót số nguyên tố.
    std::size_t index = 0;

    for (Limit x = 2; x <= limit; ++x) {
        if (is_prime_reference(static_cast<Prime>(x))) {
            require(index < primes.size(), "Base prime list is missing a prime");
            require(primes[index] == x, "Base prime list contains an incorrect value");
            ++index;
        }
    }

    // Đảm bảo không có phần tử thừa.
    require(index == primes.size(), "Base prime list contains extra values");
}

int main() {
    // Kiểm tra các trường hợp nhỏ.
    require(generate_base_primes(0) == PrimeList{}, "N=0");
    require(generate_base_primes(1) == PrimeList{}, "N=1");
    require(generate_base_primes(2) == PrimeList{}, "N=2");
    require(generate_base_primes(3) == PrimeList{}, "N=3");
    require(generate_base_primes(4) == PrimeList{2}, "N=4");
    require(generate_base_primes(9) == (PrimeList{2, 3}), "N=9");
    require(generate_base_primes(25) == (PrimeList{2, 3, 5}), "N=25");
    require(generate_base_primes(100) == (PrimeList{2, 3, 5, 7}), "N=100");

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

    require(exception_thrown, "Out-of-range N must throw invalid_argument");

    std::cout << "All Base Primes tests passed.\n";

    return 0;
}
