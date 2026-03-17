"""
Stochastic Demand Engine

Replaces deterministic Jevons Paradox model with a Poisson arrival process
for incoming bid requests. The RL auctioneer can now train against observable
queue signals rather than a theoretical demand curve.
"""

import math
import random
from dataclasses import dataclass
from typing import List, Dict, Optional
from enum import Enum


class UrgencyClass(Enum):
    """Urgency classification for incoming bids."""
    REALTIME = "realtime"
    CRITICAL = "critical"
    STANDARD = "standard"
    BATCH = "batch"


@dataclass
class Bid:
    """Represents an incoming bid request."""
    arrival_time: float  # Seconds from simulation start
    requested_tps: float  # Tokens per second requested
    bid_density: float  # Willingness-to-pay in $ per TPS
    urgency_class: UrgencyClass
    sram_gb: float  # Context window footprint in GB (derived from requested_tps)


class StochasticDemandEngine:
    """
    Generates incoming bid arrivals as a Poisson process.

    The engine models demand through stochastic arrival patterns rather than
    a deterministic price-demand curve, enabling RL auctioneer training
    against observable queue signals.
    """

    # Constants - Updated for 100M TPS peak facility throughput
    PEAK_FACILITY_TPS = 100_000_000.0  # 100M TPS peak (model-dependent)
    TPS_TO_SRAM_RATIO = 0.002  # 1M TPS = 2000 GB SRAM context window

    def __init__(
        self,
        base_arrival_rate: float,  # Bids per second
        tps_per_request_mean: float,
        tps_per_request_std: float,
        bid_density_mean: float,
        bid_density_std: float,
        urgency_distribution: Dict[str, float],
        random_seed: Optional[int] = None
    ):
        """
        Initialize stochastic demand engine.

        Args:
            base_arrival_rate: Average number of bids arriving per second
            tps_per_request_mean: Mean TPS per request (log-normal distribution)
            tps_per_request_std: Std dev of TPS per request (log-normal distribution)
            bid_density_mean: Mean willingness-to-pay in $/TPS (log-normal distribution)
            bid_density_std: Std dev of willingness-to-pay (log-normal distribution)
            urgency_distribution: Dict mapping urgency class names to probability weights
            random_seed: Optional seed for reproducibility
        """
        self.base_arrival_rate = base_arrival_rate
        self.tps_per_request_mean = tps_per_request_mean
        self.tps_per_request_std = tps_per_request_std
        self.bid_density_mean = bid_density_mean
        self.bid_density_std = bid_density_std
        self.urgency_distribution = urgency_distribution

        if random_seed is not None:
            random.seed(random_seed)

    def _poisson_random(self, lam: float) -> int:
        """
        Generate a Poisson-distributed random number.

        Uses inverse transform sampling method for lambda values < 50.
        """
        if lam <= 0:
            return 0

        # For large lambda, use normal approximation
        if lam > 50:
            # Use normal approximation: N(mu, sigma) where mu=sigma^2
            mean = lam
            std_dev = math.sqrt(lam)
            return max(0, int(random.gauss(mean, std_dev)))

        # For smaller lambda, use Knuth's algorithm
        # Knuth's Poisson generator algorithm
        L = math.exp(-lam)
        p = 1.0
        k = 0

        while True:
            k += 1
            p *= lam / k
            if p < 1.0e-10:
                break
            r = random.random()
            if r < p:
                return k

        return k

    def _sample_log_normal(self, mean: float, std: float) -> float:
        """Sample from a log-normal distribution."""
        if std <= 0:
            return mean
        # Generate log-normal: exp(mu + sigma * N(0,1))
        mu = math.log(mean)
        sigma = math.log(1 + std / mean)
        return math.exp(mu + sigma * random.gauss(0, 1))

    def _sample_urgency(self) -> UrgencyClass:
        """Sample urgency class based on distribution weights."""
        classes = list(self.urgency_distribution.keys())
        weights = list(self.urgency_distribution.values())
        return random.choices(classes, weights=weights, k=1)[0]

    def _derive_sram_gb(self, requested_tps: float) -> float:
        """Derive SRAM requirement from TPS request."""
        # Use ratio to convert TPS to SRAM GB context window
        # Higher TPS requests typically need more SRAM for context
        return requested_tps * self.TPS_TO_SRAM_RATIO / 1_000_000.0

    def generate_arrivals(self, duration_seconds: float) -> List[Bid]:
        """
        Generate a list of bid arrivals over a given duration.

        Uses Poisson process for arrival timing with log-normal
        distributions for request characteristics.

        Args:
            duration_seconds: Length of simulation window in seconds

        Returns:
            List of Bid objects ordered by arrival time
        """
        arrivals = []

        # Number of arrivals follows Poisson distribution
        expected_arrivals = self.base_arrival_rate * duration_seconds
        num_arrivals = self._poisson_random(expected_arrivals)

        for i in range(num_arrivals):
            # Arrival time follows uniform distribution within Poisson interval
            # This is a reasonable approximation for simulation purposes
            arrival_time = (i / num_arrivals) * duration_seconds if num_arrivals > 0 else 0

            # Sample request characteristics from log-normal distributions
            requested_tps = self._sample_log_normal(
                self.tps_per_request_mean,
                self.tps_per_request_std
            )
            # Ensure minimum 1 TPS
            requested_tps = max(1.0, requested_tps)

            bid_density = self._sample_log_normal(
                self.bid_density_mean,
                self.bid_density_std
            )
            # Ensure minimum positive bid density ($0.01/1M tokens = 0.00000001)
            bid_density = max(0.00000001, bid_density)

            urgency_class = self._sample_urgency()

            # Derive SRAM requirement
            sram_gb = self._derive_sram_gb(requested_tps)

            arrivals.append(Bid(
                arrival_time=arrival_time,
                requested_tps=requested_tps,
                bid_density=bid_density,
                urgency_class=urgency_class,
                sram_gb=sram_gb
            ))

        # Sort by arrival time
        arrivals.sort(key=lambda b: b.arrival_time)
        return arrivals

    @classmethod
    def low_demand(cls, random_seed: Optional[int] = None) -> 'StochasticDemandEngine':
        """
        Create an engine configured for low demand scenario.

        Produces ~60M TPS aggregate demand over 60 seconds (~0.6x capacity).
        Queue pressure below capacity, weak pricing power.
        """
        if random_seed is not None:
            random.seed(random_seed)

        # Target: 60M TPS over 60 seconds = 1M TPS/sec
        # With 50K TPS per request average: 1M / 50K = 20 bids/second
        # bid_density is in $/TPS, so 0.0000003/TPS = $0.30/1M tokens
        return cls(
            base_arrival_rate=20.0,  # 20 bids/second
            tps_per_request_mean=50_000.0,
            tps_per_request_std=30_000.0,
            bid_density_mean=0.0000002,  # ~$0.20/1M tokens mean
            bid_density_std=0.0000001,   # High variance for realistic WTP distribution
            urgency_distribution={
                UrgencyClass.REALTIME.value: 0.15,
                UrgencyClass.CRITICAL.value: 0.25,
                UrgencyClass.STANDARD.value: 0.45,
                UrgencyClass.BATCH.value: 0.15,
            }
        )

    @classmethod
    def moderate_demand(cls, random_seed: Optional[int] = None) -> 'StochasticDemandEngine':
        """
        Create an engine configured for moderate demand scenario.

        Produces ~110M TPS aggregate demand over 60 seconds (~1.1x capacity).
        Slightly over capacity, moderate pricing power.
        """
        if random_seed is not None:
            random.seed(random_seed)

        # Target: 110M TPS over 60 seconds = 1.83M TPS/sec
        # With 50K TPS per request average: 1.83M / 50K = 37 bids/second
        return cls(
            base_arrival_rate=37.0,  # 37 bids/second
            tps_per_request_mean=50_000.0,
            tps_per_request_std=30_000.0,
            bid_density_mean=0.0000003,  # ~$0.30/1M tokens mean
            bid_density_std=0.00000015,  # Moderate variance
            urgency_distribution={
                UrgencyClass.REALTIME.value: 0.15,
                UrgencyClass.CRITICAL.value: 0.25,
                UrgencyClass.STANDARD.value: 0.45,
                UrgencyClass.BATCH.value: 0.15,
            }
        )

    @classmethod
    def saturated_demand(cls, random_seed: Optional[int] = None) -> 'StochasticDemandEngine':
        """
        Create an engine configured for saturated demand scenario.

        Produces ~300M TPS aggregate demand over 60 seconds (~3.0x capacity).
        Heavily oversubscribed, maximum pricing power.
        """
        if random_seed is not None:
            random.seed(random_seed)

        # Target: 300M TPS over 60 seconds = 5M TPS/sec
        # With 50K TPS per request average: 5M / 50K = 100 bids/second
        return cls(
            base_arrival_rate=100.0,  # 100 bids/second
            tps_per_request_mean=50_000.0,
            tps_per_request_std=30_000.0,
            bid_density_mean=0.0000005,  # ~$0.50/1M tokens mean (higher due to scarcity competition)
            bid_density_std=0.0000002,   # High variance with urgency premium
            urgency_distribution={
                UrgencyClass.REALTIME.value: 0.15,
                UrgencyClass.CRITICAL.value: 0.25,
                UrgencyClass.STANDARD.value: 0.45,
                UrgencyClass.BATCH.value: 0.15,
            }
        )


