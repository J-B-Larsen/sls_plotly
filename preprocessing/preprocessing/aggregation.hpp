#pragma once

#include <atomic>
#include <cstddef>
#include <cstdint>
#include <functional>
#include <optional>
#include <string>
#include <string_view>
#include <unordered_map>
#include <vector>

struct Context
{
    std::uint8_t character;
    std::uint8_t ascension;
    std::uint8_t act_segment;
    std::uint8_t hp_bucket;
};

std::optional<Context> make_context(std::string_view character, int ascension, int floor, int hp);

enum class RewardPool : std::uint8_t
{
    Colored,
    Colorless,
};

struct CardId
{
    RewardPool pool;
    std::uint8_t index;
    bool upgraded;
};

std::optional<CardId> lookup_card(std::uint8_t character, std::string_view raw_name);
bool is_no_card_pick(std::string_view picked);

struct AggregateCounts
{
    std::vector<std::atomic<std::uint32_t>> colored_pair_counts;
    std::vector<std::atomic<std::uint32_t>> colorless_pair_counts;

    std::vector<std::atomic<std::uint32_t>> colored_offered;
    std::vector<std::atomic<std::uint32_t>> colored_picked;
    std::vector<std::atomic<std::uint32_t>> colored_picked_win;
    std::vector<std::atomic<std::uint32_t>> colored_picked_heart_win;

    std::vector<std::atomic<std::uint32_t>> colorless_offered;
    std::vector<std::atomic<std::uint32_t>> colorless_picked;
    std::vector<std::atomic<std::uint32_t>> colorless_picked_win;
    std::vector<std::atomic<std::uint32_t>> colorless_picked_heart_win;

    AggregateCounts();

    std::atomic<std::uint32_t> &colored_pair(const Context &context,
                                             bool picked_upgraded,
                                             bool rejected_upgraded,
                                             std::size_t picked,
                                             std::size_t rejected);

    std::atomic<std::uint32_t> &colorless_pair(const Context &context,
                                               bool picked_upgraded,
                                               bool rejected_upgraded,
                                               std::size_t picked,
                                               std::size_t rejected);

    std::atomic<std::uint32_t> &colored_offer(const Context &context, bool upgraded, std::size_t card);
    std::atomic<std::uint32_t> &colored_pick(const Context &context, bool upgraded, std::size_t card);
    std::atomic<std::uint32_t> &colored_pick_win(const Context &context, bool upgraded, std::size_t card);
    std::atomic<std::uint32_t> &colored_pick_heart_win(const Context &context, bool upgraded, std::size_t card);

    std::atomic<std::uint32_t> &colorless_offer(const Context &context, bool upgraded, std::size_t card);
    std::atomic<std::uint32_t> &colorless_pick(const Context &context, bool upgraded, std::size_t card);
    std::atomic<std::uint32_t> &colorless_pick_win(const Context &context, bool upgraded, std::size_t card);
    std::atomic<std::uint32_t> &colorless_pick_heart_win(const Context &context, bool upgraded, std::size_t card);
};

// Used to prevent needing to create temporary string objects for find ( find(string(...)) )
// Not actually needed, but a lot of these calls are needed, so better to make them efficient from the beginning.
struct TransparentStringHash
{
    using is_transparent = void;

    std::size_t operator()(std::string_view value) const noexcept { return std::hash<std::string_view>{}(value); }
};

using PatchCounts = std::unordered_map<std::string, AggregateCounts, TransparentStringHash, std::equal_to<>>;

std::size_t aggregate_bytes_per_version();
