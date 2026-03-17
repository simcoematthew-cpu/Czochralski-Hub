"""
Swarm Scaling Economics

Module for modeling the economic behavior of agent swarms with
focus on Value Density, Synergy Coefficients, and Co-location Premiums.

Replaces energy arbitrage with Inference Compute Economics based on:

1. Asymptotic Cost Floor: $0.0044 per 1M tokens
   - Derived from $14.52B total 3-year investment
   - Including $1.55B non-energy OPEX
   - Zero marginal energy cost (amortized solar + BESS)

2. Swarm Utility Scaling: Non-linear economic utility with swarm size
   - Synergy Coefficient captures scaling benefits
   - Larger swarms have disproportionately higher value density

3. Co-location Premium: Wafer-scale advantages
   - Sub-millisecond inter-agent latency
   - Higher value for co-located swarms vs. distributed GPU
"""

from dataclasses import dataclass, field
from typing import List, Optional, Dict, Tuple
from datetime import datetime
from enum import Enum
import numpy as np
import math


class SynergyModel(Enum):
    """Types of synergy models for swarm scaling."""
    SUBLINEAR = "sublinear"           # Diminishing returns
    LINEAR = "linear"                 # Constant marginal benefit
    SUPERLINEAR = "superlinear"       # Increasing marginal benefit
    NETWORK = "network"               # Metcalfe's law style
    EXPONENTIAL = "exponential"        # Accelerating returns


class LatencyClass(Enum):
    """Latency class for inter-agent communication."""
    WAFER_SCALE = "wafer_scale"      # < 1ms, co-located on CS-3
    RACK_SCALE = "rack_scale"          # ~1-10ms, same rack GPU
    POD_SCALE = "pod_scale"            # ~10-50ms, same datacenter
    DISTRIBUTED = "distributed"        # > 50ms, multi-region


@dataclass
class SwarmEconomics:
    """
    Economic characteristics of a single agent swarm.
    """
    swarm_id: str
    tps: float                      # Tokens per second (throughput)
    sram_gb: float                  # SRAM footprint
    agent_count: int                 # Number of agents in swarm
    synergy_coefficient: float = 1.0  # Economic scaling factor

    # Derived metrics
    tokens_per_sram_cycle: float = field(init=False)
    value_density_per_million_tokens: float = field(init=False)

    def __post_init__(self):
        """Calculate derived economic metrics."""
        # Tokens per SRAM cycle (efficiency metric)
        # Higher = more efficient use of memory bandwidth
        self.tokens_per_sram_cycle = self.tps / self.sram_gb if self.sram_gb > 0 else 0.0

        # Value density (placeholder - to be set by auction)
        self.value_density_per_million_tokens = 0.0

    def calculate_synergy_utility(
        self,
        model: SynergyModel = SynergyModel.SUPERLINEAR,
        base_utility: float = 1.0
    ) -> float:
        """
        Calculate economic utility based on swarm size (synergy).

        Args:
            model: Synergy scaling model
            base_utility: Base utility per agent

        Returns:
            Total utility with synergy coefficient applied
        """
        # Normalize agent count (divide by 100 as reference)
        n_normalized = self.agent_count / 100.0

        # Apply synergy model
        if model == SynergyModel.SUBLINEAR:
            # Diminishing returns: n^0.8
            utility_factor = n_normalized ** 0.8

        elif model == SynergyModel.LINEAR:
            # Constant marginal benefit: n^1.0
            utility_factor = n_normalized

        elif model == SynergyModel.SUPERLINEAR:
            # Increasing marginal benefit: n^1.2
            utility_factor = n_normalized ** 1.2

        elif model == SynergyModel.NETWORK:
            # Network effects: n^1.5 (Metcalfe's law approximation)
            utility_factor = n_normalized ** 1.5

        elif model == SynergyModel.EXPONENTIAL:
            # Accelerating returns: exponential decay approaching limit
            utility_factor = 1 - np.exp(-n_normalized / 10.0)

        else:
            utility_factor = n_normalized

        # Apply swarm-specific synergy coefficient
        total_utility = base_utility * utility_factor * self.synergy_coefficient

        return total_utility

    def calculate_colocation_multiplier(
        self,
        latency_class: LatencyClass = LatencyClass.WAFER_SCALE
    ) -> float:
        """
        Calculate co-location premium based on latency class.

        Wafer-scale co-location provides significant premium due to
        sub-millisecond inter-agent communication.

        Args:
            latency_class: Latency classification of swarm placement

        Returns:
            Multiplier applied to swarm value (1.0 = no premium)
        """
        if latency_class == LatencyClass.WAFER_SCALE:
            # CS-3 wafer: < 1ms latency, 40% premium
            return 1.4

        elif latency_class == LatencyClass.RACK_SCALE:
            # GPU rack: ~1-10ms latency, 20% premium
            return 1.2

        elif latency_class == LatencyClass.POD_SCALE:
            # Same datacenter: ~10-50ms latency, 10% premium
            return 1.1

        else:  # DISTRIBUTED
            # Multi-region: > 50ms latency, no premium
            return 1.0


