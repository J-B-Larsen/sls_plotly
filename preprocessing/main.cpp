#include <arrow/api.h>
#include <arrow/io/api.h>

#include <parquet/arrow/reader.h>

#include <omp.h>

#include <algorithm>
#include <cstdint>
#include <filesystem>
#include <iostream>
#include <memory>
#include <numeric>
#include <optional>
#include <string>
#include <string_view>
#include <vector>

#include "cards.hpp"

namespace fs = std::filesystem;

static constexpr std::string_view REQUIRED_COLUMNS[] = {
        "picked", "card_0", "card_1", "card_2", "card_3",
};


constexpr std::size_t NUM_CHARACTERS = 4;
constexpr std::size_t NUM_ASCENSIONS = 2;      // A0, A20
constexpr std::size_t NUM_ACT_SEGMENTS = 7;   // two halves per normal act + Act 4
constexpr std::size_t HP_BUCKET_SIZE = 5;
constexpr std::size_t NUM_HP_BUCKETS = 50;     // HP 1..250

// Ironclad has the largest colored pool (72) for some reason. The other characters use 71
// slots and simply leave the final slot unused.
constexpr std::size_t NUM_COLORED_CARDS = IRONCLAD_CARDS.size();
constexpr std::size_t NUM_COLORLESS_CARDS = COLORLESS_CARDS.size();

static_assert(SILENT_CARDS.size() <= NUM_COLORED_CARDS);
static_assert(DEFECT_CARDS.size() <= NUM_COLORED_CARDS);
static_assert(WATCHER_CARDS.size() <= NUM_COLORED_CARDS);

struct Context
{
    std::uint8_t character;
    std::uint8_t ascension;
    std::uint8_t act_segment;
    std::uint8_t hp_bucket;
};

std::optional<std::uint8_t> character_index(std::string_view character)
{
    if (character == "IRONCLAD")
        return 0;
    if (character == "THE_SILENT")
        return 1;
    if (character == "DEFECT")
        return 2;
    if (character == "WATCHER")
        return 3;

    return std::nullopt;
}

std::optional<std::uint8_t> ascension_index(int ascension)
{
    if (ascension == 0)
        return 0;
    if (ascension == 20)
        return 1;

    return std::nullopt;
}

std::optional<std::uint8_t> act_segment_index(int floor)
{
    if (floor >= 1 && floor <= 8)
        return 0;
    if (floor >= 9 && floor <= 17)
        return 1;

    if (floor >= 18 && floor <= 25)
        return 2;
    if (floor >= 26 && floor <= 34)
        return 3;

    if (floor >= 35 && floor <= 42)
        return 4;
    if (floor >= 43 && floor <= 51)
        return 5;

    if (floor >= 52)
        return 6;

    return std::nullopt;
}

std::optional<std::uint8_t> hp_bucket_index(int hp)
{
    if (hp <= 0)
        return std::nullopt;

    const auto bucket = static_cast<std::size_t>((hp - 1) / HP_BUCKET_SIZE);
    if (bucket >= NUM_HP_BUCKETS)
        return std::nullopt;

    return static_cast<std::uint8_t>(bucket);
}

std::optional<Context> make_context(
    std::string_view character,
    int ascension,
    int floor,
    int hp)
{
    const auto c = character_index(character);
    const auto a = ascension_index(ascension);
    const auto f = act_segment_index(floor);
    const auto h = hp_bucket_index(hp);

    if (!c || !a || !f || !h)
        return std::nullopt;

    return Context{
        .character = *c,
        .ascension = *a,
        .act_segment = *f,
        .hp_bucket = *h,
    };
}

constexpr std::size_t NUM_CONTEXTS =
    NUM_CHARACTERS * NUM_ASCENSIONS * NUM_ACT_SEGMENTS * NUM_HP_BUCKETS;

