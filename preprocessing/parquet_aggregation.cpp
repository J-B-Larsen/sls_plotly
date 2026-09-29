#include "parquet_aggregation.hpp"

#include <arrow/api.h>
#include <omp.h>
#include <parquet/arrow/reader.h>

#include <algorithm>
#include <array>
#include <atomic>
#include <filesystem>
#include <iostream>
#include <memory>
#include <mutex>
#include <numeric>
#include <optional>
#include <string>
#include <string_view>
#include <unordered_map>
#include <unordered_set>
#include <utility>
#include <vector>

namespace fs = std::filesystem;

namespace
{
constexpr std::string_view REQUIRED_COLUMNS[] = {
        "character", "ascension", "build_version", "floor",  "current_hp", "prismatic_shard_run", "card_0",
        "card_1",    "card_2",    "card_3",        "picked", "victory",    "heart_victory",
};

// First pass: Decide whether a build version has enough usable A0/A20 reward rows to justify allocating its tensor.
constexpr std::string_view SUPPORT_COLUMNS[] = {
        "character", "ascension", "build_version", "floor", "current_hp", "prismatic_shard_run",
};

struct VersionSupport
{
    std::uint64_t raw_rows      = 0;
    std::uint64_t eligible_rows = 0;
};

using VersionSupportMap = std::unordered_map<std::string, VersionSupport, TransparentStringHash, std::equal_to<>>;

using VersionSet = std::unordered_set<std::string, TransparentStringHash, std::equal_to<>>;

enum class WarningKind : std::size_t
{
    Card0Null,
    UnknownOfferedCard,
    MixedRewardPool,
    UnknownPickedCard,
    PickedPoolMismatch,
    Count,
};

struct WarningStats
{
    static constexpr std::uint64_t MAX_PRINTED_WARNINGS = 25;

    std::array<std::atomic<std::uint64_t>, static_cast<std::size_t>(WarningKind::Count)> counts{};
    std::atomic<std::uint64_t> warnings_seen{0};
    std::mutex print_mutex;

