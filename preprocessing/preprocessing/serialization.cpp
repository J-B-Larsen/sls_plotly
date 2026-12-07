#include "serialization.hpp"

#include <algorithm>
#include <array>
#include <atomic>
#include <bit>
#include <cctype>
#include <cstdint>
#include <cstdio>
#include <filesystem>
#include <fstream>
#include <stdexcept>
#include <string>
#include <string_view>
#include <utility>
#include <vector>

#include "cards.hpp"

namespace fs = std::filesystem;

// Mostly written by ChatGPT with human added comments for clarification.

namespace
{
// Format version 1 intentionally fixes the current aggregation layout. If the
// in-memory layout changes later, validation below fails instead of silently
// writing data that the Python reader would interpret incorrectly.
constexpr std::size_t NUM_CHARACTERS   = 4;
constexpr std::size_t NUM_ASCENSIONS   = 2;
constexpr std::size_t NUM_ACT_SEGMENTS = 7;
constexpr std::size_t NUM_HP_BUCKETS   = 50;
constexpr std::size_t NUM_CONTEXTS     = NUM_CHARACTERS * NUM_ASCENSIONS * NUM_ACT_SEGMENTS * NUM_HP_BUCKETS;

constexpr std::size_t NUM_COLORED_CARDS   = IRONCLAD_CARDS.size();
constexpr std::size_t NUM_COLORLESS_CARDS = COLORLESS_CARDS.size();

using CounterVector = std::vector<std::atomic<std::uint32_t>>;
using CounterMember = CounterVector AggregateCounts::*;

struct ParsedVersion
{
    bool valid = false;
    int year   = 0;
    int month  = 0;
    int day    = 0;
    std::string suffix;
};

ParsedVersion parse_version(std::string_view value)
{
    std::string text(value);
    ParsedVersion parsed;
    int consumed = 0;

    // The 3 here might look a bit confusing. It the number of arguments successfully matched. We want all three to
    // be matched here.
    if (std::sscanf(text.c_str(), "%d-%d-%d%n", &parsed.year, &parsed.month, &parsed.day, &consumed) != 3)
        return parsed; // Early return is a non-valid parsed version.

    if (parsed.year <= 0 || parsed.month < 1 || parsed.month > 12 || parsed.day < 1 || parsed.day > 31)
        return parsed;

    parsed.valid  = true;
    parsed.suffix = text.substr(static_cast<std::size_t>(consumed));

    // Remove leading '-' and '_' from the suffix
    while (!parsed.suffix.empty() && (parsed.suffix.front() == '-' || parsed.suffix.front() == '_'))
        parsed.suffix.erase(parsed.suffix.begin());

    // Lowercase the sufix
    std::ranges::transform(parsed.suffix, parsed.suffix.begin(),
                           [](unsigned char c) { return static_cast<char>(std::tolower(c)); });

    return parsed;
}

bool version_less(const std::string &a, const std::string &b)
{
    const ParsedVersion pa = parse_version(a);
    const ParsedVersion pb = parse_version(b);

    if (pa.valid != pb.valid)
        return pa.valid;

    if (!pa.valid)
        return a < b;

    if (pa.year != pb.year)
        return pa.year < pb.year;
    if (pa.month != pb.month)
        return pa.month < pb.month;
    if (pa.day != pb.day)
        return pa.day < pb.day;

    if (pa.suffix.empty() != pb.suffix.empty())
        return pa.suffix.empty();

    if (pa.suffix != pb.suffix)
        return pa.suffix < pb.suffix;

    return a < b;
}

void write_json_string(std::ostream &out, std::string_view value)
{
    out << '"';
    for (const unsigned char c : value)
    {
        switch (c)
        {
        case '"':
            out << "\\\"";
            break;
        case '\\':
            out << "\\\\";
            break;
        case '\b':
            out << "\\b";
            break;
        case '\f':
            out << "\\f";
            break;
        case '\n':
            out << "\\n";
            break;
        case '\r':
            out << "\\r";
            break;
        case '\t':
            out << "\\t";
            break;
        default:
            if (c < 0x20)
            {
                static constexpr char HEX[] = "0123456789abcdef";
                out << "\\u00" << HEX[(c >> 4) & 0x0f] << HEX[c & 0x0f];
            } else
            {
                out << static_cast<char>(c);
            }
        }
    }
    out << '"';
}

template<typename Range>
void write_json_string_array(std::ostream &out, const Range &values)
{
    out << '[';
    bool first = true;
    for (const auto &value : values)
    {
        if (!first)
            out << ',';
        first = false;
        write_json_string(out, value);
    }
    out << ']';
}

std::uint16_t to_little_endian(std::uint16_t value)
{
    if constexpr (std::endian::native == std::endian::little)
        return value;

    return static_cast<std::uint16_t>((value >> 8) | (value << 8));
}

std::uint32_t to_little_endian(std::uint32_t value)
{
    if constexpr (std::endian::native == std::endian::little)
        return value;

    return ((value & 0x000000ffu) << 24) | ((value & 0x0000ff00u) << 8) | ((value & 0x00ff0000u) >> 8) |
           ((value & 0xff000000u) >> 24);
}

std::string shape_text(const std::vector<std::size_t> &shape)
{
    std::string result = "(";
    for (std::size_t i = 0; i < shape.size(); ++i)
    {
        if (i != 0)
            result += ", ";
        result += std::to_string(shape[i]);
    }
    if (shape.size() == 1)
        result += ',';
    result += ')';
    return result;
}

void write_npy_header(std::ostream &out, const std::vector<std::size_t> &shape)
{
    constexpr std::array<unsigned char, 6> MAGIC = {0x93, 'N', 'U', 'M', 'P', 'Y'};
    out.write(reinterpret_cast<const char *>(MAGIC.data()), static_cast<std::streamsize>(MAGIC.size()));

    const unsigned char major = 1;
    const unsigned char minor = 0;
    out.put(static_cast<char>(major));
    out.put(static_cast<char>(minor));

    std::string header = "{'descr': '<u4', 'fortran_order': False, 'shape': " + shape_text(shape) + ", }";

    // NumPy v1.0 requires the full header prefix + header to end on a 16-byte boundary.
    constexpr std::size_t PREFIX_SIZE = 10; // magic + version + uint16 header length
    std::size_t padding               = 16 - ((PREFIX_SIZE + header.size() + 1) % 16);
    if (padding == 16)
        padding = 0;

    header.append(padding, ' ');
    header.push_back('\n');

    if (header.size() > 0xffff)
        throw std::runtime_error("NumPy header is unexpectedly large");

    const std::uint16_t header_length = to_little_endian(static_cast<std::uint16_t>(header.size()));
    out.write(reinterpret_cast<const char *>(&header_length), sizeof(header_length));
    out.write(header.data(), static_cast<std::streamsize>(header.size()));
}

void validate_vector_size(const std::vector<const AggregateCounts *> &versions,
                          CounterMember member,
                          std::size_t expected_size,
                          std::string_view name)
{
    for (const AggregateCounts *counts : versions)
    {
        if ((counts->*member).size() != expected_size)
        {
            throw std::runtime_error("Aggregation layout does not match serialization format for " + std::string(name));
        }
    }
}

void replace_file(const fs::path &temporary, const fs::path &final)
{
    std::error_code ec;
    fs::remove(final, ec);
    ec.clear();
    fs::rename(temporary, final, ec);
    if (ec)
        throw std::runtime_error("Could not replace '" + final.string() + "': " + ec.message());
}

void write_counter_array(const fs::path &directory,
                         std::string_view filename,
                         const std::vector<const AggregateCounts *> &versions,
                         CounterMember member,
                         std::size_t counters_per_context,
                         std::vector<std::size_t> trailing_shape)
{
    const std::size_t expected_size = NUM_CONTEXTS * counters_per_context;
    validate_vector_size(versions, member, expected_size, filename);

    std::vector<std::size_t> shape;
    shape.reserve(2 + trailing_shape.size());
    shape.push_back(NUM_CONTEXTS);
    shape.push_back(versions.size());
    shape.insert(shape.end(), trailing_shape.begin(), trailing_shape.end());

    const fs::path final_path     = directory / filename;
    const fs::path temporary_path = final_path.string() + ".tmp";

    std::ofstream out(temporary_path, std::ios::binary | std::ios::trunc);
    if (!out)
        throw std::runtime_error("Could not open '" + temporary_path.string() + "' for writing");

    write_npy_header(out, shape);

    std::vector<std::uint32_t> buffer(counters_per_context);

    // Context-major layout: all build versions for one context are adjacent on disk.
    // This is optimized for the interactive reader, which normally selects one
    // context (or a small range of contexts) and combines versions incrementally.
    for (std::size_t context = 0; context < NUM_CONTEXTS; ++context)
    {
        const std::size_t begin = context * counters_per_context;

        for (const AggregateCounts *counts : versions)
        {
            const CounterVector &source = counts->*member;
            for (std::size_t i = 0; i < counters_per_context; ++i)
            {
                buffer[i] = to_little_endian(source[begin + i].load(std::memory_order_relaxed));
            }

            out.write(reinterpret_cast<const char *>(buffer.data()),
                      static_cast<std::streamsize>(buffer.size() * sizeof(std::uint32_t)));

            if (!out)
                throw std::runtime_error("Failed while writing '" + temporary_path.string() + "'");
        }
    }

    out.close();
    if (!out)
        throw std::runtime_error("Failed while closing '" + temporary_path.string() + "'");

    replace_file(temporary_path, final_path);
}

void write_manifest(const fs::path &directory, const std::vector<std::string> &versions)
{
    const fs::path final_path     = directory / "metadata.json";
    const fs::path temporary_path = directory / "metadata.json.tmp";

    std::ofstream out(temporary_path, std::ios::trunc);
    if (!out)
        throw std::runtime_error("Could not open metadata file for writing");

    out << "{\n";
    out << "  \"format\": \"sts-card-aggregate-npy\",\n";
    out << "  \"format_version\": 1,\n";
    out << "  \"dtype\": \"<u4\",\n";

    out << "  \"versions\": ";
    write_json_string_array(out, versions);
    out << ",\n";

    out << "  \"context\": {\n";
    out << "    \"axis_order\": [\"character\",\"ascension\",\"act_segment\",\"hp_bucket\"],\n";
    out << "    \"characters\": [\"IRONCLAD\",\"THE_SILENT\",\"DEFECT\",\"WATCHER\"],\n";
    out << "    \"ascensions\": [0,20],\n";
    out << "    \"act_segments\": [[1,8],[9,17],[18,25],[26,34],[35,42],[43,51],[52,null]],\n";
    out << "    \"hp_bucket_size\": 5,\n";
    out << "    \"hp_bucket_count\": 50\n";
    out << "  },\n";

    out << "  \"cards\": {\n";
    out << "    \"colored_slots\": " << NUM_COLORED_CARDS << ",\n";
    out << "    \"IRONCLAD\": ";
    write_json_string_array(out, IRONCLAD_CARDS);
    out << ",\n";
    out << "    \"THE_SILENT\": ";
    write_json_string_array(out, SILENT_CARDS);
    out << ",\n";
    out << "    \"DEFECT\": ";
    write_json_string_array(out, DEFECT_CARDS);
    out << ",\n";
    out << "    \"WATCHER\": ";
    write_json_string_array(out, WATCHER_CARDS);
    out << ",\n";
    out << "    \"COLORLESS\": ";
    write_json_string_array(out, COLORLESS_CARDS);
    out << "\n  },\n";

    out << "  \"arrays\": {\n";
    out << "    \"colored_pair_counts\": "
           "{\"file\":\"colored_pair_counts.npy\",\"axes\":[\"context\",\"version\",\"picked_upgraded\",\"rejected_"
           "upgraded\",\"picked_card\",\"rejected_card\"]},\n";
    out << "    \"colorless_pair_counts\": "
           "{\"file\":\"colorless_pair_counts.npy\",\"axes\":[\"context\",\"version\",\"picked_upgraded\",\"rejected_"
           "upgraded\",\"picked_card\",\"rejected_card\"]},\n";
    out << "    \"colored_offered\": "
           "{\"file\":\"colored_offered.npy\",\"axes\":[\"context\",\"version\",\"upgraded\",\"card\"]},\n";
    out << "    \"colored_picked\": "
           "{\"file\":\"colored_picked.npy\",\"axes\":[\"context\",\"version\",\"upgraded\",\"card\"]},\n";
    out << "    \"colored_picked_win\": "
           "{\"file\":\"colored_picked_win.npy\",\"axes\":[\"context\",\"version\",\"upgraded\",\"card\"]},\n";
    out << "    \"colored_picked_heart_win\": "
           "{\"file\":\"colored_picked_heart_win.npy\",\"axes\":[\"context\",\"version\",\"upgraded\",\"card\"]},\n";
    out << "    \"colorless_offered\": "
           "{\"file\":\"colorless_offered.npy\",\"axes\":[\"context\",\"version\",\"upgraded\",\"card\"]},\n";
    out << "    \"colorless_picked\": "
           "{\"file\":\"colorless_picked.npy\",\"axes\":[\"context\",\"version\",\"upgraded\",\"card\"]},\n";
    out << "    \"colorless_picked_win\": "
           "{\"file\":\"colorless_picked_win.npy\",\"axes\":[\"context\",\"version\",\"upgraded\",\"card\"]},\n";
    out << "    \"colorless_picked_heart_win\": "
           "{\"file\":\"colorless_picked_heart_win.npy\",\"axes\":[\"context\",\"version\",\"upgraded\",\"card\"]}\n";
    out << "  }\n";
    out << "}\n";

    out.close();
    if (!out)
        throw std::runtime_error("Failed while writing metadata file");

    replace_file(temporary_path, final_path);
}
} // namespace