std::size_t context_index(const Context &context)
{
    std::size_t index = context.character;
    index = index * NUM_ASCENSIONS + context.ascension;
    index = index * NUM_ACT_SEGMENTS + context.act_segment;
    index = index * NUM_HP_BUCKETS + context.hp_bucket;
    return index;
}

std::size_t card_index(
    const Context &context,
    std::size_t card,
    std::size_t card_count)
{
    return context_index(context) * card_count + card;
}

std::size_t pair_index(
    const Context &context,
    std::size_t picked,
    std::size_t rejected,
    std::size_t card_count)
{
    std::size_t index = context_index(context);
    index = index * card_count + picked;
    index = index * card_count + rejected;
    return index;
}

struct AggregateCounts
{
    // Colored and colorless rewards are kept separate.
    std::vector<std::uint32_t> colored_pair_counts;
    std::vector<std::uint32_t> colorless_pair_counts;

    std::vector<std::uint32_t> colored_offered;
    std::vector<std::uint32_t> colored_picked;
    std::vector<std::uint32_t> colored_picked_win;
    std::vector<std::uint32_t> colored_picked_heart_win;

    std::vector<std::uint32_t> colorless_offered;
    std::vector<std::uint32_t> colorless_picked;
    std::vector<std::uint32_t> colorless_picked_win;
    std::vector<std::uint32_t> colorless_picked_heart_win;

    AggregateCounts()
        : colored_pair_counts(NUM_CONTEXTS * NUM_COLORED_CARDS * NUM_COLORED_CARDS),
          colorless_pair_counts(NUM_CONTEXTS * NUM_COLORLESS_CARDS * NUM_COLORLESS_CARDS),
          colored_offered(NUM_CONTEXTS * NUM_COLORED_CARDS),
          colored_picked(NUM_CONTEXTS * NUM_COLORED_CARDS),
          colored_picked_win(NUM_CONTEXTS * NUM_COLORED_CARDS),
          colored_picked_heart_win(NUM_CONTEXTS * NUM_COLORED_CARDS),
          colorless_offered(NUM_CONTEXTS * NUM_COLORLESS_CARDS),
          colorless_picked(NUM_CONTEXTS * NUM_COLORLESS_CARDS),
          colorless_picked_win(NUM_CONTEXTS * NUM_COLORLESS_CARDS),
          colorless_picked_heart_win(NUM_CONTEXTS * NUM_COLORLESS_CARDS)
    {
    }

    std::uint32_t &colored_pair(const Context &context, std::size_t picked, std::size_t rejected)
    {
        return colored_pair_counts[pair_index(context, picked, rejected, NUM_COLORED_CARDS)];
    }

    std::uint32_t &colorless_pair(const Context &context, std::size_t picked, std::size_t rejected)
    {
        return colorless_pair_counts[pair_index(context, picked, rejected, NUM_COLORLESS_CARDS)];
    }

    std::uint32_t &colored_offer(const Context &context, std::size_t card)
    {
        return colored_offered[card_index(context, card, NUM_COLORED_CARDS)];
    }

    std::uint32_t &colored_pick(const Context &context, std::size_t card)
    {
        return colored_picked[card_index(context, card, NUM_COLORED_CARDS)];
    }

    std::uint32_t &colored_pick_win(const Context &context, std::size_t card)
    {
        return colored_picked_win[card_index(context, card, NUM_COLORED_CARDS)];
    }

    std::uint32_t &colored_pick_heart_win(const Context &context, std::size_t card)
    {
        return colored_picked_heart_win[card_index(context, card, NUM_COLORED_CARDS)];
    }

    std::uint32_t &colorless_offer(const Context &context, std::size_t card)
    {
        return colorless_offered[card_index(context, card, NUM_COLORLESS_CARDS)];
    }

    std::uint32_t &colorless_pick(const Context &context, std::size_t card)
    {
        return colorless_picked[card_index(context, card, NUM_COLORLESS_CARDS)];
    }

