#include "dot_product.h"

#include <omp.h>

#include <algorithm>
#include <array>
#include <chrono>
#include <cmath>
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

constexpr int kDefaultRepeatCount = 15;
constexpr double kRelativeTolerance = 1e-10;
constexpr std::uint64_t kDefaultSeed = 42;

const std::array<std::size_t, 4> kDefaultSizes = {
    100'000ULL,
    1'000'000ULL,
    10'000'000ULL,
    50'000'000ULL
};

struct BenchmarkRecord {
    std::string pair_name;
    std::string algorithm;
    std::string execution_mode;
    std::string order;

    std::size_t n;
    int repeat;
    int actual_threads;
    int requested_threads;
    std::string schedule;
    int chunk_size;
    std::uint64_t seed;

    double init_ms;
    double compute_ms;
    double io_ms;
    double total_ms;

    double dot_value;
    double abs_error;
    double rel_error;
    bool valid;
};

double elapsed_ms(Clock::time_point start, Clock::time_point end) {
    return std::chrono::duration<double, std::milli>(end - start).count();
}

std::size_t parse_size_t(const std::string& raw, const std::string& name) {
    if (raw.empty() || raw.front() == '-') {
        throw std::invalid_argument(name + " must be a non-negative integer");
    }
    std::size_t parsed_chars = 0;
    const unsigned long long val = std::stoull(raw, &parsed_chars);
    if (parsed_chars != raw.size() || val > std::numeric_limits<std::size_t>::max()) {
        throw std::invalid_argument(name + " is out of range");
    }
    return static_cast<std::size_t>(val);
}

int parse_int(const std::string& raw, const std::string& name) {
    std::size_t parsed_chars = 0;
    const int val = std::stoi(raw, &parsed_chars);
    if (parsed_chars != raw.size()) {
        throw std::invalid_argument(name + " must be a valid integer");
    }
    return val;
}

dotprod::SchedulePolicy parse_schedule(const std::string& value) {
    if (value == "static") {
        return dotprod::SchedulePolicy::Static;
    }
    if (value == "dynamic") {
        return dotprod::SchedulePolicy::Dynamic;
    }
    throw std::invalid_argument("schedule must be 'static' or 'dynamic'");
}

std::string schedule_to_string(dotprod::SchedulePolicy policy) {
    return policy == dotprod::SchedulePolicy::Static ? "Static" : "Dynamic";
}

double compute_rel_error(double value, long double reference) {
    const long double abs_err = std::fabs(static_cast<long double>(value) - reference);
    const long double denom = std::max(1.0L, std::fabs(reference));
    return static_cast<double>(abs_err / denom);
}

void write_csv(const std::string& output_path, const std::vector<BenchmarkRecord>& records) {
    if (std::filesystem::exists(output_path)) {
        throw std::runtime_error(
            "Output CSV already exists; refusing to overwrite: " + output_path
        );
    }

    const std::filesystem::path parent = std::filesystem::path(output_path).parent_path();
    if (!parent.empty()) {
        std::filesystem::create_directories(parent);
    }

    std::ofstream file(output_path);
    if (!file) {
        throw std::runtime_error("Cannot open output CSV file: " + output_path);
    }

    file << "pair,algorithm,execution_mode,order,n,repeat,"
            "actual_threads,requested_threads,schedule,chunk_size,seed,"
            "init_ms,compute_ms,io_ms,total_ms,dot_value,abs_error,rel_error,valid\n";

    for (const BenchmarkRecord& r : records) {
        file << r.pair_name << ','
             << r.algorithm << ','
             << r.execution_mode << ','
             << r.order << ','
             << r.n << ','
             << r.repeat << ','
             << r.actual_threads << ','
             << r.requested_threads << ','
             << r.schedule << ','
             << r.chunk_size << ','
             << r.seed << ','
             << std::fixed << std::setprecision(6)
             << r.init_ms << ','
             << r.compute_ms << ','
             << r.io_ms << ','
             << r.total_ms << ','
             << std::setprecision(15) << r.dot_value << ','
             << std::scientific << std::setprecision(6)
             << r.abs_error << ','
             << r.rel_error << ','
             << (r.valid ? 1 : 0) << '\n';
    }
}

void print_usage() {
    std::cout
        << "Usage:\n"
        << "  a1_dot_product --run <n> [threads] [static|dynamic] [chunk_size] [seed]\n"
        << "  a1_dot_product --benchmark <output.csv> [threads] [static|dynamic] [chunk_size] [repeats] [--smoke]\n";
}

