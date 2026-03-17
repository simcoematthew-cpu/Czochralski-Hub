"""
Czochralski Hub: Report Generation Orchestrator

Runs all simulations and generates FINAL_STRATEGIC_REPORT.md.
Refactored from monolithic script into modular components:
  - constants.py: Facility constants and validation
  - simulations.py: All simulation functions
  - report_generator.py: Markdown report generation
"""

from constants import *
from simulations import (
    run_stochastic_demand_simulation,
    run_swarm_scaling_simulation,
    run_workload_mix_simulation,
    run_customer_mix_simulation,
    run_dpq_simulation,
    run_expert_affinity_simulation,
    run_per_workload_dpq_simulation,
    calculate_sensitivity_scenarios,
)
from report_generator import generate_final_report


def run_simulation_suite():
    """Run all simulations and return results."""
    print("=" * 60)
    print("CZOCHRALSKI HUB: FULL SIMULATION SUITE")
    print("=" * 60)

    results = {}

    # Simulation 1: Stochastic Demand
    results['stochastic'] = run_stochastic_demand_simulation()

    # Simulation 2: Swarm Scaling
    results['swarms'] = run_swarm_scaling_simulation()

    # Simulation 3: Workload-Mix
    workload_results, blended_tps, blended_cost_floor, moe_advantage = run_workload_mix_simulation()
    results['workload'] = (workload_results, blended_tps, blended_cost_floor, moe_advantage)

    # Simulation 4: Customer-Mix
    customer_results, blended_price, uplift_pct = run_customer_mix_simulation()
    results['customer'] = (customer_results, blended_price, uplift_pct)

    # Simulation 5: DPQ
    dpq_results, dpq_max_expansion = run_dpq_simulation()
    results['dpq'] = dpq_results
    results['dpq_max_expansion'] = dpq_max_expansion

    # Simulation 6: Expert Affinity
    results['affinity'] = run_expert_affinity_simulation()

    # Simulation 7: Per-Workload DPQ
    results['dpq_workload'] = run_per_workload_dpq_simulation()

    # Sensitivity Analysis
    sensitivity_results, maintenance_cost = calculate_sensitivity_scenarios()
    results['sensitivity'] = sensitivity_results
    results['maintenance_cost'] = maintenance_cost

    print("")
    print("=" * 60)
    print("SIMULATIONS COMPLETE")
    print("=" * 60)

    return results


def main():
    """Main execution function."""
    # Run simulations
    results = run_simulation_suite()

    # Generate report
    generate_final_report(results)

    # Create exports directory
    import os
    os.makedirs('exports', exist_ok=True)

    print("")
    print("=" * 60)
    print("ALL SIMULATIONS AND REPORTS COMPLETE")
    print("=" * 60)
    print("")


if __name__ == "__main__":
    import sys
    sys.exit(main())
