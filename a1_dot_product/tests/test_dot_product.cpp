#include "dot_product.h"

#include <cmath>
#include <cstddef>
#include <cstdint>
#include <iostream>
#include <stdexcept>
#include <string>
#include <vector>

using namespace dotprod;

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

double rel_error(double got, long double expected) {
    const long double diff = std::fabs(static_cast<long double>(got) - expected);
    const long double denom = std::fabs(expected) > 1.0L ? std::fabs(expected) : 1.0L;
    return static_cast<double>(diff / denom);
}

// 1. Kiem thu tuan tu va cac truong hop biet truoc dap an (5.2.1)
void test_sequential_known_answers() {
    require(compute_dot_product_seq(nullptr, nullptr, 0) == 0.0, "Seq N=0 must be 0.0");

    const std::vector<double> a1 = {3.5};
    const std::vector<double> b1 = {-2.0};
    require(std::fabs(compute_dot_product_seq(a1.data(), b1.data(), 1) - (-7.0)) < 1e-15,
            "Seq N=1 mismatch");

    const std::vector<double> a3 = {1.0, 2.0, 3.0};
    const std::vector<double> b3 = {4.0, 5.0, 6.0};
    require(std::fabs(compute_dot_product_seq(a3.data(), b3.data(), 3) - 32.0) < 1e-15,
            "Seq [1,2,3].[4,5,6] must be 32");

    const std::vector<double> ortho_a = {1.0, 0.0, -2.0, 4.0};
    const std::vector<double> ortho_b = {2.0, 99.0, 1.0, 0.0};
    require(std::fabs(compute_dot_product_seq(ortho_a.data(), ortho_b.data(), 4)) < 1e-15,
            "Orthogonal vectors dot product must be 0");

    const std::vector<double> zeros(100, 0.0);
    const std::vector<double> ones(100, 1.0);
    require(compute_dot_product_seq(zeros.data(), ones.data(), 100) == 0.0,
            "Zero vector dot product must be 0");
}

// 2. Kiem thu song song, truong hop bien (N=0, N<T) va tinh tuong duong (5.2.2 & 5.2.3)
void test_parallel_equivalence_and_edges() {
    const std::size_t edge_sizes[] = {
        0, 1, 2, 3, 4, 5, 7, 8, 9, 15, 16, 17, 31, 32, 33, 63, 64, 65, 100, 1000
    };
    const int thread_counts[] = {1, 2, 4, 8, 12};
    const int chunks[] = {0, 1, 4, 16};

    for (std::size_t n : edge_sizes) {
        std::vector<double> a;
        std::vector<double> b;
        initialize_vectors(a, b, n, 123);

        const double seq_val = compute_dot_product_seq(a.data(), b.data(), n);
        const long double ref_val = compute_dot_product_reference(a.data(), b.data(), n);
        require(rel_error(seq_val, ref_val) < 1e-12,
                "Seq vs Kahan reference mismatch at N=" + std::to_string(n));

        for (int threads : thread_counts) {
            for (SchedulePolicy policy : {SchedulePolicy::Static, SchedulePolicy::Dynamic}) {
                for (int chunk : chunks) {
                    int actual_threads = 0;
                    const double omp_val = compute_dot_product_omp(
                        a.data(), b.data(), n, threads, policy, chunk, actual_threads
                    );

                    require(actual_threads >= 1 && actual_threads <= threads,
                            "actual_threads out of [1, requested]");
                    if (threads == 1 || n == 0) {
                        require(actual_threads == 1,
                                "actual_threads must be 1 for T=1 or N=0");
                    }
                    require(std::isfinite(omp_val), "OMP returned non-finite value");
                    require(rel_error(omp_val, ref_val) < 1e-11,
                            "OMP vs reference mismatch at N=" + std::to_string(n));
                    require(rel_error(omp_val, static_cast<long double>(seq_val)) < 1e-11,
                            "OMP vs Seq mismatch at N=" + std::to_string(n));
                }
            }
        }
    }
}