class QueueSnapshot:
    """
    Analyzes queue state from a list of arrivals against hardware constraints.

    Provides observable signals that an RL auctioneer could use:
    - Total requested TPS (aggregate demand)
    - Queue pressure (ratio of requested to capacity)
    - Bid density histogram (10 bins from 0 to max)
    - Urgency class distribution
    - Clearing price estimate
    """

    def __init__(self, arrivals: List[Bid], hardware_wall_tps: float = 100_000_000.0):
        """
        Initialize queue snapshot.

        Args:
            arrivals: List of Bid objects to analyze
            hardware_wall_tps: Fixed hardware capacity (default 100M TPS)
        """
        self.arrivals = arrivals
        self.hardware_wall_tps = hardware_wall_tps

    def analyze(self) -> Dict[str, any]:
        """
        Compute queue statistics from arrival data.

        Returns:
            Dictionary with queue metrics
        """
        if not self.arrivals:
            return {
                'total_requested_tps': 0.0,
                'queue_pressure': 0.0,
                'bid_density_histogram': {},
                'urgency_class_counts': {},
                'clearing_price_estimate': 0.0,
                'num_bids': 0,
            }

        # Compute aggregate requested TPS
        total_requested_tps = sum(b.requested_tps for b in self.arrivals)

        # Compute queue pressure
        queue_pressure = total_requested_tps / self.hardware_wall_tps

        # Compute bid density histogram (10 bins)
        bid_densities = [b.bid_density for b in self.arrivals]
        max_density = max(bid_densities) if bid_densities else 0.01
        bins = [i * max_density / 10 for i in range(11)]
        bid_density_histogram = {}

        for i in range(len(bins) - 1):
            count = sum(1 for d in bid_densities if bins[i] <= d < bins[i+1])
            bid_density_histogram[f"{bins[i]:.4f}-{bins[i+1]:.4f}"] = count

        # Count bids in top bin
        bid_density_histogram[f"{bins[-1]:.4f}-inf"] = sum(1 for d in bid_densities if d >= bins[-1])

        # Compute urgency class counts
        urgency_class_counts = {}
        for urgency in UrgencyClass:
            count = sum(1 for b in self.arrivals if b.urgency_class == urgency)
            urgency_class_counts[urgency.value] = count

        # Compute clearing price estimate
        # Sort bids by bid density (willingness-to-pay)
        sorted_bids = sorted(self.arrivals, key=lambda b: b.bid_density, reverse=True)

        # Find price where cumulative requested TPS reaches capacity
        cumulative_tps = 0.0
        clearing_price_estimate = 0.0

        for bid in sorted_bids:
            cumulative_tps += bid.requested_tps
            if cumulative_tps >= self.hardware_wall_tps:
                clearing_price_estimate = bid.bid_density
                break
        else:
            clearing_price_estimate = sorted_bids[-1].bid_density if sorted_bids else 0.005

        return {
            'total_requested_tps': total_requested_tps,
            'queue_pressure': queue_pressure,
            'bid_density_histogram': bid_density_histogram,
            'urgency_class_counts': urgency_class_counts,
            'clearing_price_estimate': clearing_price_estimate,
            'num_bids': len(self.arrivals),
        }


# Preset scenario factories
def low_demand_scenario(random_seed: Optional[int] = None) -> StochasticDemandEngine:
    """Factory for low demand scenario (~60M TPS, ~0.6x capacity)."""
    return StochasticDemandEngine.low_demand(random_seed)

def moderate_demand_scenario(random_seed: Optional[int] = None) -> StochasticDemandEngine:
    """Factory for moderate demand scenario (~110M TPS, ~1.1x capacity)."""
    return StochasticDemandEngine.moderate_demand(random_seed)

def saturated_demand_scenario(random_seed: Optional[int] = None) -> StochasticDemandEngine:
    """Factory for saturated demand scenario (~300M TPS, ~3.0x capacity)."""
    return StochasticDemandEngine.saturated_demand(random_seed)
