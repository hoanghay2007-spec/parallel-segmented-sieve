
#ifndef SIEVE_SEGMENTED_HPP
#define SIEVE_SEGMENTED_HPP

#include "sieve/common.hpp"

namespace sieve {

// Generate base primes up to floor(sqrt(n)).
PrimeList generate_base_primes(Limit n);

// Serial Segmented Sieve
SieveResult segmented_sieve_serial(const SieveConfig& config);

// Parallel Segmented Sieve using OpenMP
SieveResult segmented_sieve_omp(const SieveConfig& config);

} // namespace sieve

#endif
