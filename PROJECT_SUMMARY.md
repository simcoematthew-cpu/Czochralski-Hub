# Czochralski Hub: Project Summary

## Project Overview

The Czochralski Hub is an economic model of a 500-system Cerebras CS-3 inference facility located in Eastern New Mexico. The project models a model-agnostic MoE-optimized inference infrastructure using wafer-scale silicon with amortized solar+BESS for zero marginal energy cost. The facility uses an RL-driven auctioneer to pack stochastic demand into fixed hardware capacity through 4D bin packing (TPS, SRAM, Urgency, Bid Density).

## Corrected Economics

| Metric | Value |
|--------|-------|
| Hardware | 500 CS-3 systems × $2.5M = $1.25B |
| Facility Power | 11.5 MW (500 × 23 kW) |
| Solar | 41 MW nameplate ($51M) |
| BESS | 92 MWh ($28M) |
| Construction | $300M |
| Total CapEx | $1.63B |
| Annual OPEX | $75M |
| Annual Fixed Cost | $401M/year (5-year amortization) |
| Peak Throughput | 100M TPS (model-dependent) |
| Effective Throughput | 80M TPS (at 80% utilization) |
| Cost Floor | $0.16 per 1M tokens |
| Clearing Price | $0.30 per 1M tokens |
| Annual Revenue | $757M |
| Annual Profit | $356M |
| Net Margin | 47% |
| Payback Period | 4.6 years |

## Four-Phase Architecture

### Phase 1: Silicon Tetris Simulator

Multi-dimensional bin packing with fixed hardware constraints. Validates packing efficiency and identifies bottlenecks.

**Dimensions:**
1. Compute Intensity (TPS): Throughput requirement
2. Memory Depth (SRAM GB): Context window footprint
3. Temporal Urgency: 4-level classification (realtime, critical, standard, batch)
4. Bid Density ($/TPS): Economic value per unit of compute

**Algorithm:**
- Objective Function: Maximize Σ(Value_Density_i × Allocation_i)
- Constraint 1 (TPS): Σ(Allocation_i × TPS_i) ≤ 80M
- Constraint 2 (SRAM): Σ(Allocation_i × SRAM_i) ≤ 22,000 GB
- Priority Queue: Urgent requests bypass standard queue
- Packing Efficiency: Harmonic mean of TPS and SRAM utilization

### Phase 2: Agent Cloud Demand Engine

Generates multi-agent demand profiles using a stochastic Poisson arrival process. The RL auctioneer can train against observable queue signals (queue pressure, bid density distributions) rather than a theoretical demand curve.

**Stochastic Demand Features:**
- Poisson arrival process for realistic request timing
- Log-normal distributions for TPS per request and bid density
- 4-level urgency classification (realtime, critical, standard, batch)
- QueueSnapshot analysis for clearing price estimation

**RL Auctioneer (DQN — Implemented):**
- State: 8-dimensional (queue pressure, mean bid, bid volatility, bid count, high-value fraction, time progress, cumulative utilization, revenue rate)
- Action: 32 discrete (8 price levels × 4 precision modes)
- Architecture: 8 → 64 → 64 → 32 feedforward network, numpy-only, experience replay, target network
- Result: +8.2% revenue improvement over static baseline ($39,840/hr vs $36,806/hr)

### Phase 3: Swarm Scaling Economics

Models superlinear value creation through wafer-scale co-location.

**Models:**
- Superlinear Synergy (n^1.2): 1000x swarm provides 251.2x value of 10x swarm
- Co-location Premium: 40% (modeled, requires customer validation)
- MoE Optimization: Wafer-scale eliminates all-to-all communication bottleneck

**Key Finding:** Co-location premium is constant at 40% for all swarm sizes, but utility scales superlinearly. A 1000x swarm provides 251.2x the economic value of a 10x swarm despite only 100x resources.

### Phase 4: Financial Analysis

Implements Fixed-Cost Decision Factory model with Dynamic Priority Quantization (DPQ).

**DPQ Precision Modes:**
- FP16: 1.0x throughput, 0% accuracy loss
- FP8: 1.5x throughput, 2% accuracy loss
- INT8: 2.0x throughput, 5% accuracy loss
- INT4: 4.0x throughput, 15% accuracy loss

**Key Finding:** DPQ creates up to 300% additional throughput by dynamically lowering precision during congestion. This effectively "expands" the effective hardware wall from 80M to 320M TPS during peak demand.

**Structural Cost Leadership:** Amortized energy vs grid-dependent providers (not a monopoly — any facility with amortized renewables achieves similar advantage).

## Competitive Positioning

- **Model-Agnostic:** Runs open-weight MoE models (GLM-5, DeepSeek, Llama 4)
- **Cerebras Structural Advantage:** WSE-3 eliminates MoE all-to-all communication bottleneck
- **Zero Marginal Energy:** Structural cost leadership vs grid-dependent providers (requires amortized renewables)
- **Sub-Millisecond Co-location:** Enables agent swarm coordination at the speed of light on-chip

## Development Status

**Completed:**
- Phases 1-4 implementation
- Stochastic demand model with Poisson arrival process
- Sensitivity analysis for payback and profit
- Corrected economics (investment, power, cost floor, pricing)
- Three demand scenarios (low/moderate/saturated)
- RL auctioneer (DQN) with +8.2% revenue improvement over static baseline
- Per-workload DPQ accuracy modeling (Simulation 9)

**Pending:**
- Co-location premium validation against customer WTP
- Model calibration narrative documentation

## Key Files

- `constants.py` — Facility constants and validation
- `simulations.py` — All simulation functions
- `report_generator.py` — Markdown report generation
- `generate_report.py` — Report generation orchestrator
- `run_full_simulation.py` — Full simulation suite with visualizations
- `rl_auctioneer.py` — DQN auctioneer training and evaluation (imports from constants.py and simulations.py)
- `src/phase1/` — Bin packing and cluster model
- `src/phase2/stochastic_demand.py` — Poisson arrival demand engine
- `src/phase3/swarm_scaling_economics.py` — Swarm synergy and co-location
- `src/phase4/financial_analysis.py` — DPQ and inference economics
