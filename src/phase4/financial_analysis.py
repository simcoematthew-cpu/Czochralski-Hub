"""
Financial & Competitive Analysis (Refactored)

Implements Inference Compute Economics based on:

1. Zero-Cost Energy: $0/MWh due to fully amortized solar + BESS
2. Scarcity Premium: Spread between $0.0044 floor and auction prices
3. Hardware Throughput Wall: Fixed at 43.48M TPS capacity
4. Jevons Paradox: Demand → ∞ as price → $0.0044 floor

Facility operates as a Fixed-Cost Decision Factory where profit
is driven by Packing Efficiency and Inference Density.
"""

from dataclasses import dataclass, field
from typing import List, Optional, Dict, Tuple
from datetime import datetime
from enum import Enum
import numpy as np
import math


class PrecisionMode(Enum):
    """Hardware precision modes for dynamic quantization."""
    FP16 = "fp16"           # 16-bit floating point (baseline)
    FP8 = "fp8"             # 8-bit floating point
    INT8 = "int8"           # 8-bit integer
    INT4 = "int4"           # 4-bit integer (maximum throughput)


class LatencyClass(Enum):
    """Latency class for inter-agent communication."""
    WAFER_SCALE = "wafer_scale"      # < 1ms, co-located on CS-3
    RACK_SCALE = "rack_scale"          # ~1-10ms, same rack GPU
    POD_SCALE = "pod_scale"            # ~10-50ms, same datacenter
    DISTRIBUTED = "distributed"        # > 50ms, multi-region


@dataclass
class PrecisionConfig:
    """
    Configuration for hardware precision modes.

    Each mode trades accuracy for throughput and memory efficiency.
    """
    mode: PrecisionMode
    throughput_multiplier: float      # TPS multiplier vs FP16
    memory_multiplier: float         # SRAM usage multiplier vs FP16
    accuracy_penalty: float         # Accuracy degradation (0.0-1.0)
    bid_density_threshold: float    # Minimum bid density to use this mode


# Precision configurations (typical values)
PRECISION_MODES = {
    PrecisionMode.FP16: PrecisionConfig(
        mode=PrecisionMode.FP16,
        throughput_multiplier=1.0,
        memory_multiplier=1.0,
        accuracy_penalty=0.0,
        bid_density_threshold=0.01,  # $0.01/TPS baseline
    ),
    PrecisionMode.FP8: PrecisionConfig(
        mode=PrecisionMode.FP8,
        throughput_multiplier=1.5,  # 50% more throughput
        memory_multiplier=0.6,   # 40% less memory
        accuracy_penalty=0.02,    # 2% accuracy loss
        bid_density_threshold=0.005,  # $0.005/TPS
    ),
    PrecisionMode.INT8: PrecisionConfig(
        mode=PrecisionMode.INT8,
        throughput_multiplier=2.0,  # 2x more throughput
        memory_multiplier=0.5,   # 50% less memory
        accuracy_penalty=0.05,    # 5% accuracy loss
        bid_density_threshold=0.002,  # $0.002/TPS
    ),
    PrecisionMode.INT4: PrecisionConfig(
        mode=PrecisionMode.INT4,
        throughput_multiplier=4.0,  # 4x more throughput
        memory_multiplier=0.3,   # 70% less memory
        accuracy_penalty=0.15,    # 15% accuracy loss
        bid_density_threshold=0.001,  # $0.001/TPS
    ),
}


