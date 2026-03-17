"""
Czochralski Hub: Facility Constants

All facility hardware, power, investment, throughput, pricing,
workload-mix, customer-mix, and expert affinity constants.
"""


# === Facility Hardware ===
CS3_COUNT = 500
CS3_COST = 2_500_000              # $2.5M per system
CS3_POWER_KW = 23                 # 23 kW per system
CS3_SRAM_GB = 44                  # 44 GB on-chip SRAM per system

# === Power Infrastructure ===
FACILITY_POWER_MW = CS3_COUNT * CS3_POWER_KW / 1000    # 11.5 MW
SOLAR_NAMEPLATE_MW = FACILITY_POWER_MW / 0.28          # ~41 MW (28% capacity factor NM)
BESS_MWH = FACILITY_POWER_MW * 8                       # 92 MWh (8 hours storage)

# === Investment ===
HARDWARE_COST = CS3_COUNT * CS3_COST                    # $1.25B
SOLAR_COST = SOLAR_NAMEPLATE_MW * 1_250_000             # $51M ($1.25/W)
BESS_COST = BESS_MWH * 1000 * 300                      # $28M ($300/kWh)
CONSTRUCTION_COST = 300_000_000                         # $300M
TOTAL_CAPEX = HARDWARE_COST + SOLAR_COST + BESS_COST + CONSTRUCTION_COST  # ~$1.63B
AMORTIZE_YEARS = 5
ANNUAL_OPEX = 75_000_000                                # $75M/year
ANNUAL_FIXED_COST = TOTAL_CAPEX / AMORTIZE_YEARS + ANNUAL_OPEX  # ~$401M/year

# === Throughput ===
AGGREGATE_TPS_PER_SYSTEM = 200_000     # 200K tok/s (blended model mix, conservative)
PEAK_FACILITY_TPS = CS3_COUNT * AGGREGATE_TPS_PER_SYSTEM  # 100M TPS
DEFAULT_UTILIZATION = 0.80
EFFECTIVE_TPS = PEAK_FACILITY_TPS * DEFAULT_UTILIZATION    # 80M TPS

# === Pricing ===
SECONDS_PER_YEAR = 31_536_000
ANNUAL_TOKENS = EFFECTIVE_TPS * SECONDS_PER_YEAR
ANNUAL_MILLIONS = ANNUAL_TOKENS / 1_000_000               # ~2.52B "million-token units"
COST_FLOOR = ANNUAL_FIXED_COST / ANNUAL_MILLIONS           # ~$0.159/1M tokens
CLEARING_PRICE = 0.30                                      # $0.30/1M tokens


# === Constant Validation Assertions ===
assert 1_600_000_000 < TOTAL_CAPEX < 1_700_000_000, f"TOTAL_CAPEX wrong: {TOTAL_CAPEX}"
assert 390_000_000 < ANNUAL_FIXED_COST < 410_000_000, f"ANNUAL_FIXED wrong: {ANNUAL_FIXED_COST}"
assert PEAK_FACILITY_TPS == 100_000_000, f"PEAK_TPS wrong: {PEAK_FACILITY_TPS}"
assert 0.15 < COST_FLOOR < 0.17, f"COST_FLOOR wrong: {COST_FLOOR}"


# === Workload-Mix Constants ===
WORKLOAD_CLASSES = {
    'moe_large': {
        'label': 'Large MoE (GLM-5, DeepSeek-V3 class)',
        'active_params_b': 40,
        'total_params_b': 700,
        'tps_per_system': 350_000,   # Higher: active params fit in SRAM, no all-to-all
        'example_models': 'GLM-5 (744B/40B), DeepSeek-V3 (671B/37B)',
    },
    'moe_medium': {
        'label': 'Medium MoE (Llama 4 Scout class)',
        'active_params_b': 17,
        'total_params_b': 109,
        'tps_per_system': 450_000,   # Highest: small active footprint
        'example_models': 'Llama 4 Scout (109B/17B), Mixtral 8x7B (47B/13B)',
    },
    'dense_large': {
        'label': 'Dense Large (Llama 70B class)',
        'active_params_b': 70,
        'total_params_b': 70,
        'tps_per_system': 80_000,    # Lower: full model active, multi-system pipeline
        'example_models': 'Llama 3.3 70B, Qwen 72B',
    },
}

