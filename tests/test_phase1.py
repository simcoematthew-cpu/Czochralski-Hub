"""
Unit tests for Phase 1: Silicon Tetris Simulator
"""

import pytest
from datetime import datetime

from src.phase1.cerebras_cluster import CerebrasCluster, WaferEngine
from src.phase1.tetris_simulator import TetrisSimulator, AgentSwarm, UrgencyLevel
from src.phase1.grid_arbitrage import SPPGridArbitrage, SolarGeneration, StorageSystem, SPPPricePoint, SPPMarketType


class TestWaferEngine:
    """Test WaferEngine functionality."""

    def test_initialization(self):
        """Test wafer engine initialization."""
        wafer = WaferEngine(engine_id="TEST-001")
        assert wafer.engine_id == "TEST-001"
        assert wafer.available_tps == 400000.0
        assert wafer.available_sram_gb == 44.0

    def test_allocate_success(self):
        """Test successful resource allocation."""
        wafer = WaferEngine(engine_id="TEST-001")
        success = wafer.allocate(tps=100000.0, sram_gb=10.0)
        assert success is True
        assert wafer.available_tps == 300000.0
        assert wafer.available_sram_gb == 34.0

    def test_allocate_failure(self):
        """Test failed resource allocation (insufficient capacity)."""
        wafer = WaferEngine(engine_id="TEST-001")
        success = wafer.allocate(tps=500000.0, sram_gb=50.0)
        assert success is False
        assert wafer.available_tps == 400000.0
        assert wafer.available_sram_gb == 44.0

    def test_release_resources(self):
        """Test resource release."""
        wafer = WaferEngine(engine_id="TEST-001")
        wafer.allocate(tps=100000.0, sram_gb=10.0)
        wafer.release(tps=50000.0, sram_gb=5.0)
        assert wafer.available_tps == 350000.0
        assert wafer.available_sram_gb == 39.0


class TestCerebrasCluster:
    """Test CerebrasCluster functionality."""

    def test_initialization(self):
        """Test cluster initialization."""
        cluster = CerebrasCluster()
        assert cluster.name == "Chihuahuan Hub"
        assert cluster.wafer_count == 500
        assert cluster.total_power_mw == 100.0
        assert len(cluster.wafers) == 500

    def test_capacity_metrics(self):
        """Test capacity calculations."""
        cluster = CerebrasCluster()
        assert cluster.total_tps == 200000000.0
        assert cluster.total_sram_gb == 22000.0

    def test_allocate_agent(self):
        """Test agent allocation to cluster."""
        cluster = CerebrasCluster()
        wafer_id = cluster.allocate_agent(
            agent_id="AGENT-001",
            tps=100000.0,
            sram_gb=10.0,
            urgent=True
        )
        assert wafer_id is not None
        assert wafer_id.startswith("WAE-")
        assert cluster.available_tps < cluster.total_tps

    def test_release_agent(self):
        """Test agent release from cluster."""
        cluster = CerebrasCluster()
        wafer_id = cluster.allocate_agent(
            agent_id="AGENT-001",
            tps=100000.0,
            sram_gb=10.0
        )
        tps_before = cluster.available_tps
        success = cluster.release_agent("AGENT-001")
        assert success is True
        assert cluster.available_tps > tps_before

    def test_cluster_status(self):
        """Test cluster status reporting."""
        cluster = CerebrasCluster()
        status = cluster.get_status()
        assert "name" in status
        assert "total_tps" in status
        assert "available_tps" in status
        assert "tps_utilization" in status


class TestAgentSwarm:
    """Test AgentSwarm functionality."""

    def test_initialization(self):
        """Test agent swarm initialization."""
        swarm = AgentSwarm(
            agent_id="AGENT-001",
            tps=100000.0,
            sram_gb=10.0,
            urgency=UrgencyLevel.STANDARD,
            bid_density=0.005,
            duration_seconds=3600
        )
        assert swarm.agent_id == "AGENT-001"
        assert swarm.total_value == 1800.0  # 100k * 0.005 * 3600
        assert swarm.urgency_score == 1

    def test_urgency_scores(self):
        """Test urgency score mapping."""
        swarm_realtime = AgentSwarm(
            agent_id="AGENT-001",
            tps=100000.0,
            sram_gb=10.0,
            urgency=UrgencyLevel.REALTIME,
            bid_density=0.005,
            duration_seconds=3600
        )
        swarm_batch = AgentSwarm(
            agent_id="AGENT-002",
            tps=100000.0,
            sram_gb=10.0,
            urgency=UrgencyLevel.BATCH,
            bid_density=0.005,
            duration_seconds=3600
        )
        assert swarm_realtime.urgency_score == 3
        assert swarm_batch.urgency_score == 0


