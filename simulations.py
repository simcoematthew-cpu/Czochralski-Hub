"""
Czochralski Hub: Simulation Functions

All simulation and helper functions for the facility model.
Imports constants from constants.py.
"""

import math
import random
from constants import *


# === Helper Functions ===

def dot_product(vec1, vec2):
    """Calculate dot product of two vectors."""
    return sum(a * b for a, b in zip(vec1, vec2))


def vector_norm(vec):
    """Calculate L2 norm of a vector."""
    return math.sqrt(sum(x * x for x in vec))


def normalize_vector(vec):
    """Normalize a vector to sum to 1."""
    total = sum(vec)
    if total == 0:
        return vec[:]
    return [x / total for x in vec]


def cosine_similarity(a, b):
    """Calculate cosine similarity between two vectors."""
    dot_val = dot_product(a, b)
    norm_a = vector_norm(a)
    norm_b = vector_norm(b)
    if norm_a == 0 or norm_b == 0:
        return 0.0
    return dot_val / (norm_a * norm_b)


# === Simulation 1: Stochastic Demand Scenarios ===

def generate_poisson_arrivals(arrival_rate_per_second, duration_seconds,
                               mean_tps_per_request, mean_bid_per_million,
                               seed=42):
    """
    Generate stochastic demand arrivals using Poisson process.

    Returns list of dicts: [{'tps': ..., 'bid_per_million': ...}, ...]
    """
    rng = random.Random(seed)
    arrivals = []
    t = 0.0

    while t < duration_seconds:
        # Exponential inter-arrival time
        lambda_rate = arrival_rate_per_second
        if lambda_rate > 0:
            t += -math.log(1.0 - rng.random()) / lambda_rate
        else:
            break

        if t >= duration_seconds:
            break

        # Log-normal TPS per request
        log_mean = math.log(mean_tps_per_request) - 0.5
        tps = math.exp(rng.gauss(log_mean, 1.0))
        tps = max(100.0, tps)  # Minimum 100 TPS

        # Log-normal bid density ($/1M tokens)
        bid_log_mean = math.log(mean_bid_per_million) - 0.5
        bid = math.exp(rng.gauss(bid_log_mean, 0.8))
        bid = max(0.01, bid)  # Minimum $0.01/1M

        arrivals.append({'tps': tps, 'bid_per_million': bid})

    return arrivals


def analyze_arrivals(arrivals, facility_peak_tps):
    """Analyze arrivals and compute queue metrics."""
    total_tps = sum(a['tps'] for a in arrivals)
    queue_pressure = total_tps / facility_peak_tps if facility_peak_tps > 0 else 0

    # Clearing price estimate: median bid weighted by TPS
    sorted_by_bid = sorted(arrivals, key=lambda a: a['bid_per_million'], reverse=True)
    cumulative_tps = 0
    clearing_price = 0

    for a in sorted_by_bid:
        cumulative_tps += a['tps']
        if cumulative_tps >= facility_peak_tps:
            clearing_price = a['bid_per_million']
            break

    if clearing_price == 0 and arrivals:
        clearing_price = min(a['bid_per_million'] for a in arrivals)

    return {
        'num_bids': len(arrivals),
        'total_requested_tps': total_tps,
        'queue_pressure': queue_pressure,
        'clearing_price_estimate': clearing_price,  # Already in $/1M tokens
    }