class AsymptoticCostModel:
    """
    Asymptotic Cost Floor model for inference economics.

    Based on $14.52B total 3-year investment + $1.55B non-energy OPEX.

    Key assumptions:
    - Zero marginal energy cost (amortized 500 MW solar + 1.6 GWh BESS)
    - Cost floor is asymptotic: approaches $0.0044/1M tokens at scale
    - Facility operates as Fixed-Cost Decision Factory
    """

    # Constants
    ASYMPTOTIC_COST_FLOOR = 0.0044  # $ per 1 million tokens
    TOTAL_INVESTMENT_3YR = 14_520_000_000.0  # $14.52B
    NON_ENERGY_OPEX_3YR = 1_550_000_000.0  # $1.55B
    TOTAL_COST_3YR = 16_070_000_000.0  # $16.07B
    ANNUAL_FIXED_COST = 5_356_666_667.0  # $5.36B/year

    # Hardware constraints
    MAX_TPS = 43_480_000.0  # 43.48M TPS throughput wall
    MAX_SRAM_GB = 22_000.0  # 22 TB

    def __init__(
        self,
        utilization_target: float = 0.85
    ):
        """
        Initialize cost model.

        Args:
            utilization_target: Target utilization rate (0.0-1.0)
        """
        self.utilization_target = utilization_target

        # Calculate effective annual output at target utilization
        self.annual_token_output = (
            self.MAX_TPS *
            60 * 60 * 24 * 365 *
            self.utilization_target
        )  # tokens per year

    def calculate_cost_per_million_tokens(
        self,
        tps: float,
        sram_gb: float,
        latency_class: LatencyClass = LatencyClass.WAFER_SCALE
    ) -> float:
        """
        Calculate cost per million tokens for a given swarm.

        Since energy cost is zero, this is purely based on:
        - Capacity allocation (fixed cost amortization)
        - Co-location premium (wafer-scale efficiency)

        Args:
            tps: Swarm throughput (TPS)
            sram_gb: Swarm SRAM footprint (GB)
            latency_class: Latency class for co-location premium

        Returns:
            Cost in USD per 1 million tokens
        """
        # Base cost floor
        cost_per_million = self.ASYMPTOTIC_COST_FLOOR

        # Efficiency discount: higher throughput = lower effective cost
        # (captures economies of scale)
        throughput_efficiency = min(1.0, tps / (self.MAX_TPS * 0.01))
        efficiency_discount = 0.8 + (0.2 * throughput_efficiency)

        # Co-location penalty (lower latency = lower cost)
        # Wafer-scale is most efficient
        colocation_factor = 1.0
        if latency_class == LatencyClass.WAFER_SCALE:
            colocation_factor = 1.0  # Baseline
        elif latency_class == LatencyClass.RACK_SCALE:
            colocation_factor = 1.1  # 10% higher cost
        elif latency_class == LatencyClass.POD_SCALE:
            colocation_factor = 1.2  # 20% higher cost
        else:  # DISTRIBUTED
            colocation_factor = 1.5  # 50% higher cost

        # Effective cost
        effective_cost = cost_per_million * efficiency_discount * colocation_factor

        return effective_cost

    def calculate_value_potential(
        self,
        swarm: SwarmEconomics,
        auction_price: float,
        latency_class: LatencyClass = LatencyClass.WAFER_SCALE
    ) -> float:
        """
        Calculate value potential of a swarm.

        Value = (auction_price - cost_floor) * throughput * colocation_premium

        Args:
            swarm: Swarm economics
            auction_price: Auction clearing price ($/1M tokens)
            latency_class: Latency class for co-location premium

        Returns:
            Value potential in USD/hour
        """
        # Cost per million tokens
        cost_per_million = self.calculate_cost_per_million(
            swarm.tps,
            swarm.sram_gb,
            latency_class
        )

        # Spread (profit per million tokens)
        spread = auction_price - cost_per_million

        # Co-location premium
        colocation_multiplier = swarm.calculate_colocation_multiplier(latency_class)

        # Hourly value
        tokens_per_hour = swarm.tps * 3600
        millions_per_hour = tokens_per_hour / 1_000_000
        hourly_value = spread * millions_per_hour * colocation_multiplier

        return max(0.0, hourly_value)

    def calculate_scarcity_premium(
        self,
        auction_price: float,
        demand_pressure: float = 1.0
    ) -> float:
        """
        Calculate scarcity premium.

        Premium represents the spread between auction clearing price
        and the asymptotic cost floor, amplified by demand pressure.

        Args:
            auction_price: Auction clearing price ($/1M tokens)
            demand_pressure: Demand multiplier (1.0 = baseline)

        Returns:
            Scarcity premium in $/1M tokens
        """
        # Base spread
        base_spread = auction_price - self.ASYMPTOTIC_COST_FLOOR

        # Scarcity premium: spread amplified by demand
        # As auction price approaches floor, demand approaches infinity (Jevons Paradox)
        if auction_price <= self.ASYMPTOTIC_COST_FLOOR:
            # Near floor: infinite demand, scarcity premium approaches infinity
            # But bounded by capacity constraints
            scarcity_premium = float('inf')
        else:
            # Above floor: scarcity premium scales inversely with price
            price_ratio = self.ASYMPTOTIC_COST_FLOOR / auction_price
            scarcity_premium = base_spread * (1.0 + price_ratio) * demand_pressure

        return max(0.0, scarcity_premium)