    void warn(WarningKind kind, const std::string &message)
    {
        counts[static_cast<std::size_t>(kind)].fetch_add(1, std::memory_order_relaxed);

        const std::uint64_t warning_number = warnings_seen.fetch_add(1, std::memory_order_relaxed);

        if (warning_number < MAX_PRINTED_WARNINGS)
        {
            std::scoped_lock lock(print_mutex);
            std::cerr << "Warning: " << message << '\n';
        }
    }
};

VersionSupport &get_version_support(VersionSupportMap &support, std::string_view version)
{
    if (const auto it = support.find(version); it != support.end())
        return it->second;

    return support.emplace(std::string(version), VersionSupport{}).first->second;
}

arrow::Status count_support_batch(const arrow::RecordBatch &batch, VersionSupportMap &support)
{
    const auto character     = std::static_pointer_cast<arrow::StringArray>(batch.column(0));
    const auto ascension     = std::static_pointer_cast<arrow::Int16Array>(batch.column(1));
    const auto build_version = std::static_pointer_cast<arrow::StringArray>(batch.column(2));
    const auto floor         = std::static_pointer_cast<arrow::Int16Array>(batch.column(3));
    const auto current_hp    = std::static_pointer_cast<arrow::Int32Array>(batch.column(4));
    const auto prismatic     = std::static_pointer_cast<arrow::BooleanArray>(batch.column(5));

    for (std::int64_t row = 0; row < batch.num_rows(); ++row)
    {
        if (build_version->IsNull(row))
            continue;

        VersionSupport &version = get_version_support(support, build_version->GetView(row));
        ++version.raw_rows;

        if (prismatic->Value(row) || current_hp->IsNull(row))
            continue;

        if (make_context(character->GetView(row), ascension->Value(row), floor->Value(row), current_hp->Value(row)))
        {
            ++version.eligible_rows;
        }
    }

    return arrow::Status::OK();
}

arrow::Status process_batch(const arrow::RecordBatch &batch, PatchCounts &patch_counts, WarningStats &warnings)
{
    const auto character     = std::static_pointer_cast<arrow::StringArray>(batch.column(0));
    const auto ascension     = std::static_pointer_cast<arrow::Int16Array>(batch.column(1));
    const auto build_version = std::static_pointer_cast<arrow::StringArray>(batch.column(2));
    const auto floor         = std::static_pointer_cast<arrow::Int16Array>(batch.column(3));
    const auto current_hp    = std::static_pointer_cast<arrow::Int32Array>(batch.column(4));
    const auto prismatic     = std::static_pointer_cast<arrow::BooleanArray>(batch.column(5));

    const std::array<std::shared_ptr<arrow::StringArray>, 4> offered = {
            std::static_pointer_cast<arrow::StringArray>(batch.column(6)),
            std::static_pointer_cast<arrow::StringArray>(batch.column(7)),
            std::static_pointer_cast<arrow::StringArray>(batch.column(8)),
            std::static_pointer_cast<arrow::StringArray>(batch.column(9)),
    };

    const auto picked        = std::static_pointer_cast<arrow::StringArray>(batch.column(10));
    const auto victory       = std::static_pointer_cast<arrow::BooleanArray>(batch.column(11));
    const auto heart_victory = std::static_pointer_cast<arrow::BooleanArray>(batch.column(12));

    for (std::int64_t row = 0; row < batch.num_rows(); ++row)
    {
        if (build_version->IsNull(row))
            continue;

        const std::string_view version = build_version->GetView(row);
        const auto patch               = patch_counts.find(version);
        if (patch == patch_counts.end())
            continue;

        if (prismatic->Value(row) || current_hp->IsNull(row))
            continue;

        const auto context =
                make_context(character->GetView(row), ascension->Value(row), floor->Value(row), current_hp->Value(row));

        if (!context)
            continue;

        if (offered[0]->IsNull(row))
        {
            warnings.warn(WarningKind::Card0Null, "card_0 unexpectedly null; ignoring reward row");
            continue;
        }

        // Validate the full reward before touching any counters.
        std::array<CardId, 4> offered_cards{};
        std::size_t offered_count = 0;
        std::optional<RewardPool> pool;
        bool invalid_row = false;

        for (const auto &array : offered)
        {
            if (array->IsNull(row))
                continue;

            const std::string_view raw_card = array->GetView(row);
            const auto card                 = lookup_card(context->character, raw_card);

            if (!card)
            {
                warnings.warn(WarningKind::UnknownOfferedCard,
                              "Unknown card '" + std::string(raw_card) + "' for character '" +
                                      std::string(character->GetView(row)) + "'; ignoring reward row");
                invalid_row = true;
                break;
            }

            if (!pool)
                pool = card->pool;
            else if (card->pool != *pool)
            {
                warnings.warn(WarningKind::MixedRewardPool,
                              "Mixed colored/colorless reward without detected prismatic shard; ignoring reward row");
                invalid_row = true;
                break;
            }

            offered_cards[offered_count++] = *card;
        }

        if (invalid_row || !pool || offered_count == 0)
            continue;

        const std::string_view picked_name = picked->GetView(row);
        const bool no_card_pick            = is_no_card_pick(picked_name);
        std::optional<CardId> picked_card;

        if (!no_card_pick) // Check that the card is actually valid
        {
            picked_card = lookup_card(context->character, picked_name);
            if (!picked_card)
            {
                warnings.warn(WarningKind::UnknownPickedCard,
                              "Unknown picked card '" + std::string(picked_name) + "' for character '" +
                                      std::string(character->GetView(row)) + "'; ignoring reward row");
                continue;
            }

            if (picked_card->pool != *pool)
            {
                warnings.warn(WarningKind::PickedPoolMismatch,
                              "Picked card does not match reward pool; ignoring reward row");
                continue;
            }
        }

        // Always increment the offered counters (this allows us to calculate things like skip rate)
        AggregateCounts &counts = patch->second;

        for (std::size_t i = 0; i < offered_count; ++i)
        {
            // A short tangent on `memory_order_relaxed`:
            // All threads use the same shared state, but the integers are atomic. To, hopefully,
            // regain some performance, we relax the memory order. Basically, we only care that the increment is atomic.
            // We don't care about the order of operations before or after the increment, since we're just summing up
            // values. The exact value at any given time doesn't matter at all, since the program flow isn't affected
            // by them.
            // In short, the CPU may reorder instructions as long as the increment is atomic.

            const CardId &card = offered_cards[i];
            if (*pool == RewardPool::Colored)
                counts.colored_offer(*context, card.upgraded, card.index).fetch_add(1, std::memory_order_relaxed);
            else
                counts.colorless_offer(*context, card.upgraded, card.index).fetch_add(1, std::memory_order_relaxed);
        }

        // Stop here if no card was picked
        if (no_card_pick)
            continue;

        // Otherwise we continue to add the statistics for that card.
        if (*pool == RewardPool::Colored)
        {
            counts.colored_pick(*context, picked_card->upgraded, picked_card->index)
                    .fetch_add(1, std::memory_order_relaxed);

            if (victory->Value(row))
                counts.colored_pick_win(*context, picked_card->upgraded, picked_card->index)
                        .fetch_add(1, std::memory_order_relaxed);
            if (heart_victory->Value(row))
                counts.colored_pick_heart_win(*context, picked_card->upgraded, picked_card->index)
                        .fetch_add(1, std::memory_order_relaxed);

            // Increment each pair in the offer that the picked card was picked over the rejected cards.
            for (std::size_t i = 0; i < offered_count; ++i)
            {
                const CardId &rejected = offered_cards[i];
                if (rejected.index == picked_card->index && rejected.upgraded == picked_card->upgraded)
                    continue;

                counts.colored_pair(*context, picked_card->upgraded, rejected.upgraded, picked_card->index,
                                    rejected.index)
                        .fetch_add(1, std::memory_order_relaxed);
            }
        } else
        {
            // Same as above, but for colorless.
            counts.colorless_pick(*context, picked_card->upgraded, picked_card->index)
                    .fetch_add(1, std::memory_order_relaxed);

            if (victory->Value(row))
                counts.colorless_pick_win(*context, picked_card->upgraded, picked_card->index)
                        .fetch_add(1, std::memory_order_relaxed);
            if (heart_victory->Value(row))
                counts.colorless_pick_heart_win(*context, picked_card->upgraded, picked_card->index)
                        .fetch_add(1, std::memory_order_relaxed);

            for (std::size_t i = 0; i < offered_count; ++i)
            {
                const CardId &rejected = offered_cards[i];
                if (rejected.index == picked_card->index && rejected.upgraded == picked_card->upgraded)
                    continue;

                counts.colorless_pair(*context, picked_card->upgraded, rejected.upgraded, picked_card->index,
                                      rejected.index)
                        .fetch_add(1, std::memory_order_relaxed);
            }
        }
    }

    return arrow::Status::OK();
}

arrow::Result<std::vector<fs::path>> find_parquet_files(const fs::path &directory)
{
    std::vector<fs::path> files;

    for (const auto &entry : fs::directory_iterator(directory))
    {
        if (entry.is_regular_file() && entry.path().extension() == ".parquet")
            files.push_back(entry.path());
    }

    std::ranges::sort(files);
    return files;
}

arrow::Status count_support_file(const fs::path &path, VersionSupportMap &support)
{
    parquet::ReaderProperties parquet_properties{arrow::default_memory_pool()};
    parquet_properties.enable_buffered_stream();

    // The false here tells Arrow to not use threads for reading and decompression
    // (we already thread ourselves, so this would just add more complexity)
    parquet::ArrowReaderProperties arrow_properties{false};
    arrow_properties.set_batch_size(512 * 1024);

    parquet::arrow::FileReaderBuilder builder;
    ARROW_RETURN_NOT_OK(builder.OpenFile(path.string(), false, parquet_properties));
    builder.properties(arrow_properties);

    ARROW_ASSIGN_OR_RAISE(auto reader, builder.Build());

    std::shared_ptr<arrow::Schema> schema;
    ARROW_RETURN_NOT_OK(reader->GetSchema(&schema));

    std::vector<int> column_indices;
    column_indices.reserve(std::size(SUPPORT_COLUMNS));

    for (std::string_view name : SUPPORT_COLUMNS)
    {
        const int index = schema->GetFieldIndex(std::string{name});
        if (index == -1)
            return arrow::Status::Invalid("Missing column '", name, "' in ", path.string());

        column_indices.push_back(index);
    }

    std::vector<int> row_groups(reader->num_row_groups());
    std::iota(row_groups.begin(), row_groups.end(), 0);

    ARROW_ASSIGN_OR_RAISE(auto batch_reader, reader->GetRecordBatchReader(row_groups, column_indices));

    while (true)
    {
        ARROW_ASSIGN_OR_RAISE(auto batch, batch_reader->Next());
        if (!batch)
            break;

        ARROW_RETURN_NOT_OK(count_support_batch(*batch, support));
    }

    return arrow::Status::OK();
}

arrow::Status process_file(const fs::path &path, PatchCounts &patch_counts, WarningStats &warnings)
{
    parquet::ReaderProperties parquet_properties{arrow::default_memory_pool()};
    parquet_properties.enable_buffered_stream();

    parquet::ArrowReaderProperties arrow_properties{false};
    arrow_properties.set_batch_size(128 * 1024);

    parquet::arrow::FileReaderBuilder builder;
    ARROW_RETURN_NOT_OK(builder.OpenFile(path.string(), false, parquet_properties));
    builder.properties(arrow_properties);

    ARROW_ASSIGN_OR_RAISE(auto reader, builder.Build());

    std::shared_ptr<arrow::Schema> schema;
    ARROW_RETURN_NOT_OK(reader->GetSchema(&schema));

    std::vector<int> column_indices;
    column_indices.reserve(std::size(REQUIRED_COLUMNS));

    for (std::string_view name : REQUIRED_COLUMNS)
    {
        const int index = schema->GetFieldIndex(std::string{name});
        if (index == -1)
            return arrow::Status::Invalid("Missing column '", name, "' in ", path.string());

        column_indices.push_back(index);
    }

    std::vector<int> row_groups(reader->num_row_groups());
    std::iota(row_groups.begin(), row_groups.end(), 0);

    ARROW_ASSIGN_OR_RAISE(auto batch_reader, reader->GetRecordBatchReader(row_groups, column_indices));

    while (true)
    {
        ARROW_ASSIGN_OR_RAISE(auto batch, batch_reader->Next());
        if (!batch)
            break;

        ARROW_RETURN_NOT_OK(process_batch(*batch, patch_counts, warnings));
    }

    return arrow::Status::OK();
}

void print_warning_summary(const WarningStats &warnings)
{
    static constexpr std::array<std::string_view, static_cast<std::size_t>(WarningKind::Count)> names = {
            "card_0 null",         "unknown offered card",        "mixed reward pool",
            "unknown picked card", "picked/reward pool mismatch",
    };

    bool any = false;
    for (std::size_t i = 0; i < names.size(); ++i)
    {
        const auto count = warnings.counts[i].load(std::memory_order_relaxed);
        if (count == 0)
            continue;

        if (!any)
        {
            std::cout << "\nIgnored garbage rows:\n";
            any = true;
        }

        std::cout << "  " << names[i] << ": " << count << '\n';
    }
}

VersionSupportMap merge_support_maps(const std::vector<VersionSupportMap> &per_thread)
{
    VersionSupportMap merged;

    for (const auto &thread_support : per_thread)
    {
        for (const auto &[version, counts] : thread_support)
        {
            VersionSupport &dst = get_version_support(merged, version);
            dst.raw_rows += counts.raw_rows;
            dst.eligible_rows += counts.eligible_rows;
        }
    }

    return merged;
}

VersionSet select_versions(const VersionSupportMap &support, std::uint64_t minimum_rows)
{
    VersionSet allowed;
    allowed.reserve(support.size());

    for (const auto &[version, counts] : support)
    {
        if (counts.eligible_rows >= minimum_rows)
            allowed.emplace(version);
    }

    return allowed;
}

void print_support_summary(const VersionSupportMap &support, const VersionSet &allowed, std::uint64_t minimum_rows)
{
    std::vector<std::pair<std::string, VersionSupport>> versions;
    versions.reserve(support.size());

    for (const auto &[version, counts] : support)
        versions.emplace_back(version, counts);

    std::ranges::sort(versions, [](const auto &a, const auto &b) { return a.first < b.first; });

    const double estimated_gib = static_cast<double>(allowed.size()) *
                                 static_cast<double>(aggregate_bytes_per_version()) / (1024.0 * 1024.0 * 1024.0);

    std::cout << "\nVersions: " << support.size() << " observed, " << allowed.size() << " kept (minimum "
              << minimum_rows << " eligible rows), ~" << estimated_gib << " GiB\n";

    for (const auto &[version, counts] : versions)
    {
        std::cout << "  [" << (allowed.contains(version) ? "keep" : "drop") << "] '" << version
                  << "': raw_rows=" << counts.raw_rows << ", eligible_rows=" << counts.eligible_rows << '\n';
    }
}
} // namespace

