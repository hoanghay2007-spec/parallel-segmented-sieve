#ifndef SIEVE_SCHEDULING_HPP
#define SIEVE_SCHEDULING_HPP

#include "sieve/common.hpp"

namespace sieve {

void configure_openmp_schedule(
    SchedulePolicy policy,
    int chunk_size
);

} // namespace sieve

#endif