def run_stochastic_demand_simulation():
    """Run stochastic demand simulation with 3 scenarios."""
    print("1. Running Stochastic Demand Scenarios...")

    scenarios = [
        {
            'name': 'Low Demand',
            'arrival_rate': 20,      # bids/second
            'mean_tps': 50_000,      # Mean TPS per request
            'mean_bid': 0.15,         # Mean bid $/1M tokens
            'target_pressure': 0.6,
        },
        {
            'name': 'Moderate Demand',
            'arrival_rate': 37,
            'mean_tps': 50_000,
            'mean_bid': 0.25,
            'target_pressure': 1.1,
        },
        {
            'name': 'Saturated Demand',
            'arrival_rate': 100,
            'mean_tps': 50_000,
            'mean_bid': 0.40,
            'target_pressure': 3.0,
        },
    ]

    duration_seconds = 60  # 1-minute window
    results = []

    for scenario in scenarios:
        arrivals = generate_poisson_arrivals(
            scenario['arrival_rate'],
            duration_seconds,
            scenario['mean_tps'],
            scenario['mean_bid'],
            seed=hash(scenario['name'])
        )

        analysis = analyze_arrivals(arrivals, PEAK_FACILITY_TPS)

        results.append({
            'name': scenario['name'],
            'arrival_rate': scenario['arrival_rate'],
            'mean_tps': scenario['mean_tps'],
            'mean_bid': scenario['mean_bid'],
            'target_pressure': scenario['target_pressure'],
            'num_bids': analysis['num_bids'],
            'total_requested_tps': analysis['total_requested_tps'],
            'queue_pressure': analysis['queue_pressure'],
            'clearing_price': analysis['clearing_price_estimate'],
        })

        msg = "   {}: {} bids, pressure {:.2f}x, clearing ${:.2f}/1M"
        print(msg.format(scenario['name'], analysis['num_bids'],
                    analysis['queue_pressure'], analysis['clearing_price_estimate']))

    return results


# === Simulation 2: Swarm Scaling & Co-location Premium ===

def run_swarm_scaling_simulation():
    """Run swarm scaling simulation with superlinear synergy."""
    print("2. Running Swarm Scaling Simulation...")

    swarm_sizes = [10, 100, 1000]
    results = []

    for size in swarm_sizes:
        # Superlinear synergy (n^1.2)
        n = size / 100.0
        synergy = n ** 1.2

        # Co-location premium (40% for wafer-scale)
        colocation_premium = 1.4

        # Hourly value calculation
        tps = size * 10_000
        sram = size * 2.0
        millions_per_hour = (tps * 3600) / 1_000_000.0
        hourly_value = (CLEARING_PRICE - COST_FLOOR) * millions_per_hour * colocation_premium

        results.append({
            'swarm_size': size,
            'tps': tps,
            'sram_gb': sram,
            'utility': synergy,
            'colocation_premium': colocation_premium,
            'hourly_value': hourly_value,
        })

        msg = "   {}x swarm: utility {:.2f}x, hourly value ${:.2f}"
        print(msg.format(size, synergy, hourly_value))

    return results


# === Simulation 3: Workload-Mix Throughput Model ===

def run_workload_mix_simulation():
    """Run workload-mix throughput simulation."""
    print("3. Running Workload-Mix Throughput Simulation...")

    results = []

    for key, data in WORKLOAD_CLASSES.items():
        tps_per_system = data['tps_per_system']
        traffic_share = WORKLOAD_MIX[key]

        # Cost floor if 100% this class
        class_tps = tps_per_system * CS3_COUNT * DEFAULT_UTILIZATION
        class_millions = class_tps * SECONDS_PER_YEAR / 1_000_000.0
        class_cost_floor = ANNUAL_FIXED_COST / class_millions

        results.append({
            'class_key': key,
            'label': data['label'],
            'tps_per_system': tps_per_system,
            'traffic_share': traffic_share,
            'cost_floor': class_cost_floor,
            'example_models': data['example_models'],
        })

    # Calculate blended averages
    blended_tps_per_system = sum(
        r['tps_per_system'] * r['traffic_share'] for r in results
    )
    blended_cost_floor = sum(
        r['cost_floor'] * r['traffic_share'] for r in results
    )
    moe_large_tps = WORKLOAD_CLASSES['moe_large']['tps_per_system']
    moe_advantage = blended_tps_per_system / moe_large_tps

    for r in results:
        msg = "   {}: {:.0f}K TPS/system, share {:.0f}%"
        print(msg.format(r['label'], r['tps_per_system'] / 1000,
                    r['traffic_share'] * 100))

    msg = "   Blended: {:.0f}K TPS/system"
    print(msg.format(blended_tps_per_system / 1000))
    msg = "   MoE advantage vs large MoE: {:.2f}x"
    print(msg.format(moe_advantage))

    return results, blended_tps_per_system, blended_cost_floor, moe_advantage


