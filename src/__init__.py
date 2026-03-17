"""
Chihuahuan Agent-Hub: Multi-Dimensional Bin Packing for Wafer-Scale AI

This package provides modular components for simulating and optimizing
resource allocation in a 100 MW Cerebras CS-3 inference facility.
"""

__version__ = "0.1.0"

from src.phase1 import TetrisSimulator, CerebrasCluster
from src.phase2 import DemandEngine, Auctioneer

__all__ = [
    "TetrisSimulator",
    "CerebrasCluster",
    "DemandEngine",
    "Auctioneer",
]
