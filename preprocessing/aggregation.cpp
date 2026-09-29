#include "aggregation.hpp"

#include <array>
#include <unordered_map>

#include "cards.hpp"

namespace
{
constexpr std::size_t NUM_CHARACTERS   = 4;
constexpr std::size_t NUM_ASCENSIONS   = 2; // A0, A20
constexpr std::size_t NUM_ACT_SEGMENTS = 7; // two halves per normal act + Act 4
constexpr std::size_t HP_BUCKET_SIZE   = 5;
constexpr std::size_t NUM_HP_BUCKETS   = 50; // HP 1..250

// Ironclad has the largest colored pool (72). The other characters use 71
// slots and simply leave the final slot unused.
constexpr std::size_t NUM_COLORED_CARDS   = IRONCLAD_CARDS.size();
constexpr std::size_t NUM_COLORLESS_CARDS = COLORLESS_CARDS.size();

static_assert(SILENT_CARDS.size() <= NUM_COLORED_CARDS);
static_assert(DEFECT_CARDS.size() <= NUM_COLORED_CARDS);
static_assert(WATCHER_CARDS.size() <= NUM_COLORED_CARDS);

constexpr std::size_t NUM_CONTEXTS = NUM_CHARACTERS * NUM_ASCENSIONS * NUM_ACT_SEGMENTS * NUM_HP_BUCKETS;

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

std::size_t context_index(const Context &context)
{
    std::size_t index = context.character;
    index             = index * NUM_ASCENSIONS + context.ascension;
    index             = index * NUM_ACT_SEGMENTS + context.act_segment;
    index             = index * NUM_HP_BUCKETS + context.hp_bucket;
    return index;
}

std::size_t card_index(const Context &context, bool upgraded, std::size_t card, std::size_t card_count)
{
    std::size_t index = context_index(context);
    index             = index * 2 + static_cast<std::size_t>(upgraded);
    index             = index * card_count + card;
    return index;
}

std::size_t pair_index(const Context &context,
                       bool picked_upgraded,
                       bool rejected_upgraded,
                       std::size_t picked,
                       std::size_t rejected,
                       std::size_t card_count)
{
    std::size_t index = context_index(context);
    index             = index * 2 + static_cast<std::size_t>(picked_upgraded);
    index             = index * 2 + static_cast<std::size_t>(rejected_upgraded);
    index             = index * card_count + picked;
    index             = index * card_count + rejected;
    return index;
}

struct ParsedCardName
{
    std::string_view base;
    bool upgraded;
};

ParsedCardName parse_card_name(std::string_view card)
{
    const auto plus = card.rfind('+');
    if (plus == std::string_view::npos || plus + 1 == card.size())
        return {card, false};

    bool nonzero_upgrade = false;
    for (std::size_t i = plus + 1; i < card.size(); ++i)
    {
        if (card[i] < '0' || card[i] > '9')
            return {card, false};
        if (card[i] != '0')
            nonzero_upgrade = true;
    }

    return {card.substr(0, plus), nonzero_upgrade};
}

struct CardLookups
{
    std::array<std::unordered_map<std::string_view, std::uint8_t>, NUM_CHARACTERS> colored;
    std::unordered_map<std::string_view, std::uint8_t> colorless;

    CardLookups()
    {
        const auto fill = [](auto &map, const auto &cards) {
            map.reserve(cards.size());
            for (std::size_t i = 0; i < cards.size(); ++i)
                map.emplace(cards[i], static_cast<std::uint8_t>(i));
        };

        fill(colored[0], IRONCLAD_CARDS);
        fill(colored[1], SILENT_CARDS);
        fill(colored[2], DEFECT_CARDS);
        fill(colored[3], WATCHER_CARDS);
        fill(colorless, COLORLESS_CARDS);
    }
};

const CardLookups &card_lookups()
{
    static const CardLookups lookups;
    return lookups;
}

constexpr std::size_t PAIR_COUNTERS_PER_VERSION =
        NUM_CONTEXTS * 2 * 2 * (NUM_COLORED_CARDS * NUM_COLORED_CARDS + NUM_COLORLESS_CARDS * NUM_COLORLESS_CARDS);

constexpr std::size_t CARD_COUNTERS_PER_VERSION = NUM_CONTEXTS * 2 * 4 * (NUM_COLORED_CARDS + NUM_COLORLESS_CARDS);

constexpr std::size_t COUNTERS_PER_VERSION = PAIR_COUNTERS_PER_VERSION + CARD_COUNTERS_PER_VERSION;
} // namespace

std::optional<Context> make_context(std::string_view character, int ascension, int floor, int hp)
{
    const auto c = character_index(character);
    const auto a = ascension_index(ascension);
    const auto f = act_segment_index(floor);
    const auto h = hp_bucket_index(hp);

    if (!c || !a || !f || !h)
        return std::nullopt;

    return Context{
            .character   = *c,
            .ascension   = *a,
            .act_segment = *f,
            .hp_bucket   = *h,
    };
}

