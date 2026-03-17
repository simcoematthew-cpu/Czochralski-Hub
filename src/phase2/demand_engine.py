"""
Agent Cloud Demand Engine

Generates multi-agent demand profiles for the inference facility.
Simulates various agent types with different computational requirements
and economic characteristics.
"""

from dataclasses import dataclass, field
from typing import List, Dict, Optional
from datetime import datetime, timedelta
import random
from enum import Enum

from ..phase1.tetris_simulator import AgentSwarm, UrgencyLevel


class AgentType(Enum):
    """Classification of agent swarm types."""
    RESEARCH_LLM = "research_llm"          # Large context, compute-intensive
    CHATBOT = "chatbot"                    # Low context, bursty
    CODEGEN = "codegen"                    # Medium context, steady
    EMBEDDING = "embedding"                # Low context, high throughput
    MULTIMODAL = "multimodal"              # High context, medium compute
    FINE_TUNING = "fine_tuning"            # Batch, very compute-intensive
    RAG_PIPELINE = "rag_pipeline"          # Medium context, latency-sensitive


@dataclass
class AgentProfile:
    """
    Defines characteristics for an agent type.
    """
    type: AgentType
    name: str
    tps_range: tuple              # Min/max TPS
    sram_gb_range: tuple          # Min/max SRAM GB
    urgency_distribution: Dict[UrgencyLevel, float]  # Probability distribution
    bid_density_range: tuple      # Min/max $ per TPS
    duration_range: tuple         # Min/max duration seconds

    def generate_swarm(self, agent_id: str) -> AgentSwarm:
        """
        Generate an AgentSwarm from this profile.

        Args:
            agent_id: Unique identifier

        Returns:
            AgentSwarm instance with randomized parameters
        """
        tps = random.uniform(*self.tps_range)
        sram_gb = random.uniform(*self.sram_gb_range)
        urgency = random.choices(
            list(self.urgency_distribution.keys()),
            weights=list(self.urgency_distribution.values())
        )[0]
        bid_density = random.uniform(*self.bid_density_range)
        duration = random.uniform(*self.duration_range)

        return AgentSwarm(
            agent_id=agent_id,
            tps=tps,
            sram_gb=sram_gb,
            urgency=urgency,
            bid_density=bid_density,
            duration_seconds=duration,
        )


# Predefined agent profiles (configurable)
AGENT_PROFILES = {
    AgentType.RESEARCH_LLM: AgentProfile(
        type=AgentType.RESEARCH_LLM,
        name="Research LLM",
        tps_range=(100000, 500000),
        sram_gb_range=(20, 40),
        urgency_distribution={
            UrgencyLevel.REALTIME: 0.0,
            UrgencyLevel.CRITICAL: 0.1,
            UrgencyLevel.STANDARD: 0.6,
            UrgencyLevel.BATCH: 0.3,
        },
        bid_density_range=(0.001, 0.005),
        duration_range=(60, 3600),
    ),
    AgentType.CHATBOT: AgentProfile(
        type=AgentType.CHATBOT,
        name="Chatbot Service",
        tps_range=(10000, 100000),
        sram_gb_range=(5, 15),
        urgency_distribution={
            UrgencyLevel.REALTIME: 0.3,
            UrgencyLevel.CRITICAL: 0.4,
            UrgencyLevel.STANDARD: 0.3,
            UrgencyLevel.BATCH: 0.0,
        },
        bid_density_range=(0.002, 0.01),
        duration_range=(5, 300),
    ),
    AgentType.CODEGEN: AgentProfile(
        type=AgentType.CODEGEN,
        name="Code Generation",
        tps_range=(50000, 200000),
        sram_gb_range=(10, 25),
        urgency_distribution={
            UrgencyLevel.REALTIME: 0.1,
            UrgencyLevel.CRITICAL: 0.2,
            UrgencyLevel.STANDARD: 0.6,
            UrgencyLevel.BATCH: 0.1,
        },
        bid_density_range=(0.003, 0.015),
        duration_range=(30, 1800),
    ),
    AgentType.EMBEDDING: AgentProfile(
        type=AgentType.EMBEDDING,
        name="Embedding Service",
        tps_range=(200000, 800000),
        sram_gb_range=(2, 8),
        urgency_distribution={
            UrgencyLevel.REALTIME: 0.0,
            UrgencyLevel.CRITICAL: 0.1,
            UrgencyLevel.STANDARD: 0.4,
            UrgencyLevel.BATCH: 0.5,
        },
        bid_density_range=(0.0005, 0.002),
        duration_range=(60, 7200),
    ),
    AgentType.MULTIMODAL: AgentProfile(
        type=AgentType.MULTIMODAL,
        name="Multimodal Processing",
        tps_range=(80000, 300000),
        sram_gb_range=(25, 42),
        urgency_distribution={
            UrgencyLevel.REALTIME: 0.0,
            UrgencyLevel.CRITICAL: 0.3,
            UrgencyLevel.STANDARD: 0.5,
            UrgencyLevel.BATCH: 0.2,
        },
        bid_density_range=(0.002, 0.008),
        duration_range=(60, 1800),
    ),
    AgentType.FINE_TUNING: AgentProfile(
        type=AgentType.FINE_TUNING,
        name="Fine-Tuning Job",
        tps_range=(300000, 1000000),
        sram_gb_range=(30, 44),
        urgency_distribution={
            UrgencyLevel.REALTIME: 0.0,
            UrgencyLevel.CRITICAL: 0.0,
            UrgencyLevel.STANDARD: 0.1,
            UrgencyLevel.BATCH: 0.9,
        },
        bid_density_range=(0.001, 0.004),
        duration_range=(3600, 28800),  # 1-8 hours
    ),
    AgentType.RAG_PIPELINE: AgentProfile(
        type=AgentType.RAG_PIPELINE,
        name="RAG Pipeline",
        tps_range=(30000, 150000),
        sram_gb_range=(15, 30),
        urgency_distribution={
            UrgencyLevel.REALTIME: 0.2,
            UrgencyLevel.CRITICAL: 0.5,
            UrgencyLevel.STANDARD: 0.3,
            UrgencyLevel.BATCH: 0.0,
        },
        bid_density_range=(0.004, 0.02),
        duration_range=(10, 600),
    ),
}