# === Simulation 4: Customer-Mix Revenue Model ===

def run_customer_mix_simulation():
    """Run customer-mix revenue simulation."""
    print("4. Running Customer-Mix Revenue Simulation...")

    results = []

    for key, data in CUSTOMER_TIERS.items():
        price_premium = data['price_premium']
        effective_price = CLEARING_PRICE * price_premium
        traffic_share = data['traffic_share']

        results.append({
            'tier_key': key,
            'label': data['label'],
            'typical_swarm_size': data['typical_swarm_size'],
            'price_premium': price_premium,
            'effective_price': effective_price,
            'traffic_share': traffic_share,
        })

    # Calculate blended clearing price
    blended_price = sum(r['effective_price'] * r['traffic_share'] for r in results)
    uplift_pct = (blended_price - CLEARING_PRICE) / CLEARING_PRICE * 100

    for r in results:
        msg = "   {}: ${:.2f}/1M, share {:.0f}%"
        print(msg.format(r['label'], r['effective_price'], r['traffic_share'] * 100))

    msg = "   Blended: ${:.2f}/1M (uplift {:.1f}%)"
    print(msg.format(blended_price, uplift_pct))

    return results, blended_price, uplift_pct


# === Simulation 5: Dynamic Priority Quantization (DPQ) ===

def run_dpq_simulation():
    """Run DPQ simulation."""
    print("5. Running Dynamic Priority Quantization Simulation...")

    results = []
    queue_pressures = [0.2, 0.4, 0.6, 0.8, 1.0]

    for pressure in queue_pressures:
        # Base queue: 50 swarms requesting 500M TPS total
        base_queue_tps = 500_000_000

        # Effective capacity based on pressure (with DPQ precision modes)
        if pressure < 0.4:
            effective_capacity = EFFECTIVE_TPS * 1.0
            precision_modes = "FP16"
        elif pressure < 0.6:
            effective_capacity = EFFECTIVE_TPS * 1.5
            precision_modes = "FP16 + FP8"
        elif pressure < 0.8:
            effective_capacity = EFFECTIVE_TPS * 2.0
            precision_modes = "FP16 + FP8 + INT8"
        else:
            effective_capacity = EFFECTIVE_TPS * 4.0
            precision_modes = "FP16 + FP8 + INT8 + INT4"

        # Allocated throughput (capped at effective capacity)
        allocated_tps = min(base_queue_tps, effective_capacity)
        expansion_ratio = allocated_tps / EFFECTIVE_TPS

        results.append({
            'queue_pressure': pressure,
            'base_queue_tps': base_queue_tps,
            'effective_capacity': effective_capacity,
            'allocated_tps': allocated_tps,
            'expansion_ratio': expansion_ratio,
            'precision_modes': precision_modes,
        })

    max_expansion = max(r['expansion_ratio'] for r in results)

    for r in results:
        msg = "   {:.0f}% pressure: {:.1f}x ({})"
        print(msg.format(r['queue_pressure'] * 100, r['expansion_ratio'], r['precision_modes']))

    return results, max_expansion


# === Simulation 6: Expert Affinity Packing ===

