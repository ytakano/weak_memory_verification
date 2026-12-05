"""Simulate conditional precision on the adopted evaluation A allocation."""

import argparse
from collections import defaultdict
from hashlib import sha256
import json
import math
from pathlib import Path
import platform
import random


ROOT = Path(__file__).resolve().parents[1]
TARGETS = (0.40, 0.50, 0.50, 0.60, 0.50, 0.60, 0.50, 0.60)
CONTRASTS = ("A0_S1-S0", "A1_S1-S0", "A2_S1-S0", "A3_S1-S0",
             "A1-A0_S0", "A2-A0_S0", "A3-A0_S0", "mean_skill")
COMPONENT_OFFSETS = (-0.25, -0.25 / 3, 0.25 / 3, 0.25)
LEVELS = ("low", "medium", "high")
FAMILY_SHARED_SD = 0.45
CASE_SHARED_SD = 0.60
CASE_CONDITION_SD = 0.35
REPEATS = 5
GRID = [(value / 10, math.exp(-0.5 * (value / 10) ** 2)) for value in range(-80, 81)]
GRID_TOTAL = sum(weight for _, weight in GRID)
NORMAL_GRID = [(value, weight / GRID_TOTAL) for value, weight in GRID]


def load_shape(acceptance):
    component_families = defaultdict(lambda: defaultdict(int))
    for row in acceptance["cases"]:
        if row["status"] == "adopted" and "e1" in row["uses"] and row["label"] == "VIOLATION":
            component_families[row["target_id"]][row["family_id"]] += 1
    families = sorted({family for counts in component_families.values() for family in counts})
    components = sorted(component_families)
    if len(components) != len(COMPONENT_OFFSETS) or len(families) != 3:
        raise ValueError("expected four adopted components and three distinct violation families")
    family_sizes = {
        family: sum(component_families[component].get(family, 0) for component in components)
        for family in families
    }
    # An equal share for each family. A family spread over two components is counted once.
    shape = []
    for component, offset in zip(components, COMPONENT_OFFSETS):
        groups = [
            (families.index(family), count, 1 / (len(families) * family_sizes[family]))
            for family, count in sorted(component_families[component].items())
        ]
        shape.append((offset, groups))
    return shape


def logistic(value):
    return 1 / (1 + math.exp(-value))


def marginal_probability(intercept, normal_points, failure_rate):
    return (1 - failure_rate) * sum(
        weight * logistic(intercept + point) for point, weight in normal_points
    )


def calibrate(shape, family_sd, asset_sd, failure_rate):
    total_sd = math.sqrt(
        FAMILY_SHARED_SD ** 2 + CASE_SHARED_SD ** 2 + CASE_CONDITION_SD ** 2
        + family_sd ** 2 + asset_sd ** 2
    )
    points = [
        (offset + total_sd * z, weight * count * case_weight)
        for offset, groups in shape for _, count, case_weight in groups for z, weight in NORMAL_GRID
    ]
    intercepts = []
    for target in TARGETS:
        lower, upper = -12.0, 12.0
        for _ in range(50):
            middle = (lower + upper) / 2
            if marginal_probability(middle, points, failure_rate) < target:
                lower = middle
            else:
                upper = middle
        intercepts.append((lower + upper) / 2)
    return intercepts


def contrasts(rates):
    skill = [rates[index + 1] - rates[index] for index in range(0, 8, 2)]
    tool = [rates[index] - rates[0] for index in (2, 4, 6)]
    return skill + tool + [sum(skill) / 4]


def generate(shape, intercepts, family_sd, asset_sd, failure_rate, rng, asset_points):
    """Return component-by-condition asset rates and conditional targets for the same cases."""
    family_shared = [rng.gauss(0, FAMILY_SHARED_SD) for _ in range(3)]
    family_by_condition = [[rng.gauss(0, family_sd) for _ in range(3)] for _ in TARGETS]
    asset_rates = []
    conditional_rates = [0.0] * len(TARGETS)
    for offset, groups in shape:
        shared_case = [
            (family, offset + family_shared[family] + rng.gauss(0, CASE_SHARED_SD), weight)
            for family, count, weight in groups for _ in range(count)
        ]
        component_rates = []
        for condition, intercept in enumerate(intercepts):
            log_odds = [
                (intercept + effect + family_by_condition[condition][family]
                 + rng.gauss(0, CASE_CONDITION_SD), weight)
                for family, effect, weight in shared_case
            ]
            conditional_rates[condition] += sum(
                weight * marginal_probability(value, asset_points, failure_rate)
                for value, weight in log_odds
            )
            rates = []
            for _ in range(REPEATS):
                effect = rng.gauss(0, asset_sd)
                failed = rng.random() < failure_rate
                rates.append(0.0 if failed else sum(
                    weight for value, weight in log_odds if rng.random() < logistic(value + effect)
                ))
            component_rates.append(rates)
        asset_rates.append(component_rates)
    return asset_rates, contrasts(conditional_rates)


