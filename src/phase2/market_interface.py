"""
Market Interface

Bidding mechanisms and auction logic for resource allocation.
This module will integrate with the RL Auctioneer for optimal pricing.
"""

from dataclasses import dataclass, field
from typing import List, Optional, Dict
from datetime import datetime
from enum import Enum

from ..phase1.tetris_simulator import AgentSwarm, UrgencyLevel


class BidStatus(Enum):
    """Status of a bid in the auction."""
    PENDING = "pending"
    ACCEPTED = "accepted"
    REJECTED = "rejected"
    QUEUED = "queued"


@dataclass
class Bid:
    """
    Represents a bid for compute resources.
    """
    bid_id: str
    agent_swarm: AgentSwarm
    timestamp: datetime
    status: BidStatus = BidStatus.PENDING
    clearing_price: Optional[float] = None
    queue_position: Optional[int] = None

    @property
    def bid_amount(self) -> float:
        """Total bid value."""
        return self.agent_swarm.total_value


@dataclass
class AuctionResult:
    """
    Result of an auction round.
    """
    auction_id: str
    timestamp: datetime
    total_bids: int
    accepted_bids: List[Bid]
    rejected_bids: List[Bid]
    queued_bids: List[Bid]
    total_revenue: float
    clearing_price: float
    cluster_utilization_tps: float
    cluster_utilization_sram: float


class MarketInterface:
    """
    Manages bidding and auctioning for resource allocation.

    Acts as the interface between agent demand and the
    silicon tetris simulator, coordinating pricing decisions.
    """

    def __init__(self):
        """Initialize market interface."""
        self.auction_counter = 0
        self.bid_counter = 0
        self.pending_bids: List[Bid] = []
        self.bid_history: List[Bid] = []
        self.auction_history: List[AuctionResult] = []

    def submit_bid(self, agent_swarm: AgentSwarm) -> Bid:
        """
        Submit a bid for compute resources.

        Args:
            agent_swarm: AgentSwarm requesting resources

        Returns:
            Bid instance with bid_id assigned
        """
        self.bid_counter += 1
        bid_id = f"BID-{self.bid_counter:06d}"

        bid = Bid(
            bid_id=bid_id,
            agent_swarm=agent_swarm,
            timestamp=datetime.utcnow(),
        )

        self.pending_bids.append(bid)
        self.bid_history.append(bid)

        return bid

    def submit_bids(self, swarms: List[AgentSwarm]) -> List[Bid]:
        """
        Submit multiple bids.

        Args:
            swarms: List of AgentSwarm instances

        Returns:
            List of Bid instances
        """
        bids = [self.submit_bid(swarm) for swarm in swarms]
        return bids

    def run_auction(
        self,
        available_tps: float,
        available_sram_gb: float,
        pricing_strategy: str = "uniform"
    ) -> AuctionResult:
        """
        Run an auction round.

        Placeholder: Implements simple auction logic.
        In production, this will integrate with the RL Auctioneer.

        Args:
            available_tps: Available TPS capacity
            available_sram_gb: Available SRAM capacity
            pricing_strategy: Pricing strategy name

        Returns:
            AuctionResult with allocation decisions
        """
        self.auction_counter += 1
        auction_id = f"AUC-{self.auction_counter:06d}"

        # Sort pending bids by bid density (value per TPS)
        sorted_bids = sorted(
            self.pending_bids,
            key=lambda b: b.agent_swarm.bid_density,
            reverse=True
        )

        accepted = []
        rejected = []
        queued = []

        used_tps = 0.0
        used_sram = 0.0

        # Simple first-price auction
        for bid in sorted_bids:
            swarm = bid.agent_swarm

            if (used_tps + swarm.tps <= available_tps and
                used_sram + swarm.sram_gb <= available_sram_gb):
                # Bid accepted
                bid.status = BidStatus.ACCEPTED
                bid.clearing_price = swarm.bid_density
                accepted.append(bid)
                used_tps += swarm.tps
                used_sram += swarm.sram_gb
            else:
                # Check if it can be queued (for urgent requests)
                if swarm.urgency in [UrgencyLevel.REALTIME, UrgencyLevel.CRITICAL]:
                    bid.status = BidStatus.QUEUED
                    bid.queue_position = len(queued) + 1
                    queued.append(bid)
                else:
                    bid.status = BidStatus.REJECTED
                    rejected.append(bid)

        # Calculate auction metrics
        total_revenue = sum(b.agent_swarm.total_value for b in accepted)
        clearing_price = (
            min(b.agent_swarm.bid_density for b in accepted)
            if accepted else 0.0
        )

        result = AuctionResult(
            auction_id=auction_id,
            timestamp=datetime.utcnow(),
            total_bids=len(sorted_bids),
            accepted_bids=accepted,
            rejected_bids=rejected,
            queued_bids=queued,
            total_revenue=total_revenue,
            clearing_price=clearing_price,
            cluster_utilization_tps=used_tps / available_tps if available_tps > 0 else 0.0,
            cluster_utilization_sram=used_sram / available_sram_gb if available_sram_gb > 0 else 0.0,
        )

        self.auction_history.append(result)

        # Clear pending bids
        self.pending_bids = []

        return result

    def get_bid_status(self, bid_id: str) -> Optional[Bid]:
        """
        Get the status of a specific bid.

        Args:
            bid_id: Bid identifier

        Returns:
            Bid instance if found, None otherwise
        """
        for bid in self.bid_history:
            if bid.bid_id == bid_id:
                return bid
        return None

    def get_market_summary(self) -> Dict:
        """
        Get summary of market activity.

        Returns:
            Dict with market statistics
        """
        if not self.auction_history:
            return {
                "total_auctions": 0,
                "total_bids": 0,
                "total_revenue": 0.0,
            }

        total_bids = sum(a.total_bids for a in self.auction_history)
        total_revenue = sum(a.total_revenue for a in self.auction_history)

        return {
            "total_auctions": len(self.auction_history),
            "total_bids": total_bids,
            "accepted_bids": sum(len(a.accepted_bids) for a in self.auction_history),
            "rejected_bids": sum(len(a.rejected_bids) for a in self.auction_history),
            "queued_bids": sum(len(a.queued_bids) for a in self.auction_history),
            "total_revenue": total_revenue,
            "avg_revenue_per_auction": total_revenue / len(self.auction_history),
            "avg_utilization_tps": sum(
                a.cluster_utilization_tps for a in self.auction_history
            ) / len(self.auction_history),
            "avg_utilization_sram": sum(
                a.cluster_utilization_sram for a in self.auction_history
            ) / len(self.auction_history),
        }

    def reset(self) -> None:
        """Reset market state."""
        self.pending_bids = []
        self.auction_counter = 0
        self.bid_counter = 0