void serialize_aggregates(const fs::path &directory, const PatchCounts &counts)
{
    if (counts.empty())
        throw std::runtime_error("Cannot serialize an empty aggregate set");

    std::error_code ec;
    fs::create_directories(directory, ec);
    if (ec)
        throw std::runtime_error("Could not create output directory: " + ec.message());

    // metadata.json is the completion marker. Remove an older copy first so an
    // interrupted rewrite cannot look like a complete, internally consistent store.
    fs::remove(directory / "metadata.json", ec);
    fs::remove(directory / "verification.sha256.tsv", ec);

    std::vector<std::string> versions;
    versions.reserve(counts.size());
    for (const auto &[version, _] : counts)
        versions.push_back(version);
    std::ranges::sort(versions, version_less);

    std::vector<const AggregateCounts *> ordered_counts;
    ordered_counts.reserve(versions.size());
    for (const std::string &version : versions)
        ordered_counts.push_back(&counts.at(version));

    write_counter_array(directory, "colored_pair_counts.npy", ordered_counts, &AggregateCounts::colored_pair_counts,
                        2 * 2 * NUM_COLORED_CARDS * NUM_COLORED_CARDS, {2, 2, NUM_COLORED_CARDS, NUM_COLORED_CARDS});

    write_counter_array(directory, "colorless_pair_counts.npy", ordered_counts, &AggregateCounts::colorless_pair_counts,
                        2 * 2 * NUM_COLORLESS_CARDS * NUM_COLORLESS_CARDS,
                        {2, 2, NUM_COLORLESS_CARDS, NUM_COLORLESS_CARDS});

    write_counter_array(directory, "colored_offered.npy", ordered_counts, &AggregateCounts::colored_offered,
                        2 * NUM_COLORED_CARDS, {2, NUM_COLORED_CARDS});
    write_counter_array(directory, "colored_picked.npy", ordered_counts, &AggregateCounts::colored_picked,
                        2 * NUM_COLORED_CARDS, {2, NUM_COLORED_CARDS});
    write_counter_array(directory, "colored_picked_win.npy", ordered_counts, &AggregateCounts::colored_picked_win,
                        2 * NUM_COLORED_CARDS, {2, NUM_COLORED_CARDS});
    write_counter_array(directory, "colored_picked_heart_win.npy", ordered_counts,
                        &AggregateCounts::colored_picked_heart_win, 2 * NUM_COLORED_CARDS, {2, NUM_COLORED_CARDS});

    write_counter_array(directory, "colorless_offered.npy", ordered_counts, &AggregateCounts::colorless_offered,
                        2 * NUM_COLORLESS_CARDS, {2, NUM_COLORLESS_CARDS});
    write_counter_array(directory, "colorless_picked.npy", ordered_counts, &AggregateCounts::colorless_picked,
                        2 * NUM_COLORLESS_CARDS, {2, NUM_COLORLESS_CARDS});
    write_counter_array(directory, "colorless_picked_win.npy", ordered_counts, &AggregateCounts::colorless_picked_win,
                        2 * NUM_COLORLESS_CARDS, {2, NUM_COLORLESS_CARDS});
    write_counter_array(directory, "colorless_picked_heart_win.npy", ordered_counts,
                        &AggregateCounts::colorless_picked_heart_win, 2 * NUM_COLORLESS_CARDS,
                        {2, NUM_COLORLESS_CARDS});

    // Written last so its presence indicates that all arrays were completed.
    write_manifest(directory, versions);
}
