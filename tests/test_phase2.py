"""
Unit tests for Phase 2: Agent Cloud Demand Engine
"""

import pytest
from datetime import datetime

from src.phase2.demand_engine import (
    DemandEngine,
    AgentProfile,
    AgentType,
    AGENT_PROFILES
)
from src.phase2.market_interface import (
    MarketInterface,
    Bid,
    BidStatus,
    AuctionResult
)
from src.phase2.auctioneer import (
    Auctioneer,
    State,
    Action,
    Reward,
    ActionType
)


class TestAgentProfile:
    """Test AgentProfile functionality."""

    def test_initialization(self):
        """Test agent profile initialization."""
        profile = AgentProfile(
            type=AgentType.CHATBOT,
            name="Test Chatbot",
            tps_range=(10000, 100000),
            sram_gb_range=(5, 15),
            urgency_distribution={},
            bid_density_range=(0.001, 0.01),
            duration_range=(10, 100)
        )
        assert profile.type == AgentType.CHATBOT

    def test_generate_swarm(self):
        """Test swarm generation from profile."""
        profile = AGENT_PROFILES[AgentType.CHATBOT]
        swarm = profile.generate_swarm("TEST-001")

        assert swarm.agent_id == "TEST-001"
        assert 10000 <= swarm.tps <= 100000
        assert 5 <= swarm.sram_gb <= 15


class TestDemandEngine:
    """Test DemandEngine functionality."""

    def test_initialization(self):
        """Test demand engine initialization."""
        engine = DemandEngine(seed=42)
        assert engine.agent_counter == 0
        assert len(engine.active_swarms) == 0

    def test_generate_swarm(self):
        """Test single swarm generation."""
        engine = DemandEngine(seed=42)
        swarm = engine.generate_swarm()

        assert swarm.agent_id is not None
        assert swarm.tps > 0
        assert swarm.sram_gb > 0
        assert len(engine.active_swarms) == 1

    def test_generate_batch(self):
        """Test batch swarm generation."""
        engine = DemandEngine(seed=42)
        swarms = engine.generate_batch(count=10)

        assert len(swarms) == 10
        assert len(engine.active_swarms) == 10

    def test_generate_time_series(self):
        """Test time-series demand generation."""
        engine = DemandEngine(seed=42)
        time_series = engine.generate_time_series(duration_hours=24, interval_minutes=60)

        assert len(time_series) == 24
        assert all(isinstance(ts, datetime) for ts in time_series.keys())

    def test_get_statistics(self):
        """Test statistics calculation."""
        engine = DemandEngine(seed=42)
        engine.generate_batch(count=10)

        stats = engine.get_statistics()
        assert stats["total_swarms"] == 10
        assert "total_tps" in stats
        assert "total_sram_gb" in stats
        assert "avg_tps" in stats


class TestMarketInterface:
    """Test MarketInterface functionality."""

    def test_initialization(self):
        """Test market interface initialization."""
        market = MarketInterface()
        assert market.auction_counter == 0
        assert market.bid_counter == 0
        assert len(market.pending_bids) == 0

    def test_submit_bid(self):
        """Test single bid submission."""
        from src.phase1.tetris_simulator import AgentSwarm, UrgencyLevel

        market = MarketInterface()
        swarm = AgentSwarm(
            "AGENT-001",
            tps=100000,
            sram_gb=10,
            urgency=UrgencyLevel.STANDARD,
            bid_density=0.005,
            duration_seconds=3600
        )

        bid = market.submit_bid(swarm)

        assert bid.bid_id.startswith("BID-")
        assert bid.status == BidStatus.PENDING
        assert len(market.pending_bids) == 1

    def test_submit_bids(self):
        """Test multiple bid submission."""
        from src.phase1.tetris_simulator import AgentSwarm, UrgencyLevel

        market = MarketInterface()
        swarms = [
            AgentSwarm(
                f"AGENT-{i}",
                tps=100000,
                sram_gb=10,
                urgency=UrgencyLevel.STANDARD,
                bid_density=0.005,
                duration_seconds=3600
            )
            for i in range(5)
        ]

        bids = market.submit_bids(swarms)

        assert len(bids) == 5
        assert len(market.pending_bids) == 5

    def test_run_auction(self):
        """Test auction execution."""
        from src.phase1.tetris_simulator import AgentSwarm, UrgencyLevel

        market = MarketInterface()
        swarms = [
            AgentSwarm(
                f"AGENT-{i}",
                tps=100000,
                sram_gb=10,
                urgency=UrgencyLevel.STANDARD,
                bid_density=0.005,
                duration_seconds=3600
            )
            for i in range(3)
        ]

        market.submit_bids(swarms)
        result = market.run_auction(
            available_tps=500000.0,
            available_sram_gb=50.0
        )

        assert isinstance(result, AuctionResult)
        assert result.total_bids == 3
        assert len(result.accepted_bids) > 0
        assert result.total_revenue >= 0
        assert len(market.pending_bids) == 0

    def test_get_market_summary(self):
        """Test market summary calculation."""
        market = MarketInterface()
        summary = market.get_statistics()

        assert summary["total_auctions"] == 0
        assert "total_bids" in summary
        assert "total_revenue" in summary