class DemandEngine:
    """
    Generates and manages multi-agent demand profiles.

    Simulates realistic demand patterns for inference workloads
    with different agent types and temporal patterns.
    """

    def __init__(self, seed: Optional[int] = None):
        """
        Initialize demand engine.

        Args:
            seed: Random seed for reproducibility
        """
        if seed is not None:
            random.seed(seed)

        self.agent_counter = 0
        self.profiles = AGENT_PROFILES.copy()
        self.active_swarms: List[AgentSwarm] = []

    def generate_swarm(
        self,
        agent_type: Optional[AgentType] = None
    ) -> AgentSwarm:
        """
        Generate a single agent swarm.

        Args:
            agent_type: Specific agent type, or None for random

        Returns:
            AgentSwarm instance
        """
        if agent_type is None:
            agent_type = random.choice(list(self.profiles.keys()))

        profile = self.profiles[agent_type]
        self.agent_counter += 1
        agent_id = f"{agent_type.value}-{self.agent_counter:06d}"

        swarm = profile.generate_swarm(agent_id)
        self.active_swarms.append(swarm)
        return swarm

    def generate_batch(
        self,
        count: int,
        agent_type: Optional[AgentType] = None
    ) -> List[AgentSwarm]:
        """
        Generate a batch of agent swarms.

        Args:
            count: Number of swarms to generate
            agent_type: Specific agent type, or None for mixed

        Returns:
            List of AgentSwarm instances
        """
        swarms = []

        for _ in range(count):
            if agent_type is None:
                swarm_type = None
            else:
                swarm_type = agent_type

            swarm = self.generate_swarm(swarm_type)
            swarms.append(swarm)

        return swarms

    def generate_time_series(
        self,
        duration_hours: int,
        interval_minutes: int = 15,
        base_rate_per_hour: float = 50.0
    ) -> Dict[datetime, List[AgentSwarm]]:
        """
        Generate time-series demand.

        Simulates realistic demand patterns with:
        - Diurnal cycles (higher during business hours)
        - Weekly patterns (lower on weekends)
        - Random noise

        Args:
            duration_hours: Duration of simulation
            interval_minutes: Time interval between demand batches
            base_rate_per_hour: Base number of swarms per hour

        Returns:
            Dict mapping timestamps to swarm lists
        """
        start_time = datetime.utcnow()
        time_series = {}
        current_time = start_time

        interval_hours = interval_minutes / 60.0
        steps = int(duration_hours / interval_hours)

        for step in range(steps):
            # Calculate demand multiplier based on time
            hour = current_time.hour
            weekday = current_time.weekday()

            # Diurnal: higher during 8AM-8PM
            if 8 <= hour <= 20:
                diurnal_multiplier = 1.0
            else:
                diurnal_multiplier = 0.3

            # Weekly: lower on weekends
            if weekday >= 5:  # Saturday/Sunday
                weekly_multiplier = 0.5
            else:
                weekly_multiplier = 1.0

            # Add some randomness
            random_multiplier = random.uniform(0.7, 1.3)

            # Calculate expected number of swarms
            expected_swarms = (
                base_rate_per_hour * interval_hours *
                diurnal_multiplier * weekly_multiplier * random_multiplier
            )

            # Generate swarms for this interval
            swarm_count = int(expected_swarms)
            if random.random() < (expected_swarms - swarm_count):
                swarm_count += 1

            if swarm_count > 0:
                swarms = self.generate_batch(swarm_count)
                time_series[current_time] = swarms
            else:
                time_series[current_time] = []

            current_time += timedelta(minutes=interval_minutes)

        return time_series

    def get_statistics(self) -> Dict:
        """
        Get statistics on generated swarms.

        Returns:
            Dict with aggregate statistics
        """
        if not self.active_swarms:
            return {"total_swarms": 0}

        tps_values = [s.tps for s in self.active_swarms]
        sram_values = [s.sram_gb for s in self.active_swarms]
        value_values = [s.total_value for s in self.active_swarms]

        urgency_counts = {}
        for swarm in self.active_swarms:
            urgency = swarm.urgency.value
            urgency_counts[urgency] = urgency_counts.get(urgency, 0) + 1

        return {
            "total_swarms": len(self.active_swarms),
            "total_tps": sum(tps_values),
            "total_sram_gb": sum(sram_values),
            "total_value": sum(value_values),
            "avg_tps": sum(tps_values) / len(tps_values),
            "avg_sram_gb": sum(sram_values) / len(sram_values),
            "avg_value": sum(value_values) / len(value_values),
            "urgency_distribution": urgency_counts,
        }

    def reset(self) -> None:
        """Reset engine state (clear all swarms)."""
        self.active_swarms = []
        self.agent_counter = 0
