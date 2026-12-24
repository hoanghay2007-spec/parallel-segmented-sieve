#ifndef SIEVE_SCHEDULING_HPP
#define SIEVE_SCHEDULING_HPP

#include "sieve/common.hpp"
#include <omp.h>

namespace sieve {

// Configure the calling task's OpenMP run-sched-var before a parallel region.
void configure_openmp_schedule(SchedulePolicy policy, int chunk_size);

// Scoped scheduling configuration: saves and restores the task's existing
// run-sched-var and chunk size when the guard leaves scope.
class OpenMpScheduleGuard {
public:
    OpenMpScheduleGuard(SchedulePolicy policy, int chunk_size);
    ~OpenMpScheduleGuard();

    OpenMpScheduleGuard(const OpenMpScheduleGuard&) = delete;
    OpenMpScheduleGuard& operator=(const OpenMpScheduleGuard&) = delete;

private:
    omp_sched_t previous_kind_;
    int previous_chunk_;
};

} // namespace sieve

#endif