int run_single_demo(const std::vector<std::string>& args) {
    if (args.empty() || args.size() > 5) {
        print_usage();
        return EXIT_FAILURE;
    }

    dotprod::DotProductConfig cfg;
    cfg.n = parse_size_t(args[0], "n");
    cfg.num_threads = (args.size() >= 2) ? parse_int(args[1], "threads") : omp_get_max_threads();
    cfg.schedule = (args.size() >= 3) ? parse_schedule(args[2]) : dotprod::SchedulePolicy::Static;
    cfg.chunk_size = (args.size() >= 4) ? parse_int(args[3], "chunk_size") : 0;
    cfg.seed = (args.size() >= 5) ? static_cast<std::uint64_t>(parse_size_t(args[4], "seed")) : kDefaultSeed;

    omp_set_dynamic(0);
    omp_set_num_threads(cfg.num_threads);

    const auto seq_t0 = Clock::now();
    const dotprod::DotProductResult seq = dotprod::dot_product_seq(cfg);
    const auto seq_t1 = Clock::now();

    const auto omp_t0 = Clock::now();
    const dotprod::DotProductResult omp = dotprod::dot_product_omp(cfg);
    const auto omp_t1 = Clock::now();

    const double abs_err = std::fabs(omp.value - seq.value);
    const double rel_err = compute_rel_error(omp.value, seq.value);
    const bool valid = std::isfinite(seq.value) && std::isfinite(omp.value) && (rel_err <= kRelativeTolerance);

    std::cout << std::fixed << std::setprecision(6)
              << "A1 Dot Product Demo (N = " << cfg.n
              << ", requested_threads = " << cfg.num_threads
              << ", schedule = " << schedule_to_string(cfg.schedule)
              << ", chunk = " << cfg.chunk_size << ")\n"
              << "  Seq: Init = " << seq.init_ms << " ms, Compute = " << seq.compute_ms
              << " ms, Total = " << elapsed_ms(seq_t0, seq_t1) << " ms\n"
              << "  OMP: Init = " << omp.init_ms << " ms, Compute = " << omp.compute_ms
              << " ms, Total = " << elapsed_ms(omp_t0, omp_t1)
              << " ms [actual_threads = " << omp.actual_threads << "]\n"
              << std::setprecision(12)
              << "  seq_value = " << seq.value << ", omp_value = " << omp.value << '\n'
              << std::scientific << std::setprecision(6)
              << "  abs_error = " << abs_err << ", rel_error = " << rel_err
              << ", valid = " << (valid ? "PASS" : "FAIL") << '\n';

    return valid ? EXIT_SUCCESS : EXIT_FAILURE;
}

