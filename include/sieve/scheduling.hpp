#ifndef SIEVE_SCHEDULING_HPP
#define SIEVE_SCHEDULING_HPP

#include "sieve/common.hpp"

namespace sieve {

// Configure the calling task's OpenMP run-sched-var before a parallel region.
void configure_openmp_schedule(SchedulePolicy policy, int chunk_size);

} // namespace sieve

#endif
