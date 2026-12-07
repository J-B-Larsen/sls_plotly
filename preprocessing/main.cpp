#include <omp.h>

#include <chrono>
#include <cstdint>
#include <exception>
#include <filesystem>
#include <iostream>

#include "parquet_aggregation.hpp"
#include "serialization.hpp"
#include "verification.hpp"

int main(int argc, char **argv)
{
    if (argc < 2 || argc > 5)
    {
        std::cerr << "Usage: " << argv[0] << " <parquet-directory> [threads] [min-version-rows] [output-directory]\n";
        return 1;
    }

    std::filesystem::path input_directory = std::filesystem::path(argv[1]).lexically_normal();
    if (input_directory.filename().empty())
        input_directory = input_directory.parent_path();

    int thread_count                       = omp_get_max_threads();
    std::uint64_t minimum_version_rows     = 100'000;
    std::filesystem::path output_directory = input_directory.parent_path() / "card-decision-aggregates";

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

    if (argc >= 4)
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

    if (argc == 5)
        output_directory = argv[4];

    const auto start_time = std::chrono::steady_clock::now();

    auto result = run_aggregation(input_directory, thread_count, minimum_version_rows);
    if (!result.ok())
    {
        std::cerr << result.status() << '\n';
        return 1;
    }

    PatchCounts counts = std::move(result).ValueUnsafe();

    try
    {
        serialize_aggregates(output_directory, counts);
        write_verification_hashes(output_directory, counts);
    } catch (const std::exception &error)
    {
        std::cerr << "Serialization failed: " << error.what() << '\n';
        return 1;
    }

    const auto elapsed =
            std::chrono::duration_cast<std::chrono::seconds>(std::chrono::steady_clock::now() - start_time);

    std::cout << "\nDone: " << counts.size() << " versions -> " << output_directory << " in " << elapsed.count()
              << " s\n";

    return 0;
}