class SwarmScalingEngine:
    """
    Engine for modeling swarm scaling economics and value density.

    Tracks swarm allocations, calculates synergies, and optimizes
    for value density rather than energy arbitrage.
    """

    def __init__(self, cost_model: AsymptoticCostModel):
        """
        Initialize swarm scaling engine.

        Args:
            cost_model: Asymptotic cost model
        """
        self.cost_model = cost_model
        self.swarms: Dict[str, SwarmEconomics] = {}
        self.swarm_allocations: Dict[str, str] = {}  # swarm_id -> wafer_id

        # Synergy tracking
        self.synergy_matrix: Dict[Tuple[str, str], float] = {}  # (id1, id2) -> synergy

    def add_swarm(
        self,
        swarm: SwarmEconomics
    ) -> None:
        """
        Add a swarm to the engine.

        Args:
            swarm: Swarm economics
        """
        self.swarms[swarm.swarm_id] = swarm

    def calculate_total_synergy(
        self,
        swarm_ids: List[str]
    ) -> float:
        """
        Calculate total synergy for a set of co-located swarms.

        Synergy is multiplicative: swarms benefit from each other's presence.

        Args:
            swarm_ids: List of co-located swarm IDs

        Returns:
            Total synergy multiplier
        """
        if len(swarm_ids) <= 1:
            return 1.0

        # Base synergy from swarm sizes
        total_agents = sum(
            self.swarms[sid].agent_count
            for sid in swarm_ids
            if sid in self.swarms
        )

        # Normalize and apply superlinear scaling
        n_normalized = total_agents / 100.0
        synergy_multiplier = n_normalized ** 0.5  # sqrt scaling

        # Cap at reasonable limit
        return min(synergy_multiplier, 3.0)

    def optimize_packing_by_value_density(
        self,
        available_swarms: List[str],
        available_tps: float,
        available_sram: float,
        auction_price: float
    ) -> Tuple[List[str], float]:
        """
        Optimize swarm packing by value density.

        Prioritizes swarms with highest value density
        (value per unit of resource).

        Args:
            available_swarms: List of available swarm IDs
            available_tps: Available TPS capacity
            available_sram: Available SRAM capacity (GB)
            auction_price: Auction clearing price

        Returns:
            (selected_swarm_ids, total_value_density)
        """
        # Calculate value density for each swarm
        swarm_values = []

        for swarm_id in available_swarms:
            if swarm_id not in self.swarms:
                continue

            swarm = self.swarms[swarm_id]

            # Calculate value potential
            hourly_value = self.cost_model.calculate_value_potential(
                swarm,
                auction_price,
                LatencyClass.WAFER_SCALE  # Assume wafer-scale
            )

            # Calculate resource intensity
            resource_intensity = swarm.tps * swarm.sram_gb

            # Value density = value / resource intensity
            value_density = hourly_value / resource_intensity if resource_intensity > 0 else 0.0

            swarm_values.append((swarm_id, value_density, swarm))

        # Sort by value density (descending)
        swarm_values.sort(key=lambda x: x[1], reverse=True)

        # Pack swarms (knapsack-style)
        selected_swarms = []
        used_tps = 0.0
        used_sram = 0.0

        for swarm_id, value_density, swarm in swarm_values:
            # Check capacity
            if (used_tps + swarm.tps <= available_tps and
                used_sram + swarm.sram_gb <= available_sram):

                selected_swarms.append(swarm_id)
                used_tps += swarm.tps
                used_sram += swarm.sram_gb

        # Calculate total value density
        total_density = sum(
            sv[1] for sv in swarm_values
            if sv[0] in selected_swarms
        )

        return selected_swarms, total_density

    def calculate_colocation_benefit(
        self,
        swarm_a: str,
        swarm_b: str
    ) -> float:
        """
        Calculate co-location benefit between two swarms.

        Higher benefit = stronger case for wafer-scale co-location.

        Args:
            swarm_a: First swarm ID
            swarm_b: Second swarm ID

        Returns:
            Benefit score (0.0-1.0)
        """
        if swarm_a not in self.swarms or swarm_b not in self.swarms:
            return 0.0

        swarm_a_data = self.swarms[swarm_a]
        swarm_b_data = self.swarms[swarm_b]

        # Benefit based on combined agent count (synergy)
        combined_agents = swarm_a_data.agent_count + swarm_b_data.agent_count
        synergy_score = min(1.0, combined_agents / 100.0)

        # Benefit based on SRAM efficiency
        total_sram = swarm_a_data.sram_gb + swarm_b_data.sram_gb
        total_tps = swarm_a_data.tps + swarm_b_data.tps
        efficiency_score = (total_tps / total_sram) / 10000.0  # Normalize

        # Combined benefit
        benefit = (synergy_score + efficiency_score) / 2.0

        return min(1.0, benefit)

    def get_summary(self) -> Dict:
        """
        Get summary of swarm scaling economics.

        Returns:
            Dict with economic metrics
        """
        if not self.swarms:
            return {
                "total_swarms": 0,
                "total_agents": 0,
                "total_tps": 0.0,
                "total_sram_gb": 0.0,
                "avg_synergy_coefficient": 0.0,
            }

        total_agents = sum(s.agent_count for s in self.swarms.values())
        total_tps = sum(s.tps for s in self.swarms.values())
        total_sram = sum(s.sram_gb for s in self.swarms.values())
        avg_synergy = sum(s.synergy_coefficient for s in self.swarms.values()) / len(self.swarms)

        return {
            "total_swarms": len(self.swarms),
            "total_agents": total_agents,
            "total_tps": total_tps,
            "total_sram_gb": total_sram,
            "avg_synergy_coefficient": avg_synergy,
            "cost_floor_per_million": self.cost_model.ASYMPTOTIC_COST_FLOOR,
            "max_tps_capacity": self.cost_model.MAX_TPS,
            "tps_utilization": total_tps / self.cost_model.MAX_TPS,
        }