class TestAuctioneer:
    """Test Auctioneer functionality."""

    def test_initialization(self):
        """Test auctioneer initialization."""
        auctioneer = Auctioneer(
            learning_rate=0.001,
            discount_factor=0.95,
            exploration_rate=0.1
        )
        assert auctioneer.learning_rate == 0.001
        assert auctioneer.discount_factor == 0.95
        assert auctioneer.exploration_rate == 0.1

    def test_state_creation(self):
        """Test state creation and vector conversion."""
        state = State(
            timestamp=datetime.utcnow(),
            cluster_utilization_tps=0.75,
            cluster_utilization_sram=0.80,
            pending_bid_count=15,
            avg_bid_density=0.01,
            urgency_distribution={"standard": 10, "batch": 5},
            queue_length=3,
            historical_revenue=[1000, 1200, 1100],
            energy_price=25.0
        )

        vector = state.to_vector()
        assert len(vector) > 0
        assert all(0 <= x <= 1 for x in vector)  # Normalized

    def test_action_creation(self):
        """Test action creation and vector conversion."""
        action = Action(
            action_type=ActionType.ADJUST_CLEARING_PRICE,
            parameters={
                "price_adjustment": 0.05,
                "urgency_weight": 1.5,
                "queue_threshold": 15.0
            },
            timestamp=datetime.utcnow()
        )

        assert action.action_type == ActionType.ADJUST_CLEARING_PRICE
        assert len(action.to_vector()) > 0

    def test_reward_calculation(self):
        """Test reward calculation."""
        reward = Reward.calculate(
            revenue=5000.0,
            utilization_tps=0.85,
            utilization_sram=0.90,
            queue_length=5,
            energy_price=15.0
        )

        assert reward.revenue > 0
        assert reward.utilization_bonus > 0
        assert reward.queue_penalty < 0
        assert reward.total == (reward.revenue + reward.utilization_bonus +
                                reward.queue_penalty + reward.energy_efficiency)

    def test_select_action(self):
        """Test action selection."""
        auctioneer = Auctioneer(exploration_rate=0.5)

        state = State(
            timestamp=datetime.utcnow(),
            cluster_utilization_tps=0.75,
            cluster_utilization_sram=0.80,
            pending_bid_count=15,
            avg_bid_density=0.01,
            urgency_distribution={"standard": 10, "batch": 5},
            queue_length=3,
            historical_revenue=[1000, 1200, 1100],
            energy_price=25.0
        )

        action = auctioneer.select_action(state)

        assert isinstance(action, Action)
        assert action.action_type in ActionType

    def test_training_summary(self):
        """Test training summary."""
        auctioneer = Auctioneer()
        summary = auctioneer.get_training_summary()

        assert summary["total_episodes"] == 0
        assert "avg_reward" in summary


class TestIntegration:
    """Integration tests for Phase 2 components."""

    def test_demand_to_market_flow(self):
        """Test flow from demand generation to market bidding."""
        from src.phase1.tetris_simulator import UrgencyLevel

        # Generate demand
        engine = DemandEngine(seed=42)
        swarms = engine.generate_batch(count=5)

        # Submit to market
        market = MarketInterface()
        bids = market.submit_bids(swarms)

        assert len(bids) == 5
        assert all(b.status == BidStatus.PENDING for b in bids)

    def test_full_auction_pipeline(self):
        """Test complete auction pipeline."""
        from src.phase1.tetris_simulator import UrgencyLevel

        # Generate demand
        engine = DemandEngine(seed=42)
        swarms = engine.generate_batch(count=10)

        # Submit bids
        market = MarketInterface()
        market.submit_bids(swarms)

        # Run auction
        result = market.run_auction(
            available_tps=1000000.0,
            available_sram_gb=100.0
        )

        # Verify results
        assert result.total_bids == 10
        assert result.total_revenue > 0
        assert 0 <= result.cluster_utilization_tps <= 1.0


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
