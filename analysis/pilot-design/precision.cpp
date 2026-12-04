#include <algorithm>
#include <array>
#include <charconv>
#include <cmath>
#include <cstdint>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <locale>
#include <random>
#include <stdexcept>
#include <string>
#include <string_view>
#include <system_error>
#include <vector>

namespace {

constexpr int components = 3;
constexpr int conditions = 8;
constexpr int metrics = 8;
constexpr int negative_cases_per_component = 4;
constexpr int changes_per_component = 2;
constexpr int pilot_stages = 2;
constexpr int pilot_methods = 4;
constexpr int pilot_preparations_per_method_component = 2;
constexpr int pilot_cases_per_component = 2;
constexpr int full_candidate_components = 4;
constexpr double target_width = 0.20;
constexpr double shared_family_sd = 0.45;
constexpr double shared_case_sd = 0.60;
constexpr double condition_case_sd = 0.35;
constexpr std::array component_offsets{-0.25, 0.0, 0.25};
constexpr std::array target_rates{0.40, 0.50, 0.50, 0.60, 0.50, 0.60, 0.50, 0.60};
constexpr std::array metric_names{
    "A0_S1-S0", "A1_S1-S0", "A2_S1-S0", "A3_S1-S0", "A1-A0_S0", "A2-A0_S0",
    "A3-A0_S0", "mean_skill"
};
using Rates = std::array<double, conditions>;
using Contrasts = std::array<double, metrics>;

struct Design {
    const char* name;
    int families;
    int cases_per_family;
    int preparations;

    constexpr int positive_cases() const { return families * cases_per_family; }
    constexpr int cases() const { return positive_cases() + negative_cases_per_component; }
};

constexpr Design initial_design{"initial", 4, 2, 5};
constexpr std::array designs{
    Design{"lean", 4, 1, 3},
    Design{"case_heavy", 2, 4, 5},
    initial_design,
    Design{"family_heavy", 6, 2, 4},
    Design{"prep_heavy", 3, 2, 6},
    Design{"family_diverse", 8, 1, 5},
    Design{"larger", 8, 2, 8}
};

struct Sessions {
    int pilot_prep;
    int pilot_analysis;
    int e0;
    int e1;
    int e2;
    int x7;
    int x13;

    constexpr int subtotal() const {
        return pilot_prep + pilot_analysis + e0 + e1 + e2 + x7 + x13;
    }
};

constexpr Sessions sessions_for(const Design& design, int component_count) {
    const int r = design.preparations;
    const int pilot_prep = pilot_stages * pilot_methods * component_count
        * pilot_preparations_per_method_component;
    return {
        pilot_prep,
        pilot_prep * pilot_cases_per_component,
        component_count * conditions * r,
        component_count * design.cases() * conditions * r,
        component_count * changes_per_component * conditions * r,
        component_count * design.cases() * r,
        3 * r
    };
}

struct FamilyScenario {
    const char* name;
    double condition_sd;
};

struct AssetScenario {
    const char* name;
    double sd;
    double failure_rate;
};

constexpr std::array families{
    FamilyScenario{"low", 0.20}, FamilyScenario{"medium", 0.55}, FamilyScenario{"high", 0.90}
};
constexpr std::array assets{
    AssetScenario{"low", 0.15, 0.02}, AssetScenario{"medium", 0.40, 0.07},
    AssetScenario{"high", 0.70, 0.14}
};

class Random {
public:
    explicit Random(std::uint64_t seed) : engine_(seed) {}

    double uniform() { return std::ldexp(static_cast<double>(engine_() >> 11), -53); }

    int index(int size) {
        const auto bound = static_cast<std::uint64_t>(size);
        const auto threshold = (std::uint64_t{0} - bound) % bound;
        auto value = engine_();
        while (value < threshold) {
            value = engine_();
        }
        return static_cast<int>(value % bound);
    }

