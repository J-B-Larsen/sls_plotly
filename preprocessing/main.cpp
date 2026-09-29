#include <omp.h>

#include <chrono>
#include <cstdint>
#include <exception>
#include <iostream>

#include "parquet_aggregation.hpp"

int main(int argc, char **argv)
{
    if (argc < 2 || argc > 4)
    {
        std::cerr << "Usage: " << argv[0] << " <parquet-directory> [threads] [min-version-rows]\n";
        return 1;
    }

    int thread_count                   = omp_get_max_threads();
    std::uint64_t minimum_version_rows = 100'000;

    if (argc >= 3)
    {
        try
        {
            thread_count = std::stoi(argv[2]);
        } catch (const std::exception &)
        {
            std::cerr << "Invalid thread count: " << argv[2] << '\n';
            return 1;
        }

        if (thread_count <= 0)
        {
            std::cerr << "Thread count must be greater than 0\n";
            return 1;
        }
    }

    if (argc == 4)
    {
        try
        {
            minimum_version_rows = std::stoull(argv[3]);
        } catch (const std::exception &)
        {
            std::cerr << "Invalid minimum version row count: " << argv[3] << '\n';
            return 1;
        }
    }

    const auto start_time = std::chrono::steady_clock::now();

    auto result = run_aggregation(argv[1], thread_count, minimum_version_rows);
    if (!result.ok())
    {
        std::cerr << result.status() << '\n';
        return 1;
    }

    PatchCounts counts = std::move(result).ValueUnsafe();

    const auto elapsed =
            std::chrono::duration_cast<std::chrono::seconds>(std::chrono::steady_clock::now() - start_time);

    std::cout << "\nDone: " << counts.size() << " versions in " << elapsed.count() << " s\n";

    // TODO: serialize each patch's AggregateCounts for NumPy.
    return 0;
}