arrow::Result<PatchCounts>
run_aggregation(const fs::path &directory, int thread_count, std::uint64_t minimum_version_rows)
{
    ARROW_ASSIGN_OR_RAISE(auto files, find_parquet_files(directory));

    if (files.empty())
        return arrow::Status::Invalid("No Parquet files found in ", directory.string());

    thread_count = std::min(thread_count, static_cast<int>(files.size()));

    std::cout << "Files: " << files.size() << " | threads: " << thread_count
              << " | min version rows: " << minimum_version_rows << '\n';

    VersionSet allowed_versions;
    {
        std::vector<VersionSupportMap> support_by_thread(static_cast<std::size_t>(thread_count));
        std::atomic<bool> support_failed{false};

#pragma omp parallel num_threads(thread_count)
        {
            VersionSupportMap &local_support = support_by_thread[static_cast<std::size_t>(omp_get_thread_num())];

#pragma omp for schedule(dynamic)
            for (std::size_t i = 0; i < files.size(); ++i)
            {
                const arrow::Status status = count_support_file(files[i], local_support);
                if (!status.ok())
                {
#pragma omp critical
                    std::cerr << "Error reading " << files[i] << " during support pass: " << status << '\n';
                    support_failed.store(true, std::memory_order_relaxed);
                }
            }
        }

        if (support_failed.load(std::memory_order_relaxed))
            return arrow::Status::IOError("One or more files failed during build-version support pass");

        VersionSupportMap support = merge_support_maps(support_by_thread);
        allowed_versions          = select_versions(support, minimum_version_rows);

        print_support_summary(support, allowed_versions, minimum_version_rows);
    }

    if (allowed_versions.empty())
        return arrow::Status::Invalid("No build versions meet the minimum row threshold");

    // All retained versions are allocated before parallel aggregation. The map is
    // therefore read-only during pass 2; only its atomic counters are mutated.
    PatchCounts patch_counts;
    patch_counts.reserve(allowed_versions.size());
    for (const auto &version : allowed_versions)
        patch_counts.try_emplace(version);

    std::cout << "\nAggregating retained versions...\n";

    WarningStats warnings;
    std::atomic<bool> failed{false};

#pragma omp parallel num_threads(thread_count)
    {
#pragma omp for schedule(dynamic)
        for (std::size_t i = 0; i < files.size(); ++i)
        {
            const arrow::Status status = process_file(files[i], patch_counts, warnings);

            if (!status.ok())
            {
#pragma omp critical
                std::cerr << "Error reading " << files[i] << ": " << status << '\n';
                failed.store(true, std::memory_order_relaxed);
            }
        }
    }

    if (failed.load(std::memory_order_relaxed))
        return arrow::Status::IOError("One or more files failed to read");

    print_warning_summary(warnings);
    return std::move(patch_counts);
}