    double normal(double sd) {
        if (has_spare_) {
            has_spare_ = false;
            return sd * spare_;
        }
        const double radius = std::sqrt(-2.0 * std::log1p(-uniform()));
        const double angle = 6.2831853071795864769 * uniform();
        spare_ = radius * std::sin(angle);
        has_spare_ = true;
        return sd * radius * std::cos(angle);
    }

private:
    std::mt19937_64 engine_;
    bool has_spare_ = false;
    double spare_ = 0.0;
};

std::uint64_t derive_seed(std::uint64_t key) {
    // SplitMix64 mixing. Consecutive keys select separate generator streams.
    key = (key ^ (key >> 30)) * UINT64_C(0xbf58476d1ce4e5b9);
    key = (key ^ (key >> 27)) * UINT64_C(0x94d049bb133111eb);
    return key ^ (key >> 31);
}

double logistic(double value) {
    return 1.0 / (1.0 + std::exp(-value));
}

double margin(double intercept, double sd, double failure_rate) {
    double weighted_probability = 0.0;
    double total_weight = 0.0;
    for (int step = -80; step <= 80; ++step) {
        const double z = step * 0.1;
        const double weight = std::exp(-0.5 * z * z);
        for (const double offset : component_offsets) {
            weighted_probability += weight * logistic(intercept + offset + sd * z);
            total_weight += weight;
        }
    }
    return (1.0 - failure_rate) * weighted_probability / total_weight;
}

Rates calibrate(const FamilyScenario& family, const AssetScenario& asset) {
    const double sd = std::sqrt(shared_family_sd * shared_family_sd
        + family.condition_sd * family.condition_sd + shared_case_sd * shared_case_sd
        + condition_case_sd * condition_case_sd + asset.sd * asset.sd);
    Rates intercepts{};
    for (int condition = 0; condition < conditions; ++condition) {
        double lower = -12.0;
        double upper = 12.0;
        for (int step = 0; step < 50; ++step) {
            const double midpoint = (lower + upper) / 2.0;
            if (margin(midpoint, sd, asset.failure_rate) < target_rates[condition]) {
                lower = midpoint;
            } else {
                upper = midpoint;
            }
        }
        intercepts[condition] = (lower + upper) / 2.0;
    }
    return intercepts;
}

Contrasts contrast(const Rates& rates) {
    Contrasts values{};
    for (int method = 0; method < 4; ++method) {
        const int without_skill = 2 * method;
        values[method] = rates[without_skill + 1] - rates[without_skill];
        values[7] += values[method] / 4.0;
    }
    for (int method = 1; method < 4; ++method) {
        values[method + 3] = rates[2 * method] - rates[0];
    }
    return values;
}

// Outcomes use [component][condition][preparation][positive case] order.
std::vector<int> generate(const Design& design, const FamilyScenario& family,
                          const AssetScenario& asset, const Rates& intercepts, Random& random) {
    const int cases = design.positive_cases();
    const int preparations = design.preparations;
    std::vector<int> outcome(components * conditions * preparations * cases);
    std::vector<double> shared_case(cases);
    std::vector<double> case_logit(cases);
    for (int component = 0; component < components; ++component) {
        for (int f = 0; f < design.families; ++f) {
            const double shared_family = random.normal(shared_family_sd);
            for (int k = 0; k < design.cases_per_family; ++k) {
                shared_case[f * design.cases_per_family + k] = shared_family
                    + random.normal(shared_case_sd);
            }
        }
        for (int condition = 0; condition < conditions; ++condition) {
            for (int f = 0; f < design.families; ++f) {
                const double family_effect = random.normal(family.condition_sd);
                for (int k = 0; k < design.cases_per_family; ++k) {
                    const int i = f * design.cases_per_family + k;
                    case_logit[i] = intercepts[condition] + component_offsets[component]
                        + shared_case[i] + family_effect + random.normal(condition_case_sd);
                }
            }
            for (int preparation = 0; preparation < preparations; ++preparation) {
                const double effect = random.normal(asset.sd);
                const bool failed = random.uniform() < asset.failure_rate;
                const int start = ((component * conditions + condition) * preparations + preparation)
                    * cases;
                if (failed) {
                    continue;
                }
                for (int i = 0; i < cases; ++i) {
                    outcome[start + i] = random.uniform() < logistic(case_logit[i] + effect);
                }
            }
        }
    }
    return outcome;
}

Contrasts estimate(const Design& design, const std::vector<int>& outcome,
                   std::vector<int>& case_counts, std::vector<int>& asset_counts, Random* bootstrap) {
    const int cases = design.positive_cases();
    const int preparations = design.preparations;
    // Each design gives every family the same number of cases and every component the same
    // number of families. Each family thus contributes equally to this denominator.
    const double denominator = components * cases * preparations;
    Rates rates{};
    for (int component = 0; component < components; ++component) {
        if (bootstrap != nullptr) {
            std::fill(case_counts.begin(), case_counts.end(), 0);
            for (int f = 0; f < design.families; ++f) {
                const int start = bootstrap->index(design.families) * design.cases_per_family;
                for (int k = 0; k < design.cases_per_family; ++k) {
                    ++case_counts[start + bootstrap->index(design.cases_per_family)];
                }
            }
        }
        for (int condition = 0; condition < conditions; ++condition) {
            if (bootstrap != nullptr) {
                std::fill(asset_counts.begin(), asset_counts.end(), 0);
                for (int preparation = 0; preparation < preparations; ++preparation) {
                    ++asset_counts[bootstrap->index(preparations)];
                }
            }
            int detected = 0;
            for (int preparation = 0; preparation < preparations; ++preparation) {
                const int start = ((component * conditions + condition) * preparations + preparation)
                    * cases;
                int on_asset = 0;
                for (int i = 0; i < cases; ++i) {
                    on_asset += case_counts[i] * outcome[start + i];
                }
                detected += asset_counts[preparation] * on_asset;
            }
            rates[condition] += detected / denominator;
        }
    }
    return contrast(rates);
}

double quantile(const std::vector<double>& ordered, double probability) {
    const double position = probability * (ordered.size() - 1);
    const auto lower = static_cast<std::size_t>(std::floor(position));
    const auto upper = static_cast<std::size_t>(std::ceil(position));
    const double fraction = position - lower;
    return ordered[lower] + fraction * (ordered[upper] - ordered[lower]);
}

struct Summary {
    std::vector<double> widths;
    std::vector<double> point_estimates;
    int covers = 0;
    int within_width = 0;
};

void simulate(std::ostream& csv, const Design& design, const FamilyScenario& family,
              const AssetScenario& asset, const Rates& intercepts, int datasets, int draws,
              std::uint64_t stream_seed) {
    const Contrasts truth = contrast(target_rates);
    Random generation(derive_seed(stream_seed));
    Random bootstrap(derive_seed(stream_seed + 1));
    std::array<Summary, metrics> results;
    std::array<std::vector<double>, metrics> bootstrap_estimates;
    for (auto& estimates : bootstrap_estimates) {
        estimates.resize(draws);
    }
    std::vector<int> case_counts(design.positive_cases());
    std::vector<int> asset_counts(design.preparations);
    for (int dataset = 0; dataset < datasets; ++dataset) {
        const auto outcome = generate(design, family, asset, intercepts, generation);
        std::fill(case_counts.begin(), case_counts.end(), 1);
        std::fill(asset_counts.begin(), asset_counts.end(), 1);
        const Contrasts point = estimate(design, outcome, case_counts, asset_counts, nullptr);
        for (int draw = 0; draw < draws; ++draw) {
            const Contrasts differences = estimate(design, outcome, case_counts, asset_counts,
                                                    &bootstrap);
            for (int metric = 0; metric < metrics; ++metric) {
                bootstrap_estimates[metric][draw] = differences[metric];
            }
        }
        for (int metric = 0; metric < metrics; ++metric) {
            auto& estimates = bootstrap_estimates[metric];
            std::sort(estimates.begin(), estimates.end());
            const double lower = quantile(estimates, 0.025);
            const double upper = quantile(estimates, 0.975);
            const double width = upper - lower;
            auto& result = results[metric];
            result.widths.push_back(width);
            result.point_estimates.push_back(point[metric]);
            result.covers += lower <= truth[metric] + 1e-12 && upper >= truth[metric] - 1e-12;
            result.within_width += width <= target_width + 1e-12;
        }
    }
    for (int metric = 0; metric < metrics; ++metric) {
        auto& result = results[metric];
        std::sort(result.widths.begin(), result.widths.end());
        std::sort(result.point_estimates.begin(), result.point_estimates.end());
        const double sampling_width = quantile(result.point_estimates, 0.975)
            - quantile(result.point_estimates, 0.025);
        csv << design.name << ',' << family.name << ',' << asset.name << ',' << metric_names[metric]
            << ',' << 100.0 * truth[metric] << ',' << 100.0 * quantile(result.widths, 0.10)
            << ',' << 100.0 * quantile(result.widths, 0.50)
            << ',' << 100.0 * quantile(result.widths, 0.90) << ',' << 100.0 * sampling_width
            << ',' << static_cast<double>(result.covers) / datasets
            << ',' << static_cast<double>(result.within_width) / datasets << '\n';
    }
}

void write_session_row(std::ostream& csv, const char* id, const Design& design, int component_count,
                       bool simulated) {
    const auto sessions = sessions_for(design, component_count);
    csv << id << ',' << component_count << ',';
    if (simulated) {
        csv << design.families << ',' << design.cases_per_family;
    } else {
        csv << ',';
    }
    csv << ',' << design.positive_cases() << ',' << negative_cases_per_component << ','
        << design.preparations << ',' << sessions.pilot_prep << ',' << sessions.pilot_analysis << ','
        << sessions.e0 << ',' << sessions.e1 << ',' << sessions.e2 << ',' << sessions.x7 << ','
        << sessions.x13 << ',' << sessions.subtotal() << '\n';
}

void write_sessions(std::ostream& csv) {
    csv << "design,components,positive_families_per_component,positive_cases_per_family,"
           "positive_cases_per_component,negative_cases_per_component,preparations_per_condition_"
           "component,pilot_prep,pilot_analysis,e0,e1,e2,x7,x13,subtotal_before_b\n";
    for (const auto& design : designs) {
        write_session_row(csv, design.name, design, components, true);
    }
    write_session_row(csv, "four_component_count_only", initial_design, full_candidate_components,
                      false);
}

void write_evaluation_b(std::ostream& csv) {
    constexpr int initial_subtotal = sessions_for(initial_design, components).subtotal();
    constexpr int full_subtotal = sessions_for(initial_design, full_candidate_components).subtotal();
    static_assert(initial_subtotal == 2139);
    static_assert(full_subtotal == 2847);
    csv << "series,cases_per_series,total_cases,independent_repeats,conditions,"
           "evaluation_b_sessions,added_session_hours_at_cap,grand_total_with_initial,"
           "grand_total_with_four_component\n";
    for (const int series : {4, 5}) {
        for (const int cases_per_series : {2, 4}) {
            const int total_cases = series * cases_per_series;
            for (const int repeats : {2, 3, 5}) {
                const int sessions = conditions * total_cases * repeats;
                csv << series << ',' << cases_per_series << ',' << total_cases << ',' << repeats
                    << ',' << conditions << ',' << sessions << ',' << sessions * 0.5 << ','
                    << initial_subtotal + sessions << ',' << full_subtotal + sessions << '\n';
            }
        }
    }
}

template <class Integer>
Integer parse(std::string_view argument, Integer minimum, const char* name) {
    Integer result{};
    const auto end = argument.data() + argument.size();
    const auto converted = std::from_chars(argument.data(), end, result);
    if (converted.ec != std::errc{} || converted.ptr != end || result < minimum) {
        throw std::invalid_argument(std::string("invalid ") + name);
    }
    return result;
}

std::ofstream open_csv(const std::string& path) {
    std::ofstream csv;
    csv.exceptions(std::ios::failbit | std::ios::badbit);
    csv.open(path);
    csv.imbue(std::locale::classic());
    return csv;
}

}  // namespace

