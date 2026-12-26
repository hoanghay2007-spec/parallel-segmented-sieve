#include "sieve/common.hpp"
#include "sieve/sequential.hpp"
#include "sieve/openmp.hpp"
#include "sieve/segmented.hpp"
#include "sieve/cache_opt.hpp"

#include <omp.h>

#include <array>
#include <chrono>
#include <cstddef>
#include <cstdint>
#include <cstdlib>
#include <filesystem>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <limits>
#include <stdexcept>
#include <string>
#include <vector>

namespace {

using Clock = std::chrono::steady_clock;

constexpr int REPEAT_COUNT = 15;

const std::array<sieve::Limit, 3> DATA_SIZES = {
    1'000'000ULL,
    10'000'000ULL,
    100'000'000ULL
};

using SieveFunction = sieve::SieveResult (*)(const sieve::SieveConfig&);

struct Algorithm {
    std::string name;
    SieveFunction function;
    bool parallel;
};

struct ComparisonPair {
    std::string pair_name;
    Algorithm baseline;
    Algorithm candidate;
};

struct BenchmarkRecord {
    std::string pair_name;
    std::string algorithm;
    std::string execution_mode;
    std::string order;

    sieve::Limit n;
    int repeat;
    int actual_threads;
    int requested_threads;
    std::string schedule;
    std::string output_mode;

    std::size_t segment_bytes;
    int v2_chunk_size;
    std::size_t v2_domain_blocks_per_thread;
    int v2_domain_chunk_blocks;
    int v3_chunk_size;

    double init_ms;
    double compute_ms;
    double io_ms;
    double total_ms;
    double marker_alloc_ms;
    double marker_init_ms;
    std::uint64_t marker_alloc_count;
    std::uint64_t marker_reuse_count;

