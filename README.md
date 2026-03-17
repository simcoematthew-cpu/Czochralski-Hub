# Czochralski Hub
## Asymptotic Auctioning & Multi-Dimensional Bin Packing for Wafer-Scale AI

Simulates an 11.5 MW Vertically Integrated Inference Facility in Eastern New Mexico using 500 Cerebras CS-3 Wafer-Scale Engines. By coupling oversubscribed solar generation (41 MW) and long-duration storage (92 MWh) with wafer-scale silicon, facility achieves a near-zero marginal cost of production.

### Core Challenge

Resource Allocation: Using an RL-driven auction to "pack" demand that greatly exceeds fixed capacity into a 100M tokens-per-second (TPS) peak throughput ceiling (model-dependent).

### Project Structure

```
czochralski-hub/
├── README.md                    # This file
├── FINAL_STRATEGIC_REPORT.md   # Generated strategic value report
├── constants.py                 # Facility constants and validation
├── simulations.py               # All simulation functions
├── report_generator.py          # Markdown report generation
├── generate_report.py           # Report generation orchestrator
├── run_full_simulation.py       # Full simulation suite (Jevons, Swarm, DPQ)
├── rl_auctioneer.py             # DQN auctioneer (trains against stochastic demand)
├── src/
│   ├── __init__.py
│   ├── phase1/                 # Silicon Tetris Simulator
│   │   ├── __init__.py
│   │   ├── tetris_simulator.py # Core bin packing logic
│   │   ├── cerebras_cluster.py # CS-3 hardware constraints
│   │   ├── grid_arbitrage.py   # SPP market placeholders
│   ├── phase2/                 # Agent Cloud Demand Engine
│   │   ├── __init__.py
│   │   ├── stochastic_demand.py # Stochastic demand with Poisson arrival process
│   │   ├── auctioneer.py       # RL auction logic (placeholder)
│   │   └── market_interface.py # Bidding mechanisms
│   ├── phase3/                 # Swarm Scaling Economics
│   │   ├── __init__.py
│   │   └── swarm_scaling_economics.py # Superlinear synergy models
│   ├── phase4/                 # Financial Analysis
│   │   ├── __init__.py
│   │   └── financial_analysis.py      # Fixed-Cost Decision Factory model
├── config/
│   ├── cluster_config.yaml     # Hardware specs
│   └── economic_params.yaml    # NM energy economics
├── exports/
│   ├── jevons_demand.csv      # Jevons simulation results
│   ├── swarm_scaling.csv     # Swarm utility results
│   ├── dpq_results.csv       # DPQ expansion results
│   └── README.txt            # Export documentation
├── tests/
│   ├── test_phase1.py
│   ├── test_phase2.py
│   └── test_phases_3_4.py
```

## Technical Architecture

### Hardware Constraints
- **Cluster**: 500 Cerebras CS-3 systems (11.5 MW total draw)
- **Throughput**: 100M TPS peak (model-dependent, 500 systems × 200K tok/s)
- **Effective Throughput (80% util)**: 80M TPS
- **SRAM Capacity**: 22 TB (44 GB per wafer)
- **Wafer Count**: 500 CS-3 systems

### Power Infrastructure
- **Facility Power Draw**: 11.5 MW (500 × 23 kW)
- **Solar Nameplate**: 41 MW (28% capacity factor NM)
- **BESS**: 92 MWh (8 hours at 11.5 MW)

### Economic Parameters
- **Total CapEx**: $1.63B
- **Annual Fixed Cost**: $401M/year
  - Hardware: $1.25B (500 × $2.5M)
  - Solar: $51M
  - BESS: $28M
  - Construction: $300M
  - Amortization: 5 years
  - Annual OPEX: $75M
- **Cost Floor**: $0.16 per 1M tokens (at 80% utilization, blended model mix)
- **Clearing Price**: $0.30 per 1M tokens (competitive with GPU clouds)
- **Annual Revenue (80% util)**: $757M
- **Annual Profit**: $356M
- **Net Margin**: 47%
- **Payback Period**: 4.6 years

### Phases

### Phase 1: Silicon Tetris Simulator
Core bin packing with fixed hardware constraints. Validates packing efficiency and identifies bottlenecks.

### Phase 2: Agent Cloud Demand Engine
Generates multi-agent demand profiles using a **stochastic Poisson arrival process**. The RL auctioneer can train against observable queue signals (queue pressure, bid density distributions) rather than a theoretical demand curve.

### Phase 3: Swarm Scaling Economics
Models superlinear value creation through wafer-scale co-location:
- **Superlinear Synergy (n^1.2)**: 1000x swarm provides 251.2x value of 10x swarm
- **Co-location Premium**: 40% (modeled, requires customer validation)
- **MoE Optimization**: Wafer-scale eliminates all-to-all communication bottleneck

### Phase 4: Financial Analysis
Implements **Fixed-Cost Decision Factory** model:
- **Dynamic Priority Quantization (DPQ)**:
  - FP16: 1.0x throughput, 0% accuracy loss
  - FP8: 1.5x throughput, 2% accuracy loss
  - INT8: 2.0x throughput, 5% accuracy loss
  - INT4: 4.0x throughput, 15% accuracy loss
- **47% Net Margin at $0.30/1M clearing price**
- **Structural Cost Leadership**: Amortized energy vs grid-dependent providers

## Running Simulations

```bash
# Generate strategic report with sensitivity analysis
python generate_report.py

# Run complete simulation suite
python run_full_simulation.py

# Train RL auctioneer (requires numpy)
python rl_auctioneer.py
```

## Development Status

- [x] Phase 1: Simulator structure and hardware models
- [x] Phase 2: Stochastic demand model (Poisson arrival process) + DQN auctioneer
- [x] Phase 3: Swarm scaling economics
- [x] Phase 4: Financial analysis

## Next Steps

1. **RL Auctioneer Refinement:** Current DQN achieves +8.2% over static baseline. Next: PPO for continuous action space, multi-objective reward for saturated-regime price discovery.
2. **Co-location Validation:** Test 40% premium assumption against customer willingness-to-pay for latency-sensitive agentic workloads.
3. **Per-Workload DPQ:** Model INT4 accuracy degradation across task types (classification vs. multi-step reasoning chains).
4. **Model Calibration Narrative:** Document four compounding errors discovered during validation (investment 9x, power 43x, cost floor 1000x, pricing) and correction process.
