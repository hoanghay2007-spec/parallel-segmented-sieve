#ifndef A1_DOT_PRODUCT_H
#define A1_DOT_PRODUCT_H

#include <cstddef>
#include <cstdint>
#include <vector>

namespace dotprod {

enum class SchedulePolicy {
    Static,
    Dynamic
};

struct DotProductConfig {
    std::size_t n = 0;
    int num_threads = 1;
    SchedulePolicy schedule = SchedulePolicy::Static;

    // chunk_size == 0: dung mac dinh cua OpenMP runtime
    // (Static: chia khoi lien tuc can bang; Dynamic: mac dinh 1).
    // chunk_size > 0: chi dinh tuong minh so phan tu moi chunk.
    int chunk_size = 0;

    std::uint64_t seed = 42;
};

struct DotProductResult {
    double value = 0.0;
    double init_ms = 0.0;
    double compute_ms = 0.0;
    int actual_threads = 1;
};

// Kiem tra tinh hop le cua cau hinh; nem std::invalid_argument neu khong hop le.
void validate_dot_product_config(const DotProductConfig& config);

// Khoi tao tat dinh hai vector double (gia tri trong [0.25, 1.25), kha chuyen giua moi OS/compiler).
void initialize_vectors(
    std::vector<double>& a,
    std::vector<double>& b,
    std::size_t n,
    std::uint64_t seed = 42
);

// Loi tinh tich vo huong thuan (phuc vu unit test doc lap tren du lieu tuy chinh).
double compute_dot_product_seq(const double* a, const double* b, std::size_t n);

double compute_dot_product_omp(
    const double* a,
    const double* b,
    std::size_t n,
    int num_threads,
    SchedulePolicy schedule,
    int chunk_size,
    int& actual_threads_out
);

// Ham tham chieu do chinh xac cao (Kahan compensated summation tren long double) dung cho kiem thu.
long double compute_dot_product_reference(const double* a, const double* b, std::size_t n);

// Entry point day du tach bach Init Phase va Compute Phase.
DotProductResult dot_product_seq(const DotProductConfig& config);
DotProductResult dot_product_omp(const DotProductConfig& config);

}  // namespace dotprod

#endif  // A1_DOT_PRODUCT_H