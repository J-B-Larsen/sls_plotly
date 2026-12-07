#pragma once

#include <filesystem>

#include "aggregation.hpp"

// Writes SHA-256 hashes of the in-memory aggregate counters. This is independent
// of the NumPy serializer and is intended only for serialization verification.
void write_verification_hashes(
    const std::filesystem::path &directory,
    const PatchCounts &counts);