    std::uint64_t prime_count;
    bool valid;
};

double elapsed_ms(Clock::time_point start, Clock::time_point end) {
    return std::chrono::duration<double, std::milli>(end - start).count();
}

std::size_t parse_positive_size(const std::string& raw, const std::string& name) {
    if (raw.empty() || raw.front() == '-') {
        throw std::invalid_argument(name + " must be positive");
    }
    std::size_t parsed_chars = 0;
    const unsigned long long parsed = std::stoull(raw, &parsed_chars);
    if (parsed_chars != raw.size() || parsed == 0 ||
        parsed > std::numeric_limits<std::size_t>::max()) {
        throw std::invalid_argument(name + " is out of range");
    }
    return static_cast<std::size_t>(parsed);
}

int parse_positive_int(const std::string& raw, const std::string& name) {
    if (raw.empty() || raw.front() == '-') {
        throw std::invalid_argument(name + " must be positive");
    }
    std::size_t parsed_chars = 0;
    const int parsed = std::stoi(raw, &parsed_chars);
    if (parsed_chars != raw.size() || parsed <= 0) {
        throw std::invalid_argument(name + " must be greater than zero");
    }
    return parsed;
}

std::string csv_escape(const std::string& value) {
    std::string escaped = "\"";
    for (char ch : value) {
        if (ch == '"') {
            escaped += "\"\"";
        } else {
            escaped += ch;
        }
    }
    escaped += "\"";
    return escaped;
}

std::vector<ComparisonPair> create_comparison_pairs() {
    return {
        {
            "V1 vs V2",
            {"V1", sieve::sequential_sieve, false},
            {"V2", sieve::openmp_sieve, true}
        },
        {
            "V1 vs V2-Domain",
            {"V1", sieve::sequential_sieve, false},
            {"V2-Domain", sieve::openmp_sieve_domain, true}
        },
        {
            "V2 vs V2-Domain",
            {"V2", sieve::openmp_sieve, true},
            {"V2-Domain", sieve::openmp_sieve_domain, true}
        },
        {
            "V1 vs V3-S",
            {"V1", sieve::sequential_sieve, false},
            {"V3-S", sieve::segmented_sieve_serial, false}
        },
        {
            "V3-S vs V3-P",
            {"V3-S", sieve::segmented_sieve_serial, false},
            {"V3-P", sieve::segmented_sieve_omp, true}
        },
        {
            "V1 vs V3-P",
            {"V1", sieve::sequential_sieve, false},
            {"V3-P", sieve::segmented_sieve_omp, true}
        },
        {
            "Cache-S vs Cache-P",
            {"Cache-S", sieve::segmented_sieve_cache_serial, false},
            {"Cache-P", sieve::segmented_sieve_cache_omp, true}
        },
        {
            "V3-S vs Cache-S",
            {"V3-S", sieve::segmented_sieve_serial, false},
            {"Cache-S", sieve::segmented_sieve_cache_serial, false}
        },
        {
            "V3-P vs Cache-P",
            {"V3-P", sieve::segmented_sieve_omp, true},
            {"Cache-P", sieve::segmented_sieve_cache_omp, true}
        }
    };
}

BenchmarkRecord run_once(
    const ComparisonPair& comparison,
    const Algorithm& algorithm,
    const sieve::SieveConfig& config,
    int repeat,
    std::uint64_t expected_count,
    const std::string& order
) {
    const auto total_start = Clock::now();
    sieve::SieveResult result = algorithm.function(config);
    const auto total_end = Clock::now();

    const bool valid = (result.count == expected_count);
    const int used_threads = result.actual_threads;
    const int requested_threads = config.num_threads;

    const std::string schedule_name =
        config.schedule == sieve::SchedulePolicy::Static ? "Static" : "Dynamic";

    return {
        comparison.pair_name,
        algorithm.name,
        algorithm.parallel ? "Parallel" : "Sequential",
        order,

        config.n,
        repeat,
        used_threads,
        requested_threads,
        schedule_name,
        config.output_mode == sieve::OutputMode::CountOnly ? "CountOnly" : "CollectPrimes",

        config.segment_bytes,
        config.v2_mark_chunk_size,
        config.v2_domain_blocks_per_thread,
        config.v2_domain_chunk_blocks,
        config.v3_segment_chunk_size,

        result.init_ms,
        result.compute_ms,
        0.0,
        elapsed_ms(total_start, total_end),
        result.marker_alloc_ms,
        result.marker_init_ms,
        result.marker_alloc_count,
        result.marker_reuse_count,
        result.count,
        valid
    };
}

void write_csv(
    const std::string& output_path,
    const std::vector<BenchmarkRecord>& records
) {
    const std::filesystem::path csv_path = std::filesystem::u8path(output_path);

    const std::filesystem::path parent_path = csv_path.parent_path();
    if (!parent_path.empty()) {
        std::filesystem::create_directories(parent_path);
    }

    if (std::filesystem::exists(csv_path)) {
        throw std::runtime_error(
            "Refusing to overwrite existing benchmark file: " + output_path
        );
    }

    std::ofstream output(csv_path);
    if (!output.is_open()) {
        throw std::runtime_error("Khong the mo tep CSV: " + output_path);
    }

    output
        << "pair,algorithm,execution_mode,order,"
        << "n,repeat,actual_threads,requested_threads,schedule,output_mode,"
        << "segment_bytes,v2_chunk_size,"
        << "v2_domain_blocks_per_thread,v2_domain_chunk_blocks,v3_chunk_size,"
        << "init_ms,compute_ms,io_ms,total_ms,"
        << "marker_alloc_ms,marker_init_ms,marker_alloc_count,marker_reuse_count,"
        << "prime_count,valid\n";

    output << std::fixed << std::setprecision(6);

    for (const auto& record : records) {
        output
            << csv_escape(record.pair_name) << ','
            << csv_escape(record.algorithm) << ','
            << csv_escape(record.execution_mode) << ','
            << csv_escape(record.order) << ','
            << record.n << ','
            << record.repeat << ','
            << record.actual_threads << ','
            << record.requested_threads << ','
            << csv_escape(record.schedule) << ','
            << csv_escape(record.output_mode) << ','
            << record.segment_bytes << ','
            << record.v2_chunk_size << ','
            << record.v2_domain_blocks_per_thread << ','
            << record.v2_domain_chunk_blocks << ','
            << record.v3_chunk_size << ','
            << record.init_ms << ','
            << record.compute_ms << ','
            << record.io_ms << ','
            << record.total_ms << ','
            << record.marker_alloc_ms << ','
            << record.marker_init_ms << ','
            << record.marker_alloc_count << ','
            << record.marker_reuse_count << ','
            << record.prime_count << ','
            << (record.valid ? 1 : 0)
            << '\n';
    }

    if (!output.good()) {
        throw std::runtime_error("Loi khi ghi tep CSV: " + output_path);
    }
}

} // namespace