WORKLOAD_MIX = {
    'moe_large': 0.40,
    'moe_medium': 0.35,
    'dense_large': 0.25,
}


# === Customer-Mix Constants ===
CUSTOMER_TIERS = {
    'single_agent': {
        'label': 'Single-agent API calls',
        'typical_swarm_size': 1,
        'price_premium': 1.0,
        'traffic_share': 0.20,
    },
    'small_swarm': {
        'label': 'Small swarms (5-20 agents)',
        'typical_swarm_size': 10,
        'price_premium': 1.10,
        'traffic_share': 0.30,
    },
    'medium_swarm': {
        'label': 'Medium swarms (50-200 agents)',
        'typical_swarm_size': 100,
        'price_premium': 1.25,
        'traffic_share': 0.30,
    },
    'large_swarm': {
        'label': 'Large swarms (500+ agents)',
        'typical_swarm_size': 1000,
        'price_premium': 1.40,
        'traffic_share': 0.20,
    },
}


# === Expert Affinity Constants (5th Bin Packing Dimension) ===
NUM_EXPERTS = 256
TOP_K_ROUTING = 2
MAX_AFFINITY_BONUS = 0.30  # 30% max throughput improvement

EXPERT_DOMAINS = {
    'code': {
        'label': 'Code Generation & Debugging',
        'hot_experts': (0, 64),
        'hot_concentration': 0.60,
        'cold_concentration': 0.40,
    },
    'reasoning': {
        'label': 'Multi-step Reasoning & Math',
        'hot_experts': (48, 112),     # Partial overlap with code
        'hot_concentration': 0.55,
        'cold_concentration': 0.45,
    },
    'language': {
        'label': 'Translation & Multilingual',
        'hot_experts': (128, 192),    # No overlap with code
        'hot_concentration': 0.65,
        'cold_concentration': 0.35,
    },
    'retrieval': {
        'label': 'RAG & Information Extraction',
        'hot_experts': (192, 256),    # No overlap with code
        'hot_concentration': 0.50,
        'cold_concentration': 0.50,
    },
    'general': {
        'label': 'General Chat & Creative Writing',
        'hot_experts': (64, 160),     # Wide spread
        'hot_concentration': 0.40,
        'cold_concentration': 0.60,
    },
}


# === Per-Workload DPQ Accuracy Constants ===
DPQ_TASK_PROFILES = {
    'classification': {
        'label': 'Classification & Routing',
        'accuracy': {'FP16': 1.00, 'FP8': 0.995, 'INT8': 0.98, 'INT4': 0.95},
        'traffic_share': 0.15,
        'note': 'Binary/categorical output, robust to precision noise',
    },
    'embedding': {
        'label': 'Embedding & RAG Retrieval',
        'accuracy': {'FP16': 1.00, 'FP8': 0.99, 'INT8': 0.97, 'INT4': 0.92},
        'traffic_share': 0.20,
        'note': 'High-dimensional vectors, tolerant to small perturbations',
    },
    'summarization': {
        'label': 'Summarization & Extraction',
        'accuracy': {'FP16': 1.00, 'FP8': 0.98, 'INT8': 0.94, 'INT4': 0.85},
        'traffic_share': 0.20,
        'note': 'Moderate sensitivity, output length amplifies small errors',
    },
    'code_gen': {
        'label': 'Code Generation',
        'accuracy': {'FP16': 1.00, 'FP8': 0.97, 'INT8': 0.90, 'INT4': 0.75},
        'traffic_share': 0.20,
        'note': 'Syntax errors compound — one wrong token breaks entire output',
    },
    'reasoning': {
        'label': 'Multi-step Reasoning & Math',
        'accuracy': {'FP16': 1.00, 'FP8': 0.96, 'INT8': 0.85, 'INT4': 0.65},
        'traffic_share': 0.15,
        'note': 'Errors compound across reasoning steps',
    },
    'long_context': {
        'label': 'Long-context Analysis',
        'accuracy': {'FP16': 1.00, 'FP8': 0.95, 'INT8': 0.82, 'INT4': 0.60},
        'traffic_share': 0.10,
        'note': 'Precision loss accumulates over long sequences',
    },
}

DPQ_PRECISION_MULTIPLIERS = {
    'FP16': 1.0, 'FP8': 1.5, 'INT8': 2.0, 'INT4': 4.0,
}
