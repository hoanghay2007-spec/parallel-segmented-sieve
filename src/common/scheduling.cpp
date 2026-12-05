#include "sieve/scheduling.hpp"

#include <omp.h>

#include <stdexcept>

namespace sieve {

// Đặt chính sách lập lịch cho các vòng lặp dùng schedule(runtime).
// Gọi hàm này bên ngoài vùng parallel, trước khi chạy V2 hoặc V3-P.
// Đơn vị của chunk_size do vòng lặp quyết định:
//   V2   : số lần lặp của vòng đánh dấu bội
//   V3-P : số segment
void configure_openmp_schedule(SchedulePolicy policy, int chunk_size) {
    // OpenMP tự thay chunk < 1 bằng giá trị mặc định, khi đó cấu hình
    // thực tế khác với cấu hình được ghi lại, nên báo lỗi ngay.
    if (chunk_size < 1) {
        throw std::invalid_argument("chunk_size must be >= 1");
    }

    switch (policy) {
        case SchedulePolicy::Static:
            omp_set_schedule(omp_sched_static, chunk_size);
            return;
        case SchedulePolicy::Dynamic:
            omp_set_schedule(omp_sched_dynamic, chunk_size);
            return;
    }

    throw std::invalid_argument("unknown schedule policy");
}

} // namespace sieve