class DynamicPriorityQuantization:
    """
    Dynamic Priority Quantization (DPQ) for resource management.

    When queue exceeds capacity, system "expands" throughput by
    lowering precision for lower-priority tokens to maximize
    tokens-per-SRAM-cycle.

    Logic:
    1. Monitor queue length vs. capacity
    2. If over-capacity, enable lower precision modes
    3. Assign precision based on bid density (higher bids = higher precision)
    4. Maximize total tokens processed while meeting quality targets
    """

    def __init__(
        self,
        base_precision: PrecisionMode = PrecisionMode.FP16,
        capacity_tps: float = 43_480_000.0
    ):
        """
        Initialize DPQ engine.

        Args:
            base_precision: Default precision mode
            capacity_tps: Base TPS capacity at FP16
        """
        self.base_precision = base_precision
        self.base_capacity_tps = capacity_tps
        self.current_precision = base_precision
        self.queue_length = 0
        self.active_precision_mode = PrecisionMode.FP16

        # Metrics
        self.precision_history: List[Tuple[datetime, PrecisionMode]] = []
        self.throughput_history: List[float] = []

    def select_precision_for_swarm(
        self,
        bid_density: float,
        queue_pressure: float = 0.0
    ) -> PrecisionMode:
        """
        Select optimal precision mode for a swarm.

        Args:
            bid_density: Bid density ($/TPS)
            queue_pressure: Queue pressure (0.0-1.0, where 1.0 = critical)

        Returns:
            Optimal precision mode
        """
        # Sort precision modes by throughput (highest first)
        sorted_modes = sorted(
            PRECISION_MODES.values(),
            key=lambda m: m.throughput_multiplier,
            reverse=True
        )

        # Select mode with highest throughput that meets bid density threshold
        for mode_config in sorted_modes:
            if bid_density >= mode_config.bid_density_threshold:
                # Check if queue pressure allows this mode
                # High pressure = allow lower precision
                if queue_pressure > 0.8:
                    # Critical: allow all modes
                    return mode_config.mode
                elif queue_pressure > 0.5:
                    # High: allow down to INT4
                    if mode_config.mode in [PrecisionMode.INT4, PrecisionMode.INT8]:
                        return mode_config.mode
                else:
                    # Normal: use best allowed mode
                    return mode_config.mode

        # Fallback to base precision
        return self.base_precision

    def calculate_effective_throughput(
        self,
        precision: PrecisionMode,
        base_tps: float
    ) -> float:
        """
        Calculate effective throughput at given precision.

        Args:
            precision: Precision mode
            base_tps: Base TPS at FP16

        Returns:
            Effective TPS
        """
        config = PRECISION_MODES[precision]
        return base_tps * config.throughput_multiplier

    def calculate_memory_reduction(
        self,
        precision: PrecisionMode,
        base_sram_gb: float
    ) -> float:
        """
        Calculate SRAM usage at given precision.

        Args:
            precision: Precision mode
            base_sram_gb: Base SRAM at FP16

        Returns:
            Effective SRAM usage (GB)
        """
        config = PRECISION_MODES[precision]
        return base_sram_gb * config.memory_multiplier

    def calculate_tokens_per_sram_cycle(
        self,
        precision: PrecisionMode,
        base_tps: float,
        base_sram_gb: float
    ) -> float:
        """
        Calculate tokens per SRAM-cycle efficiency metric.

        This is the key optimization target.

        Args:
            precision: Precision mode
            base_tps: Base TPS at FP16
            base_sram_gb: Base SRAM at FP16

        Returns:
            Tokens per SRAM-cycle
        """
        effective_tps = self.calculate_effective_throughput(precision, base_tps)
        effective_sram = self.calculate_memory_reduction(precision, base_sram_gb)

        # Tokens per SRAM-cycle = TPS / SRAM
        return effective_tps / effective_sram if effective_sram > 0 else 0.0

    def optimize_queue_allocation(
        self,
        queue_swarm_bids: List[Tuple[str, float, float]],  # (id, tps, bid_density)
        available_sram: float
    ) -> Dict[str, PrecisionMode]:
        """
        Optimize queue allocation with dynamic quantization.

        Allocates swarms to precision modes to maximize total tokens processed.

        Args:
            queue_swarm_bids: List of (swarm_id, tps, bid_density)
            available_sram: Available SRAM (GB)

        Returns:
            Dict mapping swarm_id to precision mode
        """
        # Sort by bid density (highest first)
        sorted_bids = sorted(queue_swarm_bids, key=lambda x: x[2], reverse=True)

        # Calculate queue pressure
        queue_tps = sum(bid[1] for bid in sorted_bids)
        queue_pressure = min(1.0, queue_tps / self.base_capacity_tps)

        # Allocate swarms
        allocation = {}
        used_sram = 0.0
        processed_tps = 0.0

        for swarm_id, tps, bid_density in sorted_bids:
            if used_sram >= available_sram:
                continue

            # Select precision based on bid density and queue pressure
            precision = self.select_precision_for_swarm(bid_density, queue_pressure)

            # Calculate effective SRAM usage
            config = PRECISION_MODES[precision]
            effective_sram = tps / 10000.0 * config.memory_multiplier  # Approximate

            # Check capacity
            if used_sram + effective_sram <= available_sram:
                allocation[swarm_id] = precision
                used_sram += effective_sram
                processed_tps += self.calculate_effective_throughput(precision, tps)

        # Track history
        self.precision_history.append((datetime.utcnow(), self.active_precision_mode))
        self.throughput_history.append(processed_tps)

        return allocation

    def get_effective_capacity(
        self,
        queue_pressure: float = 0.0
    ) -> float:
        """
        Get effective capacity at current queue pressure.

        As queue pressure increases, effective capacity expands
        through precision lowering.

        Args:
            queue_pressure: Queue pressure (0.0-1.0)

        Returns:
            Effective TPS capacity
        """
        if queue_pressure < 0.5:
            # Normal: base capacity
            return self.base_capacity_tps * 1.0
        elif queue_pressure < 0.8:
            # High pressure: enable INT8 (2x throughput)
            return self.base_capacity_tps * 2.0
        else:
            # Critical: enable INT4 (4x throughput)
            return self.base_capacity_tps * 4.0

    def get_summary(self) -> Dict:
        """
        Get summary of DPQ performance.

        Returns:
            Dict with DPQ metrics
        """
        if not self.throughput_history:
            return {
                "base_capacity_tps": self.base_capacity_tps,
                "current_precision": self.current_precision.value,
                "avg_throughput": 0.0,
                "max_throughput": 0.0,
            }

        avg_throughput = np.mean(self.throughput_history)
        max_throughput = np.max(self.throughput_history)

        return {
            "base_capacity_tps": self.base_capacity_tps,
            "current_precision": self.current_precision.value,
            "avg_throughput": avg_throughput,
            "max_throughput": max_throughput,
            "throughput_expansion_ratio": max_throughput / self.base_capacity_tps,
            "precision_switches": len(self.precision_history),
        }