class TestTetrisSimulator:
    """Test TetrisSimulator functionality."""

    def test_initialization(self):
        """Test simulator initialization."""
        cluster = CerebrasCluster()
        sim = TetrisSimulator(cluster)
        assert sim.cluster is cluster

    def test_sort_agents(self):
        """Test agent sorting strategies."""
        cluster = CerebrasCluster()
        sim = TetrisSimulator(cluster)

        swarms = [
            AgentSwarm("A", 100000, 10, UrgencyLevel.STANDARD, 0.005, 100),
            AgentSwarm("B", 200000, 20, UrgencyLevel.REALTIME, 0.01, 100),
            AgentSwarm("C", 50000, 5, UrgencyLevel.BATCH, 0.002, 100),
        ]

        # Test value sorting
        sorted_value = sim.sort_agents(swarms, strategy="value")
        assert sorted_value[0].agent_id == "B"  # Highest value

        # Test TPS sorting
        sorted_tps = sim.sort_agents(swarms, strategy="tps")
        assert sorted_tps[0].agent_id == "C"  # Lowest TPS

    def test_pack_basic(self):
        """Test basic packing operation."""
        cluster = CerebrasCluster()
        sim = TetrisSimulator(cluster)

        swarms = [
            AgentSwarm("A", 100000, 10, UrgencyLevel.STANDARD, 0.005, 3600),
            AgentSwarm("B", 100000, 10, UrgencyLevel.STANDARD, 0.005, 3600),
        ]

        result = sim.pack(swarms, strategy="value")
        assert result.success is True
        assert len(result.placed_agents) == 2
        assert len(result.rejected_agents) == 0

    def test_pack_overload(self):
        """Test packing with overloaded demand."""
        cluster = CerebrasCluster()
        sim = TetrisSimulator(cluster)

        # Create way too much demand
        swarms = [
            AgentSwarm(f"AGENT-{i}", 1000000, 20, UrgencyLevel.STANDARD, 0.005, 3600)
            for i in range(1000)
        ]

        result = sim.pack(swarms, strategy="tps")
        assert len(result.placed_agents) < 1000
        assert len(result.rejected_agents) > 0


class TestSPPGridArbitrage:
    """Test SPP Grid Arbitrage functionality."""

    def test_initialization(self):
        """Test arbitrage engine initialization."""
        solar = SolarGeneration(name="Solar Array", capacity_mw=500.0)
        storage = StorageSystem(name="Storage", capacity_mwh=1600.0)
        arbitrage = SPPGridArbitrage(solar, storage)
        assert arbitrage.solar is solar
        assert arbitrage.storage is storage

    def test_price_point(self):
        """Test SPP price point creation."""
        price = SPPPricePoint(
            timestamp=datetime.utcnow(),
            market_type=SPPMarketType.REAL_TIME,
            lmp_per_mwh=25.0,
            node_id="TEST-NODE"
        )
        assert price.lmp_per_mwh == 25.0
        assert price.energy_component == 25.0

    def test_storage_operations(self):
        """Test storage charge/discharge operations."""
        storage = StorageSystem(name="Storage", capacity_mwh=100.0)

        # Test charge
        charged = storage.charge(mw=50.0, duration_hours=1.0)
        assert charged == 50.0
        assert storage.current_charge_mwh == 50.0

        # Test discharge
        discharged = storage.discharge(mw=50.0, duration_hours=1.0)
        assert discharged < 50.0  # Efficiency loss
        assert storage.current_charge_mwh < 50.0

    def test_get_status(self):
        """Test arbitrage status reporting."""
        solar = SolarGeneration(name="Solar Array", capacity_mw=500.0)
        storage = StorageSystem(name="Storage", capacity_mwh=1600.0)
        arbitrage = SPPGridArbitrage(solar, storage)

        status = arbitrage.get_status()
        assert "solar_capacity_mw" in status
        assert "storage_capacity_mwh" in status
        assert "compute_power_mw" in status


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
