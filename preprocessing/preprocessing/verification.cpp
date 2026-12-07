#include "verification.hpp"

#include <openssl/evp.h>

#include <algorithm>
#include <array>
#include <atomic>
#include <bit>
#include <cstdint>
#include <filesystem>
#include <fstream>
#include <iomanip>
#include <memory>
#include <stdexcept>
#include <string>
#include <string_view>
#include <sstream>
#include <utility>
#include <vector>

namespace fs = std::filesystem;

namespace
{
using CounterVector = std::vector<std::atomic<std::uint32_t>>;
using CounterMember = CounterVector AggregateCounts::*;

struct TensorSpec
{
    std::string_view name;
    CounterMember member;
};

constexpr std::array<TensorSpec, 10> TENSORS = {{
    {"colored_pair_counts", &AggregateCounts::colored_pair_counts},
    {"colorless_pair_counts", &AggregateCounts::colorless_pair_counts},
    {"colored_offered", &AggregateCounts::colored_offered},
    {"colored_picked", &AggregateCounts::colored_picked},
    {"colored_picked_win", &AggregateCounts::colored_picked_win},
    {"colored_picked_heart_win", &AggregateCounts::colored_picked_heart_win},
    {"colorless_offered", &AggregateCounts::colorless_offered},
    {"colorless_picked", &AggregateCounts::colorless_picked},
    {"colorless_picked_win", &AggregateCounts::colorless_picked_win},
    {"colorless_picked_heart_win", &AggregateCounts::colorless_picked_heart_win},
}};

std::uint32_t to_little_endian(std::uint32_t value)
{
    if constexpr (std::endian::native == std::endian::little)
        return value;

    return ((value & 0x000000ffu) << 24) |
           ((value & 0x0000ff00u) << 8) |
           ((value & 0x00ff0000u) >> 8) |
           ((value & 0xff000000u) >> 24);
}

std::string sha256(const CounterVector &values)
{
    struct ContextDeleter
    {
        void operator()(EVP_MD_CTX *context) const { EVP_MD_CTX_free(context); }
    };

    std::unique_ptr<EVP_MD_CTX, ContextDeleter> context(EVP_MD_CTX_new());
    if (!context || EVP_DigestInit_ex(context.get(), EVP_sha256(), nullptr) != 1)
        throw std::runtime_error("Could not initialize SHA-256");

    constexpr std::size_t BUFFER_VALUES = 16 * 1024;
    std::array<std::uint32_t, BUFFER_VALUES> buffer{};

    for (std::size_t offset = 0; offset < values.size(); offset += buffer.size())
    {
        const std::size_t count = std::min(buffer.size(), values.size() - offset);
        for (std::size_t i = 0; i < count; ++i)
        {
            buffer[i] = to_little_endian(values[offset + i].load(std::memory_order_relaxed));
        }

        if (EVP_DigestUpdate(context.get(), buffer.data(), count * sizeof(std::uint32_t)) != 1)
            throw std::runtime_error("SHA-256 update failed");
    }

    std::array<unsigned char, EVP_MAX_MD_SIZE> digest{};
    unsigned int digest_size = 0;
    if (EVP_DigestFinal_ex(context.get(), digest.data(), &digest_size) != 1)
        throw std::runtime_error("SHA-256 finalization failed");

    std::ostringstream result;
    result << std::hex << std::setfill('0');
    for (unsigned int i = 0; i < digest_size; ++i)
        result << std::setw(2) << static_cast<unsigned int>(digest[i]);
    return result.str();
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
} // namespace

void write_verification_hashes(
    const fs::path &directory,
    const PatchCounts &counts)
{
    const fs::path final_path = directory / "verification.sha256.tsv";
    const fs::path temporary_path = final_path.string() + ".tmp";

    std::ofstream out(temporary_path, std::ios::trunc);
    if (!out)
        throw std::runtime_error("Could not open verification file for writing");

    out << "# sts-card-aggregate-sha256-v1\n";
    out << "tensor\tversion\tcounter_count\tsha256\n";

    std::vector<std::string> versions;
    versions.reserve(counts.size());
    for (const auto &[version, _] : counts)
    {
        if (version.find_first_of("\t\r\n") != std::string::npos)
            throw std::runtime_error("Build version contains a tab or newline and cannot be written to verification TSV");
        versions.push_back(version);
    }
    std::ranges::sort(versions);

    for (const TensorSpec &tensor : TENSORS)
    {
        for (const std::string &version : versions)
        {
            const CounterVector &values = counts.at(version).*tensor.member;
            out << tensor.name << '\t'
                << version << '\t'
                << values.size() << '\t'
                << sha256(values) << '\n';
        }
    }

    out.close();
    if (!out)
        throw std::runtime_error("Failed while writing verification file");

    replace_file(temporary_path, final_path);
}