def build_activation_profile(domain_info):
    """Build expert activation profile from domain info."""
    profile = [0.0] * NUM_EXPERTS
    hot_start, hot_end = domain_info['hot_experts']
    hot_size = hot_end - hot_start
    cold_size = NUM_EXPERTS - hot_size
    hot_prob = domain_info['hot_concentration'] / hot_size if hot_size > 0 else 0
    cold_prob = domain_info['cold_concentration'] / cold_size if cold_size > 0 else 0

    for i in range(NUM_EXPERTS):
        if hot_start <= i < hot_end:
            profile[i] = hot_prob
        else:
            profile[i] = cold_prob

    return profile


def affinity_bonus(overlap):
    """Calculate affinity bonus from overlap."""
    return 1.0 + MAX_AFFINITY_BONUS * (1.0 - overlap)


def run_expert_affinity_simulation():
    """Run expert affinity simulation."""
    print("6. Running Expert Affinity Simulation...")

    # Build activation profiles
    profiles = {}
    for key, info in EXPERT_DOMAINS.items():
        profiles[key] = build_activation_profile(info)

    # Calculate pairwise overlap matrix
    overlap_matrix = {}
    for domain1 in EXPERT_DOMAINS.keys():
        overlap_matrix[domain1] = {}
        for domain2 in EXPERT_DOMAINS.keys():
            overlap = cosine_similarity(profiles[domain1], profiles[domain2])
            overlap_matrix[domain1][domain2] = round(overlap, 3)

    # Calculate affinity bonus for each pair
    coscheduling_pairs = []
    domains = list(EXPERT_DOMAINS.keys())

    for i, domain1 in enumerate(domains):
        for j, domain2 in enumerate(domains):
            if i >= j:  # Avoid duplicates and self-pairs
                continue

            overlap = overlap_matrix[domain1][domain2]
            bonus = affinity_bonus(overlap)
            bonus_pct = (bonus - 1.0) * 100

            if overlap < 0.3:
                complementarity = "High"
            elif overlap < 0.6:
                complementarity = "Medium"
            else:
                complementarity = "Low"

            coscheduling_pairs.append({
                'domain1': domain1,
                'domain2': domain2,
                'overlap': overlap,
                'bonus': bonus,
                'bonus_pct': bonus_pct,
                'complementarity': complementarity,
            })

    # Sort pairs by bonus (descending)
    coscheduling_pairs.sort(key=lambda x: x['bonus_pct'], reverse=True)

    # Fleet-level simulation
    fleet_composition = {
        'code': 25,
        'reasoning': 20,
        'language': 30,
        'retrieval': 15,
        'general': 10,
    }

    total_workloads = sum(fleet_composition.values())

    # Naive pairing: pair randomly (average bonus)
    avg_bonus = sum(p['bonus_pct'] for p in coscheduling_pairs) / len(coscheduling_pairs)
    naive_fleet_bonus = 1.0 + (avg_bonus / 100.0) * 0.5  # 50% paired

    # Optimal pairing: greedy best-first
    unpaired = []
    for domain, count in fleet_composition.items():
        unpaired.extend([domain] * count)

    total_bonus_multiplier = 1.0
    pairs_optimized = 0

    while len(unpaired) >= 2:
        best_pair = None
        best_bonus = 0

        for i in range(len(unpaired)):
            for j in range(i + 1, len(unpaired)):
                domain1 = unpaired[i]
                domain2 = unpaired[j]
                overlap = overlap_matrix[domain1][domain2]
                bonus = (affinity_bonus(overlap) - 1.0)
                if bonus > best_bonus:
                    best_bonus = bonus
                    best_pair = (i, j, domain1, domain2)

        if best_pair:
            i, j, domain1, domain2 = best_pair
            total_bonus_multiplier += best_bonus / (total_workloads / 2)
            pairs_optimized += 1
            unpaired.pop(max(i, j))
            unpaired.pop(min(i, j))
        else:
            break

    optimal_fleet_bonus = total_bonus_multiplier

    msg = "   Optimal fleet bonus: {:.1f}%"
    print(msg.format((optimal_fleet_bonus - 1.0) * 100))

    return {
        'overlap_matrix': overlap_matrix,
        'coscheduling_pairs': coscheduling_pairs,
        'naive_fleet_bonus': naive_fleet_bonus,
        'optimal_fleet_bonus': optimal_fleet_bonus,
        'pairs_optimized': pairs_optimized,
        'total_workloads': total_workloads,
    }


