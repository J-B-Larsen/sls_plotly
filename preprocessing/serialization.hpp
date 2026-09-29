#pragma once

#include <filesystem>

#include "aggregation.hpp"

// Writes a context-major, NumPy-mappable representation of the aggregate data.
void serialize_aggregates(
    const std::filesystem::path &directory,
    const PatchCounts &counts);
