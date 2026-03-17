"""
Silicon Tetris Simulator

Core multi-dimensional bin packing logic for packing agent swarms
into fixed hardware constraints.

Dimensions:
1. Compute Intensity: Tokens per second (TPS)
2. Memory Depth: Context window (SRAM) footprint
3. Temporal Urgency: Real-time vs batch processing
4. Bid Density: Dollar value of priority slot
"""

from dataclasses import dataclass, field
from typing import List, Optional, Dict, Tuple
from enum import Enum
import json
from datetime import datetime

from .cerebras_cluster import CerebrasCluster


class UrgencyLevel(Enum):
    """Temporal urgency classification for agent swarms."""
    REALTIME = "realtime"       # < 10ms latency requirement
    CRITICAL = "critical"       # < 100ms latency requirement
    STANDARD = "standard"       # < 1s latency requirement
    BATCH = "batch"             # No strict latency requirement


@dataclass
class AgentSwarm:
    """
    Represents a multi-dimensional agent swarm block to pack.

    Four dimensions:
    - Compute Intensity (TPS): Tokens per second required
    - Memory Depth (SRAM): Context window footprint in GB
    - Temporal Urgency: Latency requirement category
    - Bid Density: Dollar value per TPS unit
    """
    agent_id: str
    tps: float                     # Compute intensity
    sram_gb: float                 # Memory depth
    urgency: UrgencyLevel          # Temporal urgency
    bid_density: float             # $ per TPS
    duration_seconds: float        # Expected job duration

    @property
    def total_value(self) -> float:
        """Total bid value = bid_density * tps * duration."""
        return self.bid_density * self.tps * self.duration_seconds

    @property
    def urgency_score(self) -> int:
        """
        Convert urgency to numeric score (higher = more urgent).
        Used for priority sorting.
        """
        urgency_map = {
            UrgencyLevel.BATCH: 0,
            UrgencyLevel.STANDARD: 1,
            UrgencyLevel.CRITICAL: 2,
            UrgencyLevel.REALTIME: 3,
        }
        return urgency_map[self.urgency]

    def to_dict(self) -> dict:
        """Convert to dictionary representation."""
        return {
            "agent_id": self.agent_id,
            "tps": self.tps,
            "sram_gb": self.sram_gb,
            "urgency": self.urgency.value,
            "bid_density": self.bid_density,
            "duration_seconds": self.duration_seconds,
            "total_value": self.total_value,
            "urgency_score": self.urgency_score,
        }


@dataclass
class PackingResult:
    """
    Result of a packing operation.
    """
    success: bool
    placed_agents: List[AgentSwarm]
    rejected_agents: List[AgentSwarm]
    total_value: float
    utilization_tps: float
    utilization_sram: float
    timestamp: str

    def to_dict(self) -> dict:
        """Convert to dictionary representation."""
        return {
            "success": self.success,
            "placed_count": len(self.placed_agents),
            "rejected_count": len(self.rejected_agents),
            "placed_agents": [a.to_dict() for a in self.placed_agents],
            "rejected_agents": [a.to_dict() for a in self.rejected_agents],
            "total_value": self.total_value,
            "utilization_tps": self.utilization_tps,
            "utilization_sram": self.utilization_sram,
            "timestamp": self.timestamp,
        }