def resampled_contrasts(asset_rates, draws, rng):
    """Resample each preparation asset as a unit over its component's fixed cases."""
    condition_draws = []
    for condition in range(len(TARGETS)):
        component_draws = []
        for component in asset_rates:
            selected = iter(rng.choices(component[condition], k=draws * REPEATS))
            groups_of_five = zip(*[selected] * REPEATS)
            component_draws.append([sum(values) / REPEATS for values in groups_of_five])
        condition_draws.append(map(sum, zip(*component_draws)))
    return list(zip(*(contrasts(rates) for rates in zip(*condition_draws))))


def quantile(ordered, probability):
    fraction, index = math.modf(probability * (len(ordered) - 1))
    low = int(index)
    return (1 - fraction) * ordered[low] + fraction * ordered[min(low + 1, len(ordered) - 1)]


def pp(value):
    return round(100 * value, 6)


def simulate(shape, family_sd, asset_sd, fail_rate, seed, datasets, draws, target_width):
    intercepts = calibrate(shape, family_sd, asset_sd, fail_rate)
    asset_points = [(asset_sd * value, weight) for value, weight in NORMAL_GRID]
    generation = random.Random(seed)
    bootstrap = random.Random(seed + 1)
    widths = [[] for _ in CONTRASTS]
    point_estimates = [[] for _ in CONTRASTS]
    conditional_targets = [[] for _ in CONTRASTS]
    conditional_coverage = [0] * len(CONTRASTS)
    for _ in range(datasets):
        rates, truth = generate(shape, intercepts, family_sd, asset_sd, fail_rate, generation, asset_points)
        point = contrasts([sum(sum(component[i]) for component in rates) / REPEATS
                           for i in range(len(TARGETS))])
        for metric, values in enumerate(resampled_contrasts(rates, draws, bootstrap)):
            ordered = sorted(values)
            lower = quantile(ordered, 0.025)
            upper = quantile(ordered, 0.975)
            conditional_coverage[metric] += lower - 1e-12 <= truth[metric] <= upper + 1e-12
            point_estimates[metric].append(point[metric])
            conditional_targets[metric].append(truth[metric])
            widths[metric].append(upper - lower)
    result = {}
    for metric, name in enumerate(CONTRASTS):
        ordered = sorted(widths[metric])
        points = sorted(point_estimates[metric])
        result[name] = {
            "width_median_pp": pp(quantile(ordered, 0.50)),
            "width_p90_pp": pp(quantile(ordered, 0.90)),
            "within_target_width_fraction": round(
                sum(width <= target_width + 1e-12 for width in ordered) / datasets, 6
            ),
            "conditional_coverage_fraction": round(conditional_coverage[metric] / datasets, 6),
            "mean_conditional_target_pp": pp(sum(conditional_targets[metric]) / datasets),
            "estimated_effect_sampling_width_pp": pp(quantile(points, 0.975) - quantile(points, 0.025)),
        }
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=2026120504)
    parser.add_argument("--datasets", type=int)
    parser.add_argument("--draws", type=int)
    args = parser.parse_args()
    acceptance = (ROOT / "protocol/p1-series/acceptance.json").read_bytes()
    preregistration = (ROOT / "protocol/p3/preregistration.json").read_bytes()
    precision = json.loads(preregistration)["precision"]
    datasets = args.datasets if args.datasets is not None else precision["simulated_datasets"]
    draws = args.draws if args.draws is not None else precision["bootstrap_draws_per_dataset"]
    if datasets < 2 or draws < 2:
        parser.error("at least two datasets and two bootstrap draws are required")
    shape = load_shape(json.loads(acceptance))
    scenarios = {}
    for i, family_sd in enumerate(precision["family_logit_sd"]):
        for j, (asset_sd, fail_rate) in enumerate(zip(
            precision["asset_logit_sd"], precision["whole_asset_failure_rates_by_asset_scenario"]
        )):
            scenarios[f"family_{LEVELS[i]}_asset_{LEVELS[j]}"] = simulate(
                shape, family_sd, asset_sd, fail_rate, args.seed + 2 * (3 * i + j),
                datasets, draws, precision["maximum_full_width_pp"] / 100,
            )
    print(json.dumps({
        "schema_version": 1, "analysis": "selected_design_synthetic_sensitivity",
        "distribution": "evaluator_only", "data_used": "P1 adopted E1 violation allocation shape only",
        "acceptance_sha256": sha256(acceptance).hexdigest(),
        "preregistration_sha256": sha256(preregistration).hexdigest(),
        "python_version": platform.python_version(), "seed": args.seed,
        "datasets_per_scenario": datasets, "bootstrap_draws_per_dataset": draws,
        "preparations_per_condition_component": REPEATS,
        "positive_counts_per_component": [sum(count for _, count, _ in groups) for _, groups in shape],
        "case_sampling": "fixed within bootstrap; latent case and family effects regenerated across datasets",
        "scenarios": scenarios,
    }, indent=2))


if __name__ == "__main__":
    main()