# === Sensitivity Analysis ===

def calculate_sensitivity_scenarios():
    """Calculate sensitivity scenarios for payback analysis."""
    utilization_levels = [0.50, 0.65, 0.80, 0.95]
    clearing_prices = [0.10, 0.20, 0.30, 0.50, 0.60, 1.00]

    results = []
    for util in utilization_levels:
        for price in clearing_prices:
            effective_tps = PEAK_FACILITY_TPS * util
            annual_millions = effective_tps * SECONDS_PER_YEAR / 1_000_000.0
            annual_revenue = price * annual_millions
            annual_profit = annual_revenue - ANNUAL_FIXED_COST

            if annual_profit > 0:
                payback_years = TOTAL_CAPEX / annual_profit
                margin = annual_profit / annual_revenue * 100
            else:
                payback_years = float('inf')
                margin = 0

            results.append({
                'utilization': util,
                'clearing_price': price,
                'annual_revenue_b': annual_revenue / 1e9,
                'annual_profit_b': annual_profit / 1e9,
                'payback_years': payback_years,
                'margin': margin,
            })

    # Maintenance energy impact
    maintenance_energy_mwh_per_year = FACILITY_POWER_MW * 1000 * 8760 * 0.05  # 5% uptime for maintenance
    maintenance_cost_per_year = maintenance_energy_mwh_per_year * 3.0  # $3/MWh grid backup

    return results, maintenance_cost_per_year


def run_per_workload_dpq_simulation():
    """Simulate DPQ accuracy impact across task types."""
    print("9. Running Per-Workload DPQ Accuracy Simulation...")
    from constants import EFFECTIVE_TPS, DPQ_TASK_PROFILES, DPQ_PRECISION_MULTIPLIERS
    
    precisions = ['FP16', 'FP8', 'INT8', 'INT4']
    task_results = []
    for task_key, profile in DPQ_TASK_PROFILES.items():
        task_data = {'key': task_key, 'label': profile['label'], 'traffic_share': profile['traffic_share'], 'note': profile['note'], 'precisions': {}}
        for prec in precisions:
            raw = DPQ_PRECISION_MULTIPLIERS[prec]
            acc = profile['accuracy'][prec]
            task_data['precisions'][prec] = {'raw_multiplier': raw, 'accuracy': acc, 'effective_multiplier': raw * acc}
        task_results.append(task_data)
    
    blended_raw = sum(t['traffic_share'] * t['precisions']['INT4']['raw_multiplier'] for t in task_results)
    blended_effective = sum(t['traffic_share'] * t['precisions']['INT4']['effective_multiplier'] for t in task_results)
    
    optimal_effective = 0.0
    optimal_accuracy = 0.0
    optimal_raw = 0.0
    for task in task_results:
        share = task['traffic_share']
        if task['precisions']['INT4']['accuracy'] >= 0.85:
            p = task['precisions']['INT4']
        else:
            p = task['precisions']['FP8']
        optimal_raw += share * p['raw_multiplier']
        optimal_effective += share * p['effective_multiplier']
        optimal_accuracy += share * p['accuracy']
    
    print(f"   Blended INT4: {blended_raw:.1f}x raw -> {blended_effective:.1f}x quality-adjusted")
    print(f"   Optimal policy: {optimal_effective:.1f}x quality-adjusted")
    
    return {
        'task_results': task_results,
        'blended_int4_raw': blended_raw,
        'blended_int4_effective': blended_effective,
        'optimal_raw_multiplier': optimal_raw,
        'optimal_effective_multiplier': optimal_effective,
        'optimal_avg_accuracy': optimal_accuracy,
    }