class TetrisSimulator:
    """
    Multi-dimensional bin packing simulator.

    Packs agent swarms into a Cerebras cluster using various
    heuristics and optimization strategies.
    """

    def __init__(self, cluster: CerebrasCluster):
        """
        Initialize simulator with cluster instance.

        Args:
            cluster: CerebrasCluster instance to pack into
        """
        self.cluster = cluster
        self.packing_history: List[PackingResult] = []

    def sort_agents(
        self,
        agents: List[AgentSwarm],
        strategy: str = "value_urgency"
    ) -> List[AgentSwarm]:
        """
        Sort agents by a given strategy.

        Strategies:
        - "value": Sort by total value (highest first)
        - "urgency": Sort by urgency score (highest first)
        - "value_urgency": Combined value * urgency score
        - "density": Sort by bid density (highest first)
        - "tps": Sort by TPS requirement (smallest first)
        - "sram": Sort by SRAM requirement (smallest first)

        Args:
            agents: List of AgentSwarm to sort
            strategy: Sorting strategy name

        Returns:
            Sorted list of agents
        """
        if strategy == "value":
            return sorted(agents, key=lambda a: a.total_value, reverse=True)

        elif strategy == "urgency":
            return sorted(agents, key=lambda a: a.urgency_score, reverse=True)

        elif strategy == "value_urgency":
            return sorted(
                agents,
                key=lambda a: a.total_value * (a.urgency_score + 1),
                reverse=True
            )

        elif strategy == "density":
            return sorted(agents, key=lambda a: a.bid_density, reverse=True)

        elif strategy == "tps":
            return sorted(agents, key=lambda a: a.tps)

        elif strategy == "sram":
            return sorted(agents, key=lambda a: a.sram_gb)

        else:
            raise ValueError(f"Unknown sorting strategy: {strategy}")

    def pack(
        self,
        agents: List[AgentSwarm],
        strategy: str = "value_urgency"
    ) -> PackingResult:
        """
        Attempt to pack agents into the cluster.

        Args:
            agents: List of AgentSwarm to pack
            strategy: Sorting strategy for agent order

        Returns:
            PackingResult with placed/rejected agents
        """
        # Reset cluster state
        self.cluster.reset()

        # Sort agents by strategy
        sorted_agents = self.sort_agents(agents, strategy)

        # Pack agents
        placed = []
        rejected = []

        for agent in sorted_agents:
            wafer_id = self.cluster.allocate_agent(
                agent_id=agent.agent_id,
                tps=agent.tps,
                sram_gb=agent.sram_gb,
                urgent=(agent.urgency in [UrgencyLevel.REALTIME, UrgencyLevel.CRITICAL])
            )

            if wafer_id:
                placed.append(agent)
            else:
                rejected.append(agent)

        # Calculate metrics
        total_value = sum(a.total_value for a in placed)
        utilization_tps = self.cluster.tps_utilization
        utilization_sram = 1.0 - (self.cluster.available_sram_gb / self.cluster.total_sram_gb)

        result = PackingResult(
            success=len(placed) > 0,
            placed_agents=placed,
            rejected_agents=rejected,
            total_value=total_value,
            utilization_tps=utilization_tps,
            utilization_sram=utilization_sram,
            timestamp=datetime.utcnow().isoformat(),
        )

        self.packing_history.append(result)
        return result

    def simulate_batch(
        self,
        batch_config: Dict,
        iterations: int = 100
    ) -> Dict[str, List[PackingResult]]:
        """
        Run multiple simulation iterations with varied parameters.

        Args:
            batch_config: Configuration dict with agent generation parameters
            iterations: Number of simulation runs

        Returns:
            Dictionary mapping strategies to result lists
        """
        strategies = ["value", "urgency", "value_urgency", "density", "tps", "sram"]
        results = {s: [] for s in strategies}

        for i in range(iterations):
            # Generate agents (placeholder - to be implemented in Phase 2)
            agents = self._generate_agents(batch_config)

            # Test each strategy
            for strategy in strategies:
                result = self.pack(agents, strategy)
                results[strategy].append(result)

        return results

    def _generate_agents(self, config: Dict) -> List[AgentSwarm]:
        """
        Placeholder: Generate agent swarms from config.

        This method will be implemented in Phase 2 when we have
        the Agent Cloud Demand Engine.

        Args:
            config: Agent generation parameters

        Returns:
            List of AgentSwarm instances
        """
        # Placeholder implementation
        return []

    def get_summary(self) -> Dict:
        """
        Get summary statistics from packing history.

        Returns:
            Dictionary with performance metrics by strategy
        """
        summary = {}

        # Group results by strategy (strategy not currently tracked, but will be)
        # For now, return basic history summary
        if self.packing_history:
            summary["total_runs"] = len(self.packing_history)
            summary["avg_utilization_tps"] = sum(
                r.utilization_tps for r in self.packing_history
            ) / len(self.packing_history)
            summary["avg_utilization_sram"] = sum(
                r.utilization_sram for r in self.packing_history
            ) / len(self.packing_history)
            summary["avg_total_value"] = sum(
                r.total_value for r in self.packing_history
            ) / len(self.packing_history)

        return summary