std::optional<CardId> lookup_card(std::uint8_t character, std::string_view raw_name)
{
    const ParsedCardName parsed = parse_card_name(raw_name);
    const auto &lookups         = card_lookups();

    if (const auto it = lookups.colored[character].find(parsed.base); it != lookups.colored[character].end())
    {
        return CardId{RewardPool::Colored, it->second, parsed.upgraded};
    }

    if (const auto it = lookups.colorless.find(parsed.base); it != lookups.colorless.end())
    {
        return CardId{RewardPool::Colorless, it->second, parsed.upgraded};
    }

    return std::nullopt;
}

bool is_no_card_pick(std::string_view picked) { return picked == "SKIP" || picked == "SINGING_BOWL"; }

AggregateCounts::AggregateCounts() :
    colored_pair_counts(NUM_CONTEXTS * 2 * 2 * NUM_COLORED_CARDS * NUM_COLORED_CARDS),
    colorless_pair_counts(NUM_CONTEXTS * 2 * 2 * NUM_COLORLESS_CARDS * NUM_COLORLESS_CARDS),
    colored_offered(NUM_CONTEXTS * 2 * NUM_COLORED_CARDS), colored_picked(NUM_CONTEXTS * 2 * NUM_COLORED_CARDS),
    colored_picked_win(NUM_CONTEXTS * 2 * NUM_COLORED_CARDS),
    colored_picked_heart_win(NUM_CONTEXTS * 2 * NUM_COLORED_CARDS),
    colorless_offered(NUM_CONTEXTS * 2 * NUM_COLORLESS_CARDS), colorless_picked(NUM_CONTEXTS * 2 * NUM_COLORLESS_CARDS),
    colorless_picked_win(NUM_CONTEXTS * 2 * NUM_COLORLESS_CARDS),
    colorless_picked_heart_win(NUM_CONTEXTS * 2 * NUM_COLORLESS_CARDS)
{}

std::atomic<std::uint32_t> &AggregateCounts::colored_pair(const Context &context,
                                                          bool picked_upgraded,
                                                          bool rejected_upgraded,
                                                          std::size_t picked,
                                                          std::size_t rejected)
{
    return colored_pair_counts[pair_index(context, picked_upgraded, rejected_upgraded, picked, rejected,
                                          NUM_COLORED_CARDS)];
}

std::atomic<std::uint32_t> &AggregateCounts::colorless_pair(const Context &context,
                                                            bool picked_upgraded,
                                                            bool rejected_upgraded,
                                                            std::size_t picked,
                                                            std::size_t rejected)
{
    return colorless_pair_counts[pair_index(context, picked_upgraded, rejected_upgraded, picked, rejected,
                                            NUM_COLORLESS_CARDS)];
}

std::atomic<std::uint32_t> &AggregateCounts::colored_offer(const Context &context, bool upgraded, std::size_t card)
{
    return colored_offered[card_index(context, upgraded, card, NUM_COLORED_CARDS)];
}

std::atomic<std::uint32_t> &AggregateCounts::colored_pick(const Context &context, bool upgraded, std::size_t card)
{
    return colored_picked[card_index(context, upgraded, card, NUM_COLORED_CARDS)];
}

std::atomic<std::uint32_t> &AggregateCounts::colored_pick_win(const Context &context, bool upgraded, std::size_t card)
{
    return colored_picked_win[card_index(context, upgraded, card, NUM_COLORED_CARDS)];
}

std::atomic<std::uint32_t> &
AggregateCounts::colored_pick_heart_win(const Context &context, bool upgraded, std::size_t card)
{
    return colored_picked_heart_win[card_index(context, upgraded, card, NUM_COLORED_CARDS)];
}

std::atomic<std::uint32_t> &AggregateCounts::colorless_offer(const Context &context, bool upgraded, std::size_t card)
{
    return colorless_offered[card_index(context, upgraded, card, NUM_COLORLESS_CARDS)];
}

std::atomic<std::uint32_t> &AggregateCounts::colorless_pick(const Context &context, bool upgraded, std::size_t card)
{
    return colorless_picked[card_index(context, upgraded, card, NUM_COLORLESS_CARDS)];
}

std::atomic<std::uint32_t> &AggregateCounts::colorless_pick_win(const Context &context, bool upgraded, std::size_t card)
{
    return colorless_picked_win[card_index(context, upgraded, card, NUM_COLORLESS_CARDS)];
}

std::atomic<std::uint32_t> &
AggregateCounts::colorless_pick_heart_win(const Context &context, bool upgraded, std::size_t card)
{
    return colorless_picked_heart_win[card_index(context, upgraded, card, NUM_COLORLESS_CARDS)];
}

std::size_t aggregate_bytes_per_version() { return COUNTERS_PER_VERSION * sizeof(std::atomic<std::uint32_t>); }
