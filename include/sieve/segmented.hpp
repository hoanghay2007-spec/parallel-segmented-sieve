#ifndef SIEVE_SEGMENTED_HPP
#define SIEVE_SEGMENTED_HPP

#include "sieve/common.hpp"

namespace sieve {

SieveResult segmented_sieve_serial(const SieveConfig& config);

SieveResult segmented_sieve_omp(const SieveConfig& config);

} // namespace sieve

#endif