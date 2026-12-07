#pragma once

#include <arrow/api.h>

#include <cstdint>
#include <filesystem>

#include "aggregation.hpp"

arrow::Result<PatchCounts>
run_aggregation(const std::filesystem::path &directory, int thread_count, std::uint64_t minimum_version_rows);
