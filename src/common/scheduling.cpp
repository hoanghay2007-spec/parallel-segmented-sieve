#include "sieve/scheduling.hpp"

#include <omp.h>

#include <stdexcept>

namespace sieve {

void configure_openmp_schedule(SchedulePolicy policy, int chunk_size) {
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
