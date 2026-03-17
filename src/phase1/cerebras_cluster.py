"""
Cerebras Cluster Model

Represents a 100 MW CS-3 Wafer-Scale Engine cluster with hardware
constraints and capacity tracking.
"""

from dataclasses import dataclass, field
from typing import List, Optional
from datetime import datetime
import json


@dataclass
class WaferEngine:
    """
    Represents a single Cerebras CS-3 Wafer-Scale Engine.
    """
    engine_id: str
    max_tps: float = 400000.0  # 400k TPS per wafer
    sram_capacity_gb: float = 44.0  # 44 GB SRAM per wafer
    power_mw: float = 0.2  # 200 kW per wafer
    available_tps: float = 400000.0
    available_sram_gb: float = 44.0

    def allocate(self, tps: float, sram_gb: float) -> bool:
        """
        Attempt to allocate resources on this wafer.

        Args:
            tps: Compute intensity (tokens per second)
            sram_gb: Memory depth (SRAM footprint in GB)

        Returns:
            True if allocation successful, False otherwise
        """
        if self.available_tps >= tps and self.available_sram_gb >= sram_gb:
            self.available_tps -= tps
            self.available_sram_gb -= sram_gb
            return True
        return False

    def release(self, tps: float, sram_gb: float) -> None:
        """
        Release allocated resources back to this wafer.

        Args:
            tps: Compute intensity to release
            sram_gb: Memory depth to release
        """
        self.available_tps = min(self.max_tps, self.available_tps + tps)
        self.available_sram_gb = min(self.sram_capacity_gb, self.available_sram_gb + sram_gb)

    def utilization(self) -> float:
        """Return TPS utilization as percentage (0.0-1.0)."""
        return 1.0 - (self.available_tps / self.max_tps)


@dataclass
class CerebrasCluster:
    """
    Represents a 100 MW CS-3 cluster (500 wafers).

    Hardware Constraints:
    - Total Power: 100 MW
    - Total Throughput: 200 million TPS
    - Total SRAM: 22,000 GB (22 TB)
    - Wafer Count: 500
    """
    name: str = "Chihuahuan Hub"
    total_power_mw: float = 100.0
    wafer_count: int = 500
    total_sram_tb: float = 22.0
    location: str = "Eastern New Mexico"

    wafers: List[WaferEngine] = field(default_factory=list)
    allocations: List[dict] = field(default_factory=list)

    def __post_init__(self):
        """Initialize wafer engines on cluster creation."""
        self.wafers = [
            WaferEngine(engine_id=f"WAE-{i:03d}")
            for i in range(self.wafer_count)
        ]

    @property
    def total_tps(self) -> float:
        """Total cluster TPS capacity."""
        return self.wafer_count * 400000.0

    @property
    def total_sram_gb(self) -> float:
        """Total cluster SRAM capacity in GB."""
        return self.wafer_count * 44.0

    @property
    def available_tps(self) -> float:
        """Available TPS across all wafers."""
        return sum(w.available_tps for w in self.wafers)

    @property
    def available_sram_gb(self) -> float:
        """Available SRAM across all wafers."""
        return sum(w.available_sram_gb for w in self.wafers)

    @property
    def tps_utilization(self) -> float:
        """Cluster-wide TPS utilization percentage (0.0-1.0)."""
        return 1.0 - (self.available_tps / self.total_tps)

    def allocate_agent(
        self,
        agent_id: str,
        tps: float,
        sram_gb: float,
        urgent: bool = False,
    ) -> Optional[str]:
        """
        Attempt to allocate an agent swarm to a wafer.

        Uses best-fit packing algorithm.

        Args:
            agent_id: Unique identifier for the agent swarm
            tps: Compute intensity required
            sram_gb: Memory depth required
            urgent: Whether this is a real-time urgent allocation

        Returns:
            Wafer ID if allocation successful, None otherwise
        """
        # Sort wafers by available resources (best-fit for urgent, first-fit otherwise)
        sorted_wafers = sorted(
            self.wafers,
            key=lambda w: w.available_tps if urgent else -w.available_tps,
        )

        for wafer in sorted_wafers:
            if wafer.allocate(tps, sram_gb):
                self.allocations.append({
                    "agent_id": agent_id,
                    "wafer_id": wafer.engine_id,
                    "tps": tps,
                    "sram_gb": sram_gb,
                    "urgent": urgent,
                    "timestamp": datetime.utcnow().isoformat(),
                })
                return wafer.engine_id

        return None

    def release_agent(self, agent_id: str) -> bool:
        """
        Release an agent's allocated resources.

        Args:
            agent_id: Agent swarm identifier to release

        Returns:
            True if agent was found and released, False otherwise
        """
        # Find the allocation
        allocation = None
        for i, alloc in enumerate(self.allocations):
            if alloc["agent_id"] == agent_id:
                allocation = self.allocations.pop(i)
                break

        if allocation is None:
            return False

        # Release resources from the wafer
        for wafer in self.wafers:
            if wafer.engine_id == allocation["wafer_id"]:
                wafer.release(allocation["tps"], allocation["sram_gb"])
                return True

        return False

    def get_status(self) -> dict:
        """
        Return comprehensive cluster status.

        Returns:
            Dictionary with cluster metrics and allocations
        """
        return {
            "name": self.name,
            "location": self.location,
            "total_power_mw": self.total_power_mw,
            "wafer_count": self.wafer_count,
            "total_tps": self.total_tps,
            "available_tps": self.available_tps,
            "tps_utilization": self.tps_utilization,
            "total_sram_gb": self.total_sram_gb,
            "available_sram_gb": self.available_sram_gb,
            "active_allocations": len(self.allocations),
            "allocations": self.allocations.copy(),
        }

    def reset(self) -> None:
        """Reset cluster to initial state (clear all allocations)."""
        self.wafers = [
            WaferEngine(engine_id=f"WAE-{i:03d}")
            for i in range(self.wafer_count)
        ]
        self.allocations = []