int main(int argc, char* argv[]) {
    try {
        bool smoke_mode = false;
        int pos_argc = argc;
        if (pos_argc >= 2 && std::string(argv[pos_argc - 1]) == "--smoke") {
            smoke_mode = true;
            --pos_argc;
        }

        if (pos_argc > 9) {
            throw std::invalid_argument(
                "Usage: sieve_benchmark [output.csv] [threads] [segment_bytes] "
                "[static|dynamic] [v2_chunk] [v3_chunk] "
                "[v2_domain_blocks_per_thread] [v2_domain_chunk_blocks] [--smoke]"
            );
        }

        const std::string output_path =
            (pos_argc >= 2) ? argv[1] : "benchmark_results.csv";

        int num_threads = omp_get_max_threads();
        std::size_t segment_bytes = 32 * 1024;
        sieve::SchedulePolicy schedule = sieve::SchedulePolicy::Static;
        int v2_chunk_size = 1;
        int v3_chunk_size = 1;
        std::size_t v2_domain_blocks_per_thread = 4;
        int v2_domain_chunk_blocks = 1;

        if (pos_argc >= 3) {
            num_threads = parse_positive_int(argv[2], "threads");
        }
        if (pos_argc >= 4) {
            segment_bytes = parse_positive_size(argv[3], "segment_bytes");
        }
        if (pos_argc >= 5) {
            const std::string value = argv[4];
            if (value == "static") {
                schedule = sieve::SchedulePolicy::Static;
            } else if (value == "dynamic") {
                schedule = sieve::SchedulePolicy::Dynamic;
            } else {
                throw std::invalid_argument("schedule must be static or dynamic");
            }
        }
        if (pos_argc >= 6) {
            v2_chunk_size = parse_positive_int(argv[5], "v2_chunk");
        }
        if (pos_argc >= 7) {
            v3_chunk_size = parse_positive_int(argv[6], "v3_chunk");
        }
        if (pos_argc >= 8) {
            v2_domain_blocks_per_thread = parse_positive_size(
                argv[7], "v2_domain_blocks_per_thread"
            );
        }
        if (pos_argc >= 9) {
            v2_domain_chunk_blocks = parse_positive_int(
                argv[8], "v2_domain_chunk_blocks"
            );
        }

        omp_set_dynamic(0);
        omp_set_num_threads(num_threads);

        const auto comparisons = create_comparison_pairs();
        std::vector<BenchmarkRecord> records;

        const std::vector<sieve::Limit> data_sizes = smoke_mode
            ? std::vector<sieve::Limit>{10'000ULL}
            : std::vector<sieve::Limit>(DATA_SIZES.begin(), DATA_SIZES.end());
        const int repeat_count = smoke_mode ? 1 : REPEAT_COUNT;

        for (const sieve::Limit n : data_sizes) {
            std::cout
                << "\n====================================\n"
                << "Benchmark voi N = " << n << '\n'
                << "====================================\n";

            sieve::SieveConfig config;
            config.n = n;
            config.segment_bytes = segment_bytes;
            config.num_threads = num_threads;
            config.schedule = schedule;
            config.v2_mark_chunk_size = v2_chunk_size;
            config.v2_domain_blocks_per_thread = v2_domain_blocks_per_thread;
            config.v2_domain_chunk_blocks = v2_domain_chunk_blocks;
            config.v3_segment_chunk_size = v3_chunk_size;
            config.output_mode = sieve::OutputMode::CountOnly;

            const sieve::SieveResult reference = sieve::sequential_sieve(config);
            const std::uint64_t expected_count = reference.count;

            std::cout << "So luong prime tham chieu: " << expected_count << '\n';

            const std::array<Algorithm, 7> algorithms = {{
                {"V1", sieve::sequential_sieve, false},
                {"V2", sieve::openmp_sieve, true},
                {"V2-Domain", sieve::openmp_sieve_domain, true},
                {"V3-S", sieve::segmented_sieve_serial, false},
                {"V3-P", sieve::segmented_sieve_omp, true},
                {"Cache-S", sieve::segmented_sieve_cache_serial, false},
                {"Cache-P", sieve::segmented_sieve_cache_omp, true}
            }};

            for (const auto& algorithm : algorithms) {
                const auto warmup_result = algorithm.function(config);
                if (warmup_result.count != expected_count) {
                    throw std::runtime_error(
                        "Warm-up sai ket qua tai thuat toan: " +
                        algorithm.name + ", N = " + std::to_string(n)
                    );
                }
            }

            for (const auto& comparison : comparisons) {
                std::cout
                    << "\nCap so sanh: " << comparison.pair_name << '\n'
                    << "  " << comparison.baseline.name
                    << " <-> " << comparison.candidate.name << '\n';

                for (int repeat = 1; repeat <= repeat_count; ++repeat) {
                    const bool baseline_first = (repeat % 2 == 1);
                    const Algorithm* first =
                        baseline_first ? &comparison.baseline : &comparison.candidate;
                    const Algorithm* second =
                        baseline_first ? &comparison.candidate : &comparison.baseline;

                    for (const Algorithm* algorithm : {first, second}) {
                        const std::string order =
                            (algorithm == first) ? "First" : "Second";

                        BenchmarkRecord record = run_once(
                            comparison, *algorithm, config, repeat, expected_count, order
                        );

                        if (!record.valid) {
                            throw std::runtime_error(
                                "Sai ket qua tai " + record.algorithm +
                                ", N = " + std::to_string(n) +
                                ", lan lap = " + std::to_string(repeat)
                            );
                        }

                        std::cout
                            << "  Lan " << repeat
                            << " - " << record.algorithm
                            << " (" << record.order << ")"
                            << " [actual/requested threads: "
                            << record.actual_threads << "/"
                            << record.requested_threads << "]"
                            << ": Init = " << record.init_ms
                            << " ms, Compute = " << record.compute_ms
                            << " ms, Total = " << record.total_ms << " ms\n";

                        records.push_back(record);
                    }
                }
            }
        }

        write_csv(output_path, records);

        std::cout
            << "\nBenchmark hoan tat.\n"
            << "So ban ghi: " << records.size() << '\n'
            << "Tep ket qua: " << output_path << '\n';

        return EXIT_SUCCESS;
    } catch (const std::exception& error) {
        std::cerr << "Benchmark error: " << error.what() << '\n';
        return EXIT_FAILURE;
    }
}