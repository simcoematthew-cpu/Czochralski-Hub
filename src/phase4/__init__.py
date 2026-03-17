"""
Phase 4: Financial & Competitive Analysis (Refactored)

Fixed-Cost Decision Factory economics based on:
- Zero-Cost Energy: $0/MWh (amortized solar + BESS)
- Scarcity Premium: Spread between cost floor and auction prices
- Hardware Throughput Wall: 43.48M TPS fixed capacity
- Jevons Paradox: Demand → ∞ as price → $0.0044 floor

Includes Dynamic Priority Quantization (DPQ) for resource management.
"""

from .financial_analysis import (
    PrecisionMode,
    PrecisionConfig,
    LatencyClass,
    DynamicPriorityQuantization,
    InferenceEconomics,
    PackingResult,
    PRECISION_MODES,
)

__all__ = [
    "PrecisionMode",
    "PrecisionConfig",
    "LatencyClass",
    "DynamicPriorityQuantization",
    "InferenceEconomics",
    "PackingResult",
    "PRECISION_MODES",
]
