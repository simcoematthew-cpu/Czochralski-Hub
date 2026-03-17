"""
Phase 2: Agent Cloud Demand Engine

Multi-agent demand generation and RL-driven auctioning
for resource allocation.
"""

# Stochastic demand model replacing deterministic Jevons Paradox
from .stochastic_demand import (
    StochasticDemandEngine,
    Bid,
    QueueSnapshot,
    UrgencyClass,
    low_demand_scenario,
    moderate_demand_scenario,
    saturated_demand_scenario,
)

# Original modules (kept for reference - DemandEngine has import issues
# from .demand_engine import DemandEngine
# from .auctioneer import Auctioneer
# from .market_interface import MarketInterface

__all__ = [
    # Original modules (DemandEngine temporarily removed due to import issue)
    # "DemandEngine",
    # "Auctioneer",
    # "MarketInterface",
    # New stochastic demand model
    "StochasticDemandEngine",
    "Bid",
    "QueueSnapshot",
    "UrgencyClass",
    "low_demand_scenario",
    "moderate_demand_scenario",
    "saturated_demand_scenario",
]