class JevonsParadoxEngine:
    """
    Implements Jevons Paradox for demand modeling.

    As auction price approaches the asymptotic cost floor,
    quantity demanded approaches infinity.
    The RL Auctioneer acts as the primary resource filter.
    """

    def __init__(
        self,
        cost_model: AsymptoticCostModel,
        base_demand: float = 1000.0,
        elasticity: float = 2.0
    ):
        """
        Initialize Jevons Paradox engine.

        Args:
            cost_model: Asymptotic cost model
            base_demand: Base demand at market price
            elasticity: Price elasticity of demand
        """
        self.cost_model = cost_model
        self.base_demand = base_demand
        self.elasticity = elasticity

    def calculate_demand(
        self,
        auction_price: float
    ) -> float:
        """
        Calculate demand using Jevons Paradox model.

        As price → cost_floor, demand → ∞
        As price increases, demand decreases.

        Args:
            auction_price: Auction clearing price

        Returns:
            Demand quantity (infinite if price = cost_floor)
        """
        # If at or below cost floor, infinite demand
        if auction_price <= self.cost_model.ASYMPTOTIC_COST_FLOOR:
            return float('inf')

        # Calculate price ratio relative to cost floor
        price_ratio = auction_price / self.cost_model.ASYMPTOTIC_COST_FLOOR

        # Jevons Paradox: demand increases exponentially as price approaches floor
        # D = D0 * (P/P_floor)^(-elasticity)
        demand = self.base_demand * (price_ratio ** -self.elasticity)

        return demand

    def calculate_equilibrium_price(
        self,
        supply: float
    ) -> float:
        """
        Calculate equilibrium price given supply constraint.

        Solves for price where demand = supply.

        Args:
            supply: Available supply (TPS capacity)

        Returns:
            Equilibrium price ($/1M tokens)
        """
        # D = D0 * (P/P_floor)^(-elasticity)
        # S = D
        # S = D0 * (P/P_floor)^(-elasticity)
        # S/D0 = (P/P_floor)^(-elasticity)
        # (S/D0)^(-1/elasticity) = P/P_floor
        # P = P_floor * (S/D0)^(-1/elasticity)

        if supply <= 0:
            return float('inf')

        price_ratio = (supply / self.base_demand) ** (-1.0 / self.elasticity)
        equilibrium_price = self.cost_model.ASYMPTOTIC_COST_FLOOR * price_ratio

        return equilibrium_price