int main(int argc, char** argv) {
    if (argc != 5) {
        std::cerr << "usage: precision SEED DATASETS BOOTSTRAP_DRAWS OUTPUT_DIRECTORY\n";
        return 2;
    }
    try {
        const auto seed = parse<std::uint64_t>(argv[1], 0, "seed");
        const int datasets = parse<int>(argv[2], 2, "dataset count");
        const int draws = parse<int>(argv[3], 2, "bootstrap draw count");
        const std::string directory = argv[4];
        auto sessions = open_csv(directory + "/sessions.csv");
        write_sessions(sessions);
        sessions.close();
        auto evaluation_b = open_csv(directory + "/evaluation-b.csv");
        write_evaluation_b(evaluation_b);
        evaluation_b.close();
        auto precision = open_csv(directory + "/precision.csv");
        precision << "design,family_variation,asset_variation,comparison,true_delta_pp,"
                     "ci_width_p10_pp,ci_width_median_pp,ci_width_p90_pp,sampling_width_pp,"
                     "coverage_fraction,within_20pp_fraction\n";
        precision << std::fixed << std::setprecision(6);
        std::uint64_t stream_key = seed;
        for (const auto& design : designs) {
            for (const auto& family : families) {
                for (const auto& asset : assets) {
                    simulate(precision, design, family, asset, calibrate(family, asset), datasets,
                             draws, stream_key);
                    stream_key += 2;
                }
            }
        }
        precision.close();
    } catch (const std::exception& error) {
        std::cerr << error.what() << '\n';
        return 1;
    }
    return 0;
}
