#include "sieve/common.hpp"
#include "sieve/openmp.hpp"
#include "sieve/scheduling.hpp"
#include "sieve/segmented.hpp"
#include "sieve/sequential.hpp"

#include <charconv>
#include <chrono>
#include <cstdint>
#include <fstream>
#include <iostream>
#include <limits>
#include <stdexcept>
#include <string>
#include <system_error>

// CMake truyền cờ biên dịch thật vào đây để ghi kèm từng dòng kết quả.
#ifndef SIEVE_COMPILER_FLAGS
#define SIEVE_COMPILER_FLAGS "unknown"
#endif

namespace {

using Clock = std::chrono::steady_clock;

enum class Variant { V1, V2, V3S, V3P };

struct Options {
    Variant variant = Variant::V1;
    sieve::SieveConfig config;
    int runs = 5;
    int warmup = 1;
    std::string io_file;  // rỗng: không ghi danh sách số nguyên tố ra file
    bool show_help = false;
};

const char* const kUsage =
    "Usage: benchmark --variant <v1|v2|v3s|v3p> --n <N> [options]\n"
    "  --threads <T>                 default: 1 for v1/v3s, 8 for v2/v3p\n"
    "  --segment-bytes <B>           default: 32768\n"
    "  --schedule <static|dynamic>   default: static\n"
    "  --chunk <C>                   default: 16384 for v2, 1 for v3p\n"
    "  --output <count|collect>      default: count\n"
    "  --runs <R>                    default: 5\n"
    "  --warmup <W>                  default: 1 (not reported)\n"
    "  --io-file <path>              write collected primes here, timed as io_ms\n"
    "  --help\n"
    "Prints a CSV header and one row per measured run.\n";

// Đọc số nguyên trong [min, max]. Từ chối chuỗi có ký tự thừa như "10abc"
// để cấu hình chạy luôn đúng với cấu hình người dùng đã gõ.
std::uint64_t parse_integer(const std::string& name, const std::string& text,
                            std::uint64_t min, std::uint64_t max) {
    std::uint64_t value = 0;
    const char* const end = text.data() + text.size();
    const auto [ptr, ec] = std::from_chars(text.data(), end, value);
    if (ec != std::errc{} || ptr != end || value < min || value > max) {
        throw std::invalid_argument(
            name + " must be an integer in [" + std::to_string(min) + ", " +
            std::to_string(max) + "], got '" + text + "'");
    }
    return value;
}

Variant parse_variant(const std::string& text) {
    if (text == "v1") return Variant::V1;
    if (text == "v2") return Variant::V2;
    if (text == "v3s") return Variant::V3S;
    if (text == "v3p") return Variant::V3P;
    throw std::invalid_argument("unknown variant '" + text + "'");
}

const char* variant_name(Variant variant) {
    switch (variant) {
        case Variant::V1: return "v1";
        case Variant::V2: return "v2";
        case Variant::V3S: return "v3s";
        case Variant::V3P: return "v3p";
    }
    return "unknown";
}

Options parse_options(int argc, char** argv) {
    constexpr std::uint64_t kMaxInt = std::numeric_limits<int>::max();
    // Prime là uint32_t nên N không được vượt quá giới hạn của kiểu này.
    constexpr std::uint64_t kMaxN = std::numeric_limits<sieve::Prime>::max();

    Options options;
    sieve::SieveConfig& config = options.config;
    bool has_variant = false;
    bool has_n = false;
    int threads = 0;  // 0: người dùng không truyền, dùng mặc định
    int chunk = 0;

    for (int i = 1; i < argc; ++i) {
        const std::string name = argv[i];
        if (name == "--help") {
            options.show_help = true;
            return options;
        }
        if (i + 1 >= argc) {
            throw std::invalid_argument("unknown option or missing value: " + name);
        }
        const std::string value = argv[++i];

        if (name == "--variant") {
            options.variant = parse_variant(value);
            has_variant = true;
        } else if (name == "--n") {
            config.n = parse_integer(name, value, 0, kMaxN);
            has_n = true;
        } else if (name == "--threads") {
            threads = static_cast<int>(parse_integer(name, value, 1, kMaxInt));
        } else if (name == "--segment-bytes") {
            config.segment_bytes =
                static_cast<std::size_t>(parse_integer(name, value, 1, kMaxInt));
        } else if (name == "--schedule") {
            if (value == "static") {
                config.schedule = sieve::SchedulePolicy::Static;
            } else if (value == "dynamic") {
                config.schedule = sieve::SchedulePolicy::Dynamic;
            } else {
                throw std::invalid_argument("unknown schedule '" + value + "'");
            }
        } else if (name == "--chunk") {
            chunk = static_cast<int>(parse_integer(name, value, 1, kMaxInt));
        } else if (name == "--output") {
            if (value == "count") {
                config.output_mode = sieve::OutputMode::CountOnly;
            } else if (value == "collect") {
                config.output_mode = sieve::OutputMode::CollectPrimes;
            } else {
                throw std::invalid_argument("unknown output mode '" + value + "'");
            }
        } else if (name == "--runs") {
            options.runs = static_cast<int>(parse_integer(name, value, 1, kMaxInt));
        } else if (name == "--warmup") {
            options.warmup = static_cast<int>(parse_integer(name, value, 0, kMaxInt));
        } else if (name == "--io-file") {
            options.io_file = value;
        } else {
            throw std::invalid_argument("unknown option '" + name + "'");
        }
    }

    if (!has_variant || !has_n) {
        throw std::invalid_argument("--variant and --n are required");
    }

    // Áp dụng mặc định sau vòng lặp vì chúng phụ thuộc vào variant,
    // trong khi các tham số có thể được truyền theo thứ tự bất kỳ.
    const bool is_serial =
        options.variant == Variant::V1 || options.variant == Variant::V3S;
    if (is_serial && threads > 1) {
        throw std::invalid_argument("v1 and v3s only run with 1 thread");
    }
    config.num_threads = threads != 0 ? threads : (is_serial ? 1 : 8);

    // Đơn vị chunk của V2 và V3-P khác nhau nên lưu vào hai trường riêng.
    config.v2_mark_chunk_size = 16384;
    config.v3_segment_chunk_size = 1;
    if (chunk != 0) {
        if (options.variant == Variant::V2) {
            config.v2_mark_chunk_size = chunk;
        } else if (options.variant == Variant::V3P) {
            config.v3_segment_chunk_size = chunk;
        } else {
            throw std::invalid_argument("--chunk only applies to v2 and v3p");
        }
    }
    return options;
}

double elapsed_ms(Clock::time_point start) {
    return std::chrono::duration<double, std::milli>(Clock::now() - start).count();
}

sieve::SieveResult run_variant(Variant variant, const sieve::SieveConfig& config) {
    switch (variant) {
        case Variant::V1: return sieve::sequential_sieve(config);
        case Variant::V2: return sieve::openmp_sieve(config);
        case Variant::V3S: return sieve::segmented_sieve_serial(config);
        case Variant::V3P: return sieve::segmented_sieve_omp(config);
    }
    throw std::logic_error("unhandled variant");
}

// So count với số lượng số nguyên tố đã biết tại các lũy thừa của 10.
// Với N khác, trả "unverified" thay vì coi như đúng.
const char* check_result(const sieve::SieveConfig& config,
                         const sieve::SieveResult& result) {
    if (config.output_mode == sieve::OutputMode::CountOnly) {
        if (!result.primes.empty()) return "fail";
    } else {
        if (result.primes.size() != result.count) return "fail";
        for (std::size_t i = 1; i < result.primes.size(); ++i) {
            if (result.primes[i - 1] >= result.primes[i]) return "fail";
        }
    }

    constexpr std::uint64_t kKnownCounts[] = {
        4, 25, 168, 1229, 9592, 78498, 664579, 5761455, 50847534};
    std::uint64_t n = 10;
    for (const std::uint64_t expected : kKnownCounts) {
        if (config.n == n) return result.count == expected ? "pass" : "fail";
        n *= 10;
    }
    return "unverified";
}

// Ghi danh sách số nguyên tố dạng nhị phân và trả về thời gian ghi.
double write_primes(const std::string& path, const sieve::PrimeList& primes) {
    const auto start = Clock::now();
    std::ofstream file(path, std::ios::binary | std::ios::trunc);
    file.write(reinterpret_cast<const char*>(primes.data()),
               static_cast<std::streamsize>(primes.size() * sizeof(sieve::Prime)));
    file.close();
    if (!file) throw std::runtime_error("cannot write " + path);
    return elapsed_ms(start);
}

std::string compiler_name() {
#if defined(__clang__)
    return std::string("clang ") + __clang_version__;
#elif defined(__GNUC__)
    return std::string("g++ ") + __VERSION__;
#else
    return "unknown";
#endif
}

// Chạy warm-up rồi đo. Trả về false nếu có lần chạy cho kết quả sai.
bool run_benchmark(const Options& options) {
    const sieve::SieveConfig& config = options.config;
    const bool is_v2 = options.variant == Variant::V2;
    const bool is_parallel = is_v2 || options.variant == Variant::V3P;
    const bool is_segmented =
        options.variant == Variant::V3S || options.variant == Variant::V3P;
    const bool collects = config.output_mode == sieve::OutputMode::CollectPrimes;
    const int chunk =
        is_v2 ? config.v2_mark_chunk_size : config.v3_segment_chunk_size;

    if (is_parallel) sieve::configure_openmp_schedule(config.schedule, chunk);

    std::cout << "variant,N,threads,segment_bytes,schedule,chunk_size,"
                 "output_mode,run_id,init_ms,compute_ms,io_ms,total_ms,"
                 "count,correctness,compiler,compiler_flags\n";

    for (int i = 0; i < options.warmup; ++i) run_variant(options.variant, config);

    bool all_correct = true;
    for (int run = 1; run <= options.runs; ++run) {
        const auto start = Clock::now();
        const sieve::SieveResult result = run_variant(options.variant, config);
        const double total_ms = elapsed_ms(start);

        const std::string correctness = check_result(config, result);
        if (correctness == "fail") all_correct = false;
        const double io_ms = collects && !options.io_file.empty()
                                 ? write_primes(options.io_file, result.primes)
                                 : 0.0;

        // Cột không áp dụng cho variant thì để trống.
        std::cout << variant_name(options.variant) << ',' << config.n << ','
                  << config.num_threads << ',';
        if (is_segmented) std::cout << config.segment_bytes;
        std::cout << ',';
        if (is_parallel) {
            std::cout << (config.schedule == sieve::SchedulePolicy::Static
                              ? "static"
                              : "dynamic")
                      << ',' << chunk;
        } else {
            std::cout << ',';
        }
        std::cout << ',' << (collects ? "collect" : "count") << ',' << run << ','
                  << result.init_ms << ',' << result.compute_ms << ',' << io_ms
                  << ',' << total_ms << ',' << result.count << ',' << correctness
                  << ",\"" << compiler_name() << "\",\"" << SIEVE_COMPILER_FLAGS
                  << "\"" << std::endl;
    }
    return all_correct;
}

} // namespace

int main(int argc, char** argv) {
    try {
        const Options options = parse_options(argc, argv);
        if (options.show_help) {
            std::cout << kUsage;
            return 0;
        }
        std::cout.setf(std::ios::fixed);
        std::cout.precision(4);
        return run_benchmark(options) ? 0 : 1;
    } catch (const std::invalid_argument& error) {
        std::cerr << "error: " << error.what() << "\n\n" << kUsage;
        return 2;
    } catch (const std::exception& error) {
        std::cerr << "error: " << error.what() << '\n';
        return 3;
    }
}