class InferenceEconomics:
    """
    Core economics model for Fixed-Cost Decision Factory.

    Based on:
    - $14.52B total 3-year investment
    - $1.55B non-energy OPEX
    - Zero marginal energy cost
    - Asymptotic cost floor: $0.0044/1M tokens
    """

    # Constants
    TOTAL_INVESTMENT_3YR = 14_520_000_000.0  # $14.52B
    NON_ENERGY_OPEX_3YR = 1_550_000_000.0  # $1.55B
    TOTAL_COST_3YR = 16_070_000_000.0  # $16.07B
    ANNUAL_FIXED_COST = 5_356_666_667.0  # $5.36B/year

    # Asymptotic cost floor
    COST_FLOOR_PER_MILLION_TOKENS = 0.0044  # $0.0044 per 1M tokens

    # Hardware constraints
    HARDWARE_THROUGHPUT_WALL = 43_480_000.0  # 43.48M TPS
    MAX_SRAM_GB = 22_000.0  # 22 TB

    def __init__(
        self,
        utilization_target: float = 0.85
    ):
        """
        Initialize inference economics.

        Args:
            utilization_target: Target utilization rate (0.0-1.0)
        """
        self.utilization_target = utilization_target

        # Calculate annual output at target utilization
        self.annual_token_output = (
            self.HARDWARE_THROUGHPUT_WALL *
            60 * 60 * 24 * 365 *
            self.utilization_target
        )

    def calculate_packing_efficiency(
        self,
        utilized_tps: float,
        utilized_sram_gb: float
    ) -> float:
        """
        Calculate packing efficiency.

        Measures how well the facility packs swarms into fixed capacity.

        Args:
            utilized_tps: Utilized TPS
            utilized_sram_gb: Utilized SRAM (GB)

        Returns:
            Packing efficiency (0.0-1.0)
        """
        tps_efficiency = utilized_tps / self.HARDWARE_THROUGHPUT_WALL
        sram_efficiency = utilized_sram_gb / self.MAX_SRAM_GB

        # Harmonic mean (penalizes imbalance)
        packing_efficiency = 2 / ((1/tps_efficiency) + (1/sram_efficiency))

        return min(1.0, packing_efficiency)

    def calculate_inference_density(
        self,
        auction_revenue: float,
        utilized_tps: float,
        utilized_sram_gb: float
    ) -> float:
        """
        Calculate inference density (revenue per unit resource).

        Key metric for Fixed-Cost Decision Factory.

        Args:
            auction_revenue: Total auction revenue ($)
            utilized_tps: Utilized TPS
            utilized_sram_gb: Utilized SRAM (GB)

        Returns:
            Inference density ($ per TPS-SRAM)
        """
        # Resource intensity
        resource_intensity = utilized_tps * utilized_sram_gb

        # Inference density
        if resource_intensity > 0:
            inference_density = auction_revenue / resource_intensity
        else:
            inference_density = 0.0

        return inference_density

    def calculate_scarcity_premium(
        self,
        auction_price: float,
        demand_multiplier: float = 1.0
    ) -> float:
        """
        Calculate scarcity premium.

        Premium = auction_price - cost_floor, amplified by demand.

        Args:
            auction_price: Auction clearing price ($/1M tokens)
            demand_multiplier: Demand pressure multiplier

        Returns:
            Scarcity premium ($/1M tokens)
        """
        if auction_price <= self.COST_FLOOR_PER_MILLION_TOKENS:
            # At or below floor: infinite scarcity
            return float('inf')

        base_spread = auction_price - self.COST_FLOOR_PER_MILLION_TOKENS

        # Amplify by demand
        scarcity_premium = base_spread * demand_multiplier

        return max(0.0, scarcity_premium)

    def calculate_profit_potential(
        self,
        auction_price: float,
        clearing_volume_million_tokens: float,
        packing_efficiency: float = 0.85
    ) -> float:
        """
        Calculate profit potential.

        Profit = (auction_price - cost_floor) * volume * packing_efficiency

        Args:
            auction_price: Auction clearing price ($/1M tokens)
            clearing_volume_million_tokens: Volume cleared (million tokens)
            packing_efficiency: Packing efficiency factor

        Returns:
            Profit potential ($)
        """
        spread = auction_price - self.COST_FLOOR_PER_MILLION_TOKENS

        if spread <= 0:
            return 0.0

        profit = spread * clearing_volume_million_tokens * packing_efficiency

        return profit

    def calculate_break_even_volume(
        self,
        auction_price: float
    ) -> float:
        """
        Calculate break-even volume.

        Volume needed to cover annual fixed costs at given price.

        Args:
            auction_price: Auction clearing price ($/1M tokens)

        Returns:
            Required volume (million tokens/year)
        """
        spread = auction_price - self.COST_FLOOR_PER_MILLION_TOKENS

        if spread <= 0:
            return float('inf')

        break_even_volume = self.ANNUAL_FIXED_COST / spread

        return break_even_volume

    def calculate_jevons_demand(
        self,
        auction_price: float,
        base_demand: float = 1000.0,
        elasticity: float = 2.0
    ) -> float:
        """
        Calculate demand using Jevons Paradox model.

        As price → cost_floor, demand → ∞

        Args:
            auction_price: Auction clearing price
            base_demand: Base demand at market price
            elasticity: Price elasticity

        Returns:
            Demand quantity (infinite if price = cost_floor)
        """
        if auction_price <= self.COST_FLOOR_PER_MILLION_TOKENS:
            return float('inf')

        price_ratio = auction_price / self.COST_FLOOR_PER_MILLION_TOKENS
        demand = base_demand * (price_ratio ** -elasticity)

        return demand

    def calculate_equilibrium_price(
        self,
        supply_capacity: float,
        base_demand: float = 1000.0,
        elasticity: float = 2.0
    ) -> float:
        """
        Calculate equilibrium price.

        Solves for price where demand = supply_capacity.

        Args:
            supply_capacity: Available supply (million tokens)
            base_demand: Base demand
            elasticity: Price elasticity

        Returns:
            Equilibrium price ($/1M tokens)
        """
        # D = D0 * (P/P_floor)^(-elasticity)
        # S = D
        # P = P_floor * (S/D0)^(-1/elasticity)

        if supply_capacity <= 0:
            return float('inf')

        price_ratio = (supply_capacity / base_demand) ** (-1.0 / elasticity)
        equilibrium_price = self.COST_FLOOR_PER_MILLION_TOKENS * price_ratio

        return equilibrium_price

    def get_summary(self) -> Dict:
        """
        Get summary of inference economics.

        Returns:
            Dict with economic metrics
        """
        return {
            "total_investment_3yr_usd": self.TOTAL_INVESTMENT_3YR,
            "annual_fixed_cost_usd": self.ANNUAL_FIXED_COST,
            "cost_floor_per_million_tokens": self.COST_FLOOR_PER_MILLION_TOKENS,
            "hardware_throughput_wall_tps": self.HARDWARE_THROUGHPUT_WALL,
            "max_sram_gb": self.MAX_SRAM_GB,
            "annual_token_output": self.annual_token_output,
            "utilization_target": self.utilization_target,
            "energy_cost_per_mwh": 0.0,  # Zero marginal energy cost
        }


@dataclass
class PackingResult:
    """
    Result of packing optimization.
    """
    timestamp: datetime
    auction_price: float
    utilized_tps: float
    utilized_sram_gb: float
    packing_efficiency: float
    inference_density: float
    scarcity_premium: float
    profit_potential: float
    swarms_processed: int
    precision_mode: PrecisionMode

    def to_dict(self) -> Dict:
        """Convert to dictionary representation."""
        return {
            "timestamp": self.timestamp.isoformat(),
            "auction_price": self.auction_price,
            "utilized_tps": self.utilized_tps,
            "utilized_sram_gb": self.utilized_sram_gb,
            "packing_efficiency": self.packing_efficiency,
            "inference_density": self.inference_density,
            "scarcity_premium": self.scarcity_premium,
            "profit_potential": self.profit_potential,
            "swarms_processed": self.swarms_processed,
            "precision_mode": self.precision_mode.value,
        }
