"""
Phase 1: Silicon Tetris Simulator

Core bin packing logic for packing multi-dimensional agent swarms
into fixed hardware constraints.
"""

from .tetris_simulator import TetrisSimulator
from .cerebras_cluster import CerebrasCluster
from .grid_arbitrage import SPPGridArbitrage

__all__ = [
    "TetrisSimulator",
    "CerebrasCluster",
    "SPPGridArbitrage",
]
