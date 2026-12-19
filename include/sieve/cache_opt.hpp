
#ifndef SIEVE_CACHE_OPT_HPP
#define SIEVE_CACHE_OPT_HPP

#include "sieve/common.hpp"

namespace sieve {

// Cache-oriented Segmented Sieve tuần tự.
SieveResult segmented_sieve_cache_serial(
    const SieveConfig& config
);

// Cache-oriented Segmented Sieve song song bằng OpenMP.
SieveResult segmented_sieve_cache_omp(
    const SieveConfig& config
);

} // namespace sieve

#endif // SIEVE_CACHE_OPT_HPP