int run_benchmark_mode(const std::vector<std::string>& raw_args) {
    bool smoke_mode = false;
    std::vector<std::string> args;
    for (const std::string& token : raw_args) {
        if (token == "--smoke") {
            smoke_mode = true;
        } else {
            args.push_back(token);
        }
    }

    if (args.empty() || args.size() > 5) {
        print_usage();
        return EXIT_FAILURE;
    }

    const std::string output_path = args[0];
    const int num_threads = (args.size() >= 2) ? parse_int(args[1], "threads") : omp_get_max_threads();
    const dotprod::SchedulePolicy schedule =
        (args.size() >= 3) ? parse_schedule(args[2]) : dotprod::SchedulePolicy::Static;
    const int chunk_size = (args.size() >= 4) ? parse_int(args[3], "chunk_size") : 0;
    const int repeats = smoke_mode
        ? 1
        : ((args.size() >= 5) ? parse_int(args[4], "repeats") : kDefaultRepeatCount);

    if (num_threads <= 0 || chunk_size < 0 || repeats <= 0) {
        throw std::invalid_argument("threads > 0, chunk_size >= 0, repeats > 0 required");
    }

    omp_set_dynamic(0);
    omp_set_num_threads(num_threads);

    const std::vector<std::size_t> sizes = smoke_mode
        ? std::vector<std::size_t>{10'000ULL, 50'000ULL}
        : std::vector<std::size_t>(kDefaultSizes.begin(), kDefaultSizes.end());

    const std::string schedule_name = schedule_to_string(schedule);
    std::vector<BenchmarkRecord> records;
    records.reserve(sizes.size() * static_cast<std::size_t>(repeats) * 2);

    for (const std::size_t n : sizes) {
        std::cout << "\n====================================\n"
                  << "A1 Benchmark voi N = " << n << '\n'
                  << "====================================\n";

        dotprod::DotProductConfig cfg;
        cfg.n = n;
        cfg.num_threads = num_threads;
        cfg.schedule = schedule;
        cfg.chunk_size = chunk_size;
        cfg.seed = kDefaultSeed;

        // 1 luot warm-up moi phien ban (ngoai vung do chinh thuc).
        const dotprod::DotProductResult warm_seq = dotprod::dot_product_seq(cfg);
        const dotprod::DotProductResult warm_omp = dotprod::dot_product_omp(cfg);
        const double warm_rel = compute_rel_error(warm_omp.value, warm_seq.value);
        if (!std::isfinite(warm_seq.value) || !std::isfinite(warm_omp.value) ||
            warm_rel > kRelativeTolerance) {
            throw std::runtime_error(
                "Warm-up accuracy check failed at N = " + std::to_string(n)
            );
        }

        // Independent high-precision reference, computed outside measured regions.
        std::vector<double> reference_a;
        std::vector<double> reference_b;
        dotprod::initialize_vectors(reference_a, reference_b, n, cfg.seed);
        const long double expected_value = dotprod::compute_dot_product_reference(
            reference_a.data(), reference_b.data(), n
        );

        for (int rep = 1; rep <= repeats; ++rep) {
            // Dao thu tu thuc thi luan phien giua Seq va OMP theo luot chan/le.
            const bool seq_first = (rep % 2 == 1);

            for (int slot = 0; slot < 2; ++slot) {
                const bool run_seq = (slot == 0) ? seq_first : !seq_first;
                const std::string order = (slot == 0) ? "First" : "Second";

                const auto total_start = Clock::now();
                const dotprod::DotProductResult res = run_seq
                    ? dotprod::dot_product_seq(cfg)
                    : dotprod::dot_product_omp(cfg);
                const auto total_end = Clock::now();

                const double abs_err = static_cast<double>(
                    std::fabs(static_cast<long double>(res.value) - expected_value)
                );
                const double rel_err = compute_rel_error(res.value, expected_value);
                const bool valid =
                    std::isfinite(res.value) && (rel_err <= kRelativeTolerance);

                if (!valid) {
                    throw std::runtime_error(
                        "Accuracy check failed for " +
                        std::string(run_seq ? "Seq" : "OMP") +
                        " at N = " + std::to_string(n) +
                        ", repeat = " + std::to_string(rep)
                    );
                }

                BenchmarkRecord rec{
                    "Seq vs OMP",
                    run_seq ? "Seq" : "OMP",
                    run_seq ? "Sequential" : "Parallel",
                    order,
                    n,
                    rep,
                    res.actual_threads,
                    num_threads,
                    schedule_name,
                    chunk_size,
                    cfg.seed,
                    res.init_ms,
                    res.compute_ms,
                    0.0,
                    elapsed_ms(total_start, total_end),
                    res.value,
                    abs_err,
                    rel_err,
                    valid
                };

                std::cout << std::fixed << std::setprecision(4)
                          << "  Lan " << rep << " - " << rec.algorithm
                          << " (" << rec.order << ")"
                          << " [actual/req: " << rec.actual_threads << '/' << rec.requested_threads << "]"
                          << ": Init = " << rec.init_ms
                          << " ms, Compute = " << rec.compute_ms
                          << " ms, Total = " << rec.total_ms << " ms\n";

                records.push_back(rec);
            }
        }
    }

    write_csv(output_path, records);

    std::cout << "\nA1 Benchmark hoan tat.\n"
              << "So ban ghi: " << records.size() << '\n'
              << "Tep ket qua: " << output_path << '\n';
    return EXIT_SUCCESS;
}

}  // namespace

int main(int argc, char* argv[]) {
    try {
        if (argc < 2) {
            print_usage();
            return EXIT_FAILURE;
        }

        const std::string mode = argv[1];
        std::vector<std::string> rest;
        for (int i = 2; i < argc; ++i) {
            rest.emplace_back(argv[i]);
        }

        if (mode == "--run") {
            return run_single_demo(rest);
        }
        if (mode == "--benchmark") {
            return run_benchmark_mode(rest);
        }

        print_usage();
        return EXIT_FAILURE;
    } catch (const std::exception& error) {
        std::cerr << "A1 Dot Product error: " << error.what() << '\n';
        return EXIT_FAILURE;
    }
}