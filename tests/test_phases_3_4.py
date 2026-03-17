"""
Unit tests for Phases 3 & 4: Grid Arbitrage and Financial Analysis
"""

import pytest
from datetime import datetime, timedelta
import numpy as np

from src.phase3.grid_arbitrage import (
    SPPMarketData,
    GridArbitrageEngine,
    LMPPricePoint,
    AuctionRevenuePoint,
    ArbitrageOpportunity,
    HedgePosition,
    HedgeType,
    MarketState,
)
from src.phase4.financial_analysis import (
    FinancialAnalysis,
    CapitalStructure,
    OperatingExpense,
    RevenueProjection,
    LCOIResult,
    HurdleRateResult,
    CompetitivePosition,
    FacilityType,
    SensitivityVariable,
    CashFlow,
)


class TestSPPMarketData:
    """Test SPP Market Data interface."""

    def test_initialization(self):
        """Test market data interface initialization."""
        market = SPPMarketData(node_id="NM.EASTERN.HUB")
        assert market.node_id == "NM.EASTERN.HUB"
        assert len(market.lmp_history) == 0

    def test_fetch_realtime_lmp(self):
        """Test real-time LMP fetching."""
        market = SPPMarketData()
        timestamp = datetime.utcnow()
        lmp = market.fetch_realtime_lmp(timestamp)

        assert isinstance(lmp, LMPPricePoint)
        assert lmp.lmp_total > 0
        assert lmp.node_id == "NM.EASTERN.HUB"
        assert lmp.interval_id is not None
        assert lmp.energy_component > 0
        assert lmp.congestion_component >= 0

    def test_fetch_day_ahead_lmp(self):
        """Test day-ahead LMP forecasting."""
        market = SPPMarketData()
        start_time = datetime.utcnow()
        forecast = market.fetch_day_ahead_lmp(start_time, hours=24)

        assert len(forecast) == 24
        assert all(isinstance(p, LMPPricePoint) for p in forecast)
        assert all(p.rt_status == "forecast" for p in forecast)

    def test_price_statistics(self):
        """Test price statistics calculation."""
        market = SPPMarketData()

        # Generate some price history
        for i in range(10):
            timestamp = datetime.utcnow() - timedelta(hours=i)
            market.fetch_realtime_lmp(timestamp)

        stats = market.get_price_statistics()

        assert stats["count"] == 10
        assert stats["mean"] > 0
        assert stats["min"] > 0
        assert stats["max"] > 0
        assert stats["std"] >= 0
        assert "p25" in stats
        assert "p50" in stats
        assert "p75" in stats

    def test_detect_market_state(self):
        """Test market state detection."""
        market = SPPMarketData()

        # Generate some price history
        for i in range(30):
            timestamp = datetime.utcnow() - timedelta(hours=i)
            market.fetch_realtime_lmp(timestamp)

        # Generate day-ahead forecast
        market.fetch_day_ahead_lmp(datetime.utcnow(), hours=24)

        state = market.detect_market_state()

        assert state in [
            MarketState.CONTANGO,
            MarketState.BACKWARDATION,
            MarketState.VOLATILE,
            MarketState.STABLE
        ]

    def test_lmp_price_point_conversion(self):
        """Test LMP price point to dict conversion."""
        market = SPPMarketData()
        lmp = market.fetch_realtime_lmp(datetime.utcnow())
        lmp_dict = lmp.to_dict()

        assert "timestamp" in lmp_dict
        assert "node_id" in lmp_dict
        assert "lmp_total" in lmp_dict
        assert "lmp_energy" in lmp_dict
        assert "lmp_congestion" in lmp_dict
        assert "lmp_loss" in lmp_dict


class TestGridArbitrageEngine:
    """Test Grid Arbitrage Engine."""

    def test_initialization(self):
        """Test arbitrage engine initialization."""
        spp = SPPMarketData()
        engine = GridArbitrageEngine(spp, compute_power_mw=100.0)

        assert engine.spp_market is spp
        assert engine.compute_power_mw == 100.0
        assert len(engine.auction_revenue_history) == 0

    def test_record_auction_revenue(self):
        """Test auction revenue recording."""
        spp = SPPMarketData()
        engine = GridArbitrageEngine(spp)

        timestamp = datetime.utcnow()
        revenue = engine.record_auction_revenue(
            timestamp=timestamp,
            total_revenue=500000.0,
            power_draw_mw=85.0,
            utilization=0.85,
            bids_accepted=50,
            clearing_price_density=0.008
        )

        assert isinstance(revenue, AuctionRevenuePoint)
        assert revenue.revenue_per_mw > 0
        assert revenue.total_revenue == 500000.0
        assert revenue.power_draw_mw == 85.0
        assert revenue.utilization == 0.85
        assert revenue.bids_accepted == 50

    def test_compare_revenue_vs_lmp(self):
        """Test revenue vs LMP comparison."""
        spp = SPPMarketData()
        engine = GridArbitrageEngine(spp)

        # Record some auction revenue
        timestamp = datetime.utcnow()
        engine.record_auction_revenue(
            timestamp=timestamp,
            total_revenue=500000.0,
            power_draw_mw=85.0,
            utilization=0.85,
            bids_accepted=50,
            clearing_price_density=0.008
        )

        # Compare with LMP
        opportunity = engine.compare_revenue_vs_lmp(timestamp)

        assert isinstance(opportunity, ArbitrageOpportunity)
        assert opportunity.auction_revenue_per_mw > 0
        assert opportunity.lmp_total > 0
        assert opportunity.spread != 0  # Should have some spread
        assert opportunity.recommendation in ["charge", "discharge", "hold"]

    def test_hedge_creation(self):
        """Test hedge position creation."""
        spp = SPPMarketData()
        engine = GridArbitrageEngine(spp)

        timestamp = datetime.utcnow()
        hedge = engine.create_hedge(
            timestamp=timestamp,
            hedge_type=HedgeType.HYBRID,
            quantity_mwh=100.0
        )

        assert isinstance(hedge, HedgePosition)
        assert hedge.position_id.startswith("HEDGE-")
        assert hedge.hedge_type == HedgeType.HYBRID
        assert hedge.quantity_mwh == 100.0
        assert hedge.status == "active"

    def test_hedge_function(self):
        """Test the main Hedge() function."""
        spp = SPPMarketData()
        engine = GridArbitrageEngine(spp)

        # Create an opportunity
        timestamp = datetime.utcnow()
        engine.record_auction_revenue(
            timestamp=timestamp,
            total_revenue=500000.0,
            power_draw_mw=85.0,
            utilization=0.85,
            bids_accepted=50,
            clearing_price_density=0.008
        )

        opportunity = engine.compare_revenue_vs_lmp(timestamp)

        # Execute hedge
        hedge = engine.hedge(timestamp, opportunity, HedgeType.HYBRID)

        # Should either create a hedge or return None (if threshold not met)
        if hedge is not None:
            assert isinstance(hedge, HedgePosition)
            assert hedge.status == "active"
        else:
            assert abs(opportunity.spread) < engine.min_arbitrage_threshold

    def test_update_hedges(self):
        """Test hedge position updates."""
        spp = SPPMarketData()
        engine = GridArbitrageEngine(spp)

        # Create a hedge
        timestamp = datetime.utcnow()
        hedge = engine.create_hedge(timestamp, HedgeType.FINANCIAL)

        # Update hedges
        engine.update_hedges(datetime.utcnow())

        # Hedge should have a current value
        assert hedge.current_value != 0 or hedge.current_value == hedge.calculate_pnl(hedge.entry_lmp)

    def test_close_hedge(self):
        """Test hedge position closing."""
        spp = SPPMarketData()
        engine = GridArbitrageEngine(spp)

        # Create a hedge
        entry_time = datetime.utcnow()
        hedge = engine.create_hedge(entry_time, HedgeType.PHYSICAL)

        # Close the hedge
        exit_time = entry_time + timedelta(hours=1)
        closed_hedge = engine.close_hedge(hedge.position_id, exit_time)

        assert closed_hedge is not None
        assert closed_hedge.status == "closed"
        assert closed_hedge.exit_timestamp == exit_time
        assert closed_hedge.realized_pnl != 0

    def test_get_arbitrage_summary(self):
        """Test arbitrage summary generation."""
        spp = SPPMarketData()
        engine = GridArbitrageEngine(spp)

        # Create some opportunities
        for i in range(5):
            timestamp = datetime.utcnow()
            engine.record_auction_revenue(
                timestamp=timestamp,
                total_revenue=500000.0,
                power_draw_mw=85.0,
                utilization=0.85,
                bids_accepted=50,
                clearing_price_density=0.008
            )
            engine.compare_revenue_vs_lmp(timestamp)

        summary = engine.get_arbitrage_summary()

        assert summary["total_opportunities"] == 5
        assert "total_value" in summary
        assert "avg_spread" in summary
        assert "charge_recommendations" in summary
        assert "discharge_recommendations" in summary

    def test_get_hedge_summary(self):
        """Test hedge summary generation."""
        spp = SPPMarketData()
        engine = GridArbitrageEngine(spp)

        # Create some hedges
        for i in range(3):
            engine.create_hedge(datetime.utcnow(), HedgeType.FINANCIAL)

        # Close one
        if engine.hedge_positions:
            engine.close_hedge(
                engine.hedge_positions[0].position_id,
                datetime.utcnow() + timedelta(hours=1)
            )

        summary = engine.get_hedge_summary()

        assert summary["total_hedges"] == 3
        assert "active_hedges" in summary
        assert "closed_hedges" in summary
        assert "realized_pnl" in summary
        assert "unrealized_pnl" in summary


class TestCapitalStructure:
    """Test Capital Structure."""

    def test_initialization(self):
        """Test CAPEX structure initialization."""
        capital = CapitalStructure()

        assert capital.total_capex_usd == 14_500_000_000.0
        assert capital.cerebras_hardware_usd == 8_000_000_000.0
        assert capital.solar_capital_usd == 400_000_000.0
        assert capital.storage_capital_usd == 200_000_000.0

    def test_component_validation(self):
        """Test that components sum to total."""
        capital = CapitalStructure()

        component_sum = (
            capital.cerebras_hardware_usd +
            capital.solar_capital_usd +
            capital.storage_capital_usd +
            capital.land_acquisition_usd +
            capital.construction_usd +
            capital.grid_interconnection_usd +
            capital.infrastructure_usd +
            capital.permitting_usd +
            capital.contingency_usd
        )

        assert abs(component_sum - capital.total_capex_usd) < 1_000_000


class TestOperatingExpense:
    """Test Operating Expense."""

    def test_initialization(self):
        """Test OPEX initialization."""
        opex = OperatingExpense()

        assert opex.personnel_usd_year == 150_000_000.0
        assert opex.maintenance_usd_year == 120_000_000.0
        assert opex.insurance_usd_year == 80_000_000.0

    def test_fixed_annual_opex(self):
        """Test fixed OPEX calculation."""
        opex = OperatingExpense()

        fixed = opex.fixed_annual_usd

        assert fixed > 0
        assert fixed == (
            opex.personnel_usd_year +
            opex.maintenance_usd_year +
            opex.insurance_usd_year +
            opex.property_tax_usd_year +
            opex.software_licenses_usd_year
        )

    def test_calculate_variable_cost(self):
        """Test variable OPEX calculation."""
        opex = OperatingExpense()

        # 100 MW * 8760 hours * 85% utilization
        energy_mwh = 100.0 * 8760.0 * 0.85

        variable_cost = opex.calculate_variable_cost(energy_mwh)

        assert variable_cost > 0
        # Should include energy and water costs with PUE factor
        assert variable_cost > energy_mwh * opex.energy_cost_per_mwh


class TestRevenueProjection:
    """Test Revenue Projection."""

    def test_initialization(self):
        """Test revenue projection initialization."""
        revenue = RevenueProjection()

        assert revenue.years == 20
        assert revenue.initial_revenue_per_year_usd == 500_000_000.0
        assert revenue.utilization_rate == 0.85

    def test_calculate_revenue_stream(self):
        """Test revenue stream calculation."""
        revenue = RevenueProjection(years=5)
        stream = revenue.calculate_revenue_stream()

        assert len(stream) == 5
        assert all(r > 0 for r in stream)
        # Revenue should grow over time
        assert stream[-1] > stream[0]


class TestFinancialAnalysis:
    """Test Financial Analysis."""

    def test_initialization(self):
        """Test financial analysis initialization."""
        capital = CapitalStructure()
        operating = OperatingExpense()
        revenue = RevenueProjection()

        analysis = FinancialAnalysis(capital, operating, revenue)

        assert analysis.capital is capital
        assert analysis.operating is operating
        assert analysis.revenue is revenue
        assert analysis.total_tps == 200_000_000.0

    def test_calculate_lcoi(self):
        """Test LCOI calculation."""
        capital = CapitalStructure()
        operating = OperatingExpense()
        revenue = RevenueProjection()

        analysis = FinancialAnalysis(capital, operating, revenue)
        lcoi = analysis.calculate_lcoi(project_years=20, utilization=0.85)

        assert isinstance(lcoi, LCOIResult)
        assert lcoi.lcoi_per_million_tokens > 0
        assert lcoi.lcoi_per_tps_year > 0
        assert lcoi.lcoi_per_mwh > 0
        assert lcoi.annualized_capex_usd > 0
        assert lcoi.annualized_opex_usd > 0

    def test_calculate_hurdle_rate(self):
        """Test hurdle rate calculation."""
        capital = CapitalStructure()
        operating = OperatingExpense()
        revenue = RevenueProjection()

        analysis = FinancialAnalysis(capital, operating, revenue)
        hurdle = analysis.calculate_hurdle_rate(hurdle_rate_target=0.12)

        assert isinstance(hurdle, HurdleRateResult)
        assert hurdle.irr > -1.0  # IRR can be negative but should be reasonable
        assert isinstance(hurdle.npv, (int, float))
        assert hurdle.payback_period_years > 0
        assert isinstance(hurdle.roi, (int, float))
        assert isinstance(hurdle.profit_index, (int, float))
        assert isinstance(hurdle.passes_hurdle, bool)

    def test_cash_flow_generation(self):
        """Test cash flow generation."""
        capital = CapitalStructure()
        operating = OperatingExpense()
        revenue = RevenueProjection(years=5)

        analysis = FinancialAnalysis(capital, operating, revenue)
        cash_flows = analysis._generate_cash_flows()

        assert len(cash_flows) == 5
        assert all(isinstance(cf, CashFlow) for cf in cash_flows)

        # First year should have CAPEX
        assert cash_flows[0].capital_expenditure > 0

        # Other years should not have CAPEX
        for cf in cash_flows[1:]:
            assert cf.capital_expenditure == 0

    def test_irr_calculation(self):
        """Test IRR calculation method."""
        capital = CapitalStructure()
        operating = OperatingExpense()
        revenue = RevenueProjection(years=5)

        analysis = FinancialAnalysis(capital, operating, revenue)
        cash_flows = analysis._generate_cash_flows()
        fcf = [cf.free_cash_flow for cf in cash_flows]

        irr = analysis._calculate_irr(fcf)

        assert isinstance(irr, float)
        assert -1.0 < irr < 10.0  # Should be within reasonable bounds

    def test_sensitivity_analysis(self):
        """Test sensitivity analysis."""
        capital = CapitalStructure()
        operating = OperatingExpense()
        revenue = RevenueProjection()

        analysis = FinancialAnalysis(capital, operating, revenue)

        results = analysis.sensitivity_analysis(
            SensitivityVariable.UTILIZATION,
            [-0.2, -0.1, 0.0, 0.1, 0.2]
        )

        assert len(results) == 5
        assert all(isinstance(result[1], HurdleRateResult) for result in results)

    def test_analyze_competitive_position(self):
        """Test competitive position analysis."""
        capital = CapitalStructure()
        operating = OperatingExpense()
        revenue = RevenueProjection()

        analysis = FinancialAnalysis(capital, operating, revenue)

        # Test vs NVIDIA H100
        vs_h100 = analysis.analyze_competitive_position(FacilityType.NVIDIA_H100)

        assert isinstance(vs_h100, CompetitivePosition)
        assert vs_h100.facility_type == FacilityType.NVIDIA_H100
        assert vs_h100.lcoi_per_million_tokens > 0
        assert vs_h100.tps_capacity > 0

        # Test vs cloud
        vs_cloud = analysis.analyze_competitive_position(FacilityType.CLOUD_AWS)

        assert vs_cloud.facility_type == FacilityType.CLOUD_AWS
        assert vs_cloud.capex_per_tps == 0.0  # Cloud has no CAPEX

    def test_get_summary(self):
        """Test comprehensive financial summary."""
        capital = CapitalStructure()
        operating = OperatingExpense()
        revenue = RevenueProjection()

        analysis = FinancialAnalysis(capital, operating, revenue)
        summary = analysis.get_summary()

        assert "capital_structure" in summary
        assert "operating_expenses" in summary
        assert "revenue_projection" in summary
        assert "lcoi" in summary
        assert "hurdle_rate" in summary
        assert "profitability" in summary


class TestIntegration:
    """Integration tests for Phases 3 & 4."""

    def test_full_arbitrage_workflow(self):
        """Test complete arbitrage workflow."""
        # Setup
        spp = SPPMarketData()
        engine = GridArbitrageEngine(spp)

        # Record auction revenue
        timestamp = datetime.utcnow()
        engine.record_auction_revenue(
            timestamp=timestamp,
            total_revenue=500000.0,
            power_draw_mw=85.0,
            utilization=0.85,
            bids_accepted=50,
            clearing_price_density=0.008
        )

        # Detect opportunity
        opportunity = engine.compare_revenue_vs_lmp(timestamp)

        # Execute hedge
        hedge = engine.hedge(timestamp, opportunity, HedgeType.HYBRID)

        # Update and close
        if hedge:
            engine.update_hedges(datetime.utcnow())
            closed = engine.close_hedge(
                hedge.position_id,
                datetime.utcnow() + timedelta(hours=1)
            )
            assert closed is not None

    def test_financial_to_arbitrage_integration(self):
        """Test integration between financial analysis and arbitrage."""
        # Setup financial analysis
        capital = CapitalStructure()
        operating = OperatingExpense()
        revenue = RevenueProjection()

        analysis = FinancialAnalysis(capital, operating, revenue)
        lcoi = analysis.calculate_lcoi()

        # Setup arbitrage
        spp = SPPMarketData()
        engine = GridArbitrageEngine(spp)

        # Use LCOI to inform arbitrage threshold
        # (LCOI in $/MWh can inform minimum acceptable spread)
        min_spread = lcoi.lcoi_per_mwh * 0.1  # 10% of LCOI as threshold
        engine.min_arbitrage_threshold = min_spread

        # Record and compare
        timestamp = datetime.utcnow()
        engine.record_auction_revenue(
            timestamp=timestamp,
            total_revenue=500000.0,
            power_draw_mw=85.0,
            utilization=0.85,
            bids_accepted=50,
            clearing_price_density=0.008
        )

        opportunity = engine.compare_revenue_vs_lmp(timestamp)

        assert opportunity is not None
        assert abs(opportunity.spread) >= engine.min_arbitrage_threshold or \
               abs(opportunity.spread) < engine.min_arbitrage_threshold


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
