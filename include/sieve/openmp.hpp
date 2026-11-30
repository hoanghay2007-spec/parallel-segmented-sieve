
#ifndef SIEVE_OPENMP_HPP
#define SIEVE_OPENMP_HPP

#include "sieve/common.hpp"

namespace sieve {

SieveResult openmp_sieve(const SieveConfig& config);

} // namespace sieve

#endif // SIEVE_OPENMP_HPP
