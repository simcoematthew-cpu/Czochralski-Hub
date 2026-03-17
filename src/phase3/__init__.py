"""
Phase 3: Swarm Scaling Economics

Inference Compute Economics and Value Density Modeling.

Replaces energy arbitrage with focus on:
- Asymptotic Cost Floor: $0.0044 per 1M tokens
- Swarm Utility Scaling: Synergy coefficients
- Co-location Premium: Wafer-scale advantages
- Jevons Paradox: Demand modeling
"""

from .swarm_scaling_economics import (
    SwarmEconomics,
    AsymptoticCostModel,
    SwarmScalingEngine,
    JevonsParadoxEngine,
    SynergyModel,
    LatencyClass,
)

__all__ = [
    "SwarmEconomics",
    "AsymptoticCostModel",
    "SwarmScalingEngine",
    "JevonsParadoxEngine",
    "SynergyModel",
    "LatencyClass",
]