    std::uint32_t &colorless_pick_win(const Context &context, std::size_t card)
    {
        return colorless_picked_win[card_index(context, card, NUM_COLORLESS_CARDS)];
    }

    std::uint32_t &colorless_pick_heart_win(const Context &context, std::size_t card)
    {
        return colorless_picked_heart_win[card_index(context, card, NUM_COLORLESS_CARDS)];
    }
};


arrow::Result<std::vector<fs::path>> find_parquet_files(const fs::path &directory)
{
    std::vector<fs::path> files;

    for (const auto &entry : fs::directory_iterator(directory))
    {
        if (entry.is_regular_file() && entry.path().extension() == ".parquet")
        {
            files.push_back(entry.path());
        }
    }

    std::ranges::sort(files);

    return files;
}

arrow::Status process_file(const fs::path &path)
{
    // Parquet reader can stream batches
    parquet::ReaderProperties parquet_properties{arrow::default_memory_pool()};

    parquet_properties.enable_buffered_stream();

    // We are parallelizing whole files with OpenMP, so don't use
    // Arrow to parallelize columns inside every file.
    parquet::ArrowReaderProperties arrow_properties{false};

    // Maximum rows returned in each RecordBatch.
    arrow_properties.set_batch_size(128 * 1024);

    parquet::arrow::FileReaderBuilder builder;

    ARROW_RETURN_NOT_OK(builder.OpenFile(path.string(), false, parquet_properties));

    builder.properties(arrow_properties);

    ARROW_ASSIGN_OR_RAISE(auto reader, builder.Build());

    // Get the schema so we can find our columns.
    std::shared_ptr<arrow::Schema> schema;
    ARROW_RETURN_NOT_OK(reader->GetSchema(&schema));

    std::vector<int> column_indices;
    column_indices.reserve(std::size(REQUIRED_COLUMNS));

    for (std::string_view name : REQUIRED_COLUMNS)
    {
        const int index = schema->GetFieldIndex(std::string{name});

        if (index == -1)
        {
            return arrow::Status::Invalid("Missing column '", name, "' in ", path.string());
        }

        column_indices.push_back(index);
    }

    std::vector<int> row_groups(reader->num_row_groups());
    std::iota(row_groups.begin(), row_groups.end(), 0);

    ARROW_ASSIGN_OR_RAISE(
        auto batch_reader,
        reader->GetRecordBatchReader(
            row_groups,
            column_indices
        )
    );

    while (true)
    {
        ARROW_ASSIGN_OR_RAISE(auto batch, batch_reader->Next());

        if (!batch)
        {
            break;
        }

        // process_batch(*batch, local_matrix);
    }

    return arrow::Status::OK();
}


arrow::Status run(const fs::path &directory)
{
    ARROW_ASSIGN_OR_RAISE(auto files, find_parquet_files(directory));

    if (files.empty())
    {
        return arrow::Status::Invalid("No Parquet files found in ", directory.string());
    }

    std::cout << "Found " << files.size() << " files\n"
              << "OpenMP threads: " << omp_get_max_threads() << '\n';

    bool failed = false;

// Dynamic scheduling means a thread that finishes one file immediately
// takes another instead of waiting for slower threads.
#pragma omp parallel for schedule(dynamic)
    for (std::size_t i = 0; i < files.size(); ++i)
    {
        const arrow::Status status = process_file(files[i]);

        if (!status.ok())
        {
#pragma omp critical
            {
                std::cerr << "Error reading " << files[i] << ": " << status << '\n';

                failed = true;
            }
        }
    }

    if (failed)
    {
        return arrow::Status::IOError("One or more files failed");
    }

    return arrow::Status::OK();
}


int main(int argc, char **argv)
{
    if (argc != 2)
    {
        std::cerr << "Usage: " << argv[0] << " <parquet-directory>\n";

        return 1;
    }

    const arrow::Status status = run(argv[1]);

    if (!status.ok())
    {
        std::cerr << status << '\n';
        return 1;
    }

    return 0;
}