// 3. Kiem thu sai so so thuc dau phay dong (tuong duong + triet tieu dau xen ke) (5.2.4)
void test_floating_point_accuracy_and_cancellation() {
    // a) Kich thuoc lon hon doi chieu Kahan long double
    for (std::size_t n : {std::size_t{100'000}, std::size_t{1'000'000}}) {
        DotProductConfig cfg;
        cfg.n = n;
        cfg.num_threads = 8;
        cfg.schedule = SchedulePolicy::Static;
        cfg.chunk_size = 0;
        cfg.seed = 2026;

        const DotProductResult seq = dot_product_seq(cfg);
        const DotProductResult omp = dot_product_omp(cfg);

        std::vector<double> a;
        std::vector<double> b;
        initialize_vectors(a, b, n, cfg.seed);
        const long double ref = compute_dot_product_reference(a.data(), b.data(), n);

        require(seq.actual_threads == 1, "dot_product_seq must report actual_threads=1");
        require(omp.actual_threads >= 1 && omp.actual_threads <= cfg.num_threads,
                "dot_product_omp actual_threads out of range");
        require(rel_error(seq.value, ref) < 1e-11, "Seq large-N relative error too high");
        require(rel_error(omp.value, ref) < 1e-11, "OMP large-N relative error too high");
        require(rel_error(omp.value, static_cast<long double>(seq.value)) < 1e-11,
                "OMP vs Seq large-N relative error too high");
    }

    // b) Vector xen ke dau (+/-) kiem tra tinh on dinh duoi triet tieu
    const std::size_t m = 50'000;
    std::vector<double> a(m);
    std::vector<double> b(m);
    for (std::size_t i = 0; i < m; ++i) {
        a[i] = (i % 2 == 0) ? 1.5 : -1.5;
        b[i] = 1.0 + 1e-3 * static_cast<double>(i % 7);
    }

    const long double ref = compute_dot_product_reference(a.data(), b.data(), m);
    const double seq_val = compute_dot_product_seq(a.data(), b.data(), m);
    int actual = 0;
    const double omp_val = compute_dot_product_omp(
        a.data(), b.data(), m, 12, SchedulePolicy::Dynamic, 256, actual
    );

    // Do tong gan triet tieu, kiem tra sai so tuyet doi va tuong doi so voi chuan Kahan.
    require(std::fabs(static_cast<long double>(seq_val) - ref) < 1e-9L,
            "Cancellation Seq error exceeded bound");
    require(std::fabs(static_cast<long double>(omp_val) - ref) < 1e-9L,
            "Cancellation OMP error exceeded bound");
}

// 4. Stress test da luong lap lai 20 luot (phat hien race condition / bat dinh)
void test_dynamic_stress() {
    const std::size_t n = 200'000;
    std::vector<double> a;
    std::vector<double> b;
    initialize_vectors(a, b, n, 999);
    const long double ref = compute_dot_product_reference(a.data(), b.data(), n);

    for (int repeat = 0; repeat < 20; ++repeat) {
        int actual = 0;
        const double val = compute_dot_product_omp(
            a.data(), b.data(), n, 12, SchedulePolicy::Dynamic, 64, actual
        );
        require(actual >= 1 && actual <= 12, "Stress test actual_threads out of bounds");
        require(rel_error(val, ref) < 1e-11,
                "Stress test mismatch at repeat " + std::to_string(repeat));
    }
}

// 5. Kiem tra tu choi tham so khong hop le
void test_invalid_inputs() {
    DotProductConfig bad;
    bad.n = 100;
    bad.num_threads = 0;
    require_invalid_argument([&] { (void)dot_product_omp(bad); }, "Must reject num_threads=0");

    bad.num_threads = 4;
    bad.chunk_size = -1;
    require_invalid_argument([&] { (void)dot_product_omp(bad); }, "Must reject chunk_size < 0");

    bad.chunk_size = 0;
    bad.schedule = static_cast<SchedulePolicy>(99);
    require_invalid_argument([&] { (void)dot_product_omp(bad); }, "Must reject invalid schedule");

    require_invalid_argument(
        [] { (void)compute_dot_product_seq(nullptr, nullptr, 10); },
        "Seq kernel must reject null pointers when n > 0"
    );
    require_invalid_argument(
        [] {
            int actual = 0;
            (void)compute_dot_product_omp(nullptr, nullptr, 10, 2, SchedulePolicy::Static, 0, actual);
        },
        "OMP kernel must reject null pointers when n > 0"
    );
}

}  // namespace

int main() {
    try {
        test_sequential_known_answers();
        test_parallel_equivalence_and_edges();
        test_floating_point_accuracy_and_cancellation();
        test_dynamic_stress();
        test_invalid_inputs();
        std::cout << "All A1 Dot Product tests passed.\n";
        return 0;
    } catch (const std::exception& error) {
        std::cerr << "A1 TEST FAILED: " << error.what() << '\n';
        return 1;
    }
}