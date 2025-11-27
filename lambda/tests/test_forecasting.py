"""
Tests for forecasting module
"""
import pytest
from datetime import datetime
import math

import sys
import os
parent_path = os.path.join(os.path.dirname(__file__), '..')
if parent_path not in sys.path:
    sys.path.insert(0, parent_path)

from shared.forecasting import (
    MarketForecaster,
    ForecastTimeframe,
    ConfidenceInterval,
    ForecastAssumption,
    MonthlyProjection,
    MarketForecast
)
from shared.opportunity_assessment import (
    OpportunityAssessment,
    OpportunityScore,
    AssessmentDimension,
    MarketSizeAssessment,
    GrowthRateAssessment,
    CompetitionIntensityAssessment,
    CapabilityAlignmentAssessment
)
from shared.models import Currency


class TestConfidenceInterval:
    """Test ConfidenceInterval validation"""
    
    def test_valid_confidence_interval(self):
        """Test creating valid confidence interval"""
        ci = ConfidenceInterval(
            lower_bound=1000.0,
            upper_bound=2000.0,
            confidence_level=0.95
        )
        assert ci.lower_bound == 1000.0
        assert ci.upper_bound == 2000.0
        assert ci.confidence_level == 0.95
    
    def test_bounds_validation(self):
        """Test lower bound must be <= upper bound"""
        with pytest.raises(ValueError):
            ConfidenceInterval(
                lower_bound=2000.0,
                upper_bound=1000.0,  # Invalid: lower > upper
                confidence_level=0.95
            )
    
    def test_confidence_level_validation(self):
        """Test confidence level must be between 0 and 1"""
        with pytest.raises(ValueError):
            ConfidenceInterval(
                lower_bound=1000.0,
                upper_bound=2000.0,
                confidence_level=1.5  # Invalid: > 1
            )


class TestMarketForecaster:
    """Test MarketForecaster functionality"""
    
    @pytest.fixture
    def sample_opportunity_assessment(self):
        """Create sample opportunity assessment for testing"""
        market_size = MarketSizeAssessment(
            total_addressable_market=15000000.0,
            serviceable_addressable_market=10000000.0,
            serviceable_obtainable_market=1000000.0,
            currency=Currency.EUR,
            score=8,
            rationale="Strong market potential",
            data_sources=["insight_001"]
        )
        
        growth_rate = GrowthRateAssessment(
            historical_growth_rate=0.15,
            projected_growth_rate=0.12,
            growth_stage="growth",
            score=8,
            rationale="Strong growth trajectory",
            trend_indicators=["ai_toys", "stem_learning"]
        )
        
        competition = CompetitionIntensityAssessment(
            competitor_count=5,
            market_concentration=0.3,
            entry_barriers="medium",
            competitive_advantage_potential="high",
            score=7,
            rationale="Moderate competition",
            key_competitors=["LEGO", "Playmobil"]
        )
        
        capability = CapabilityAlignmentAssessment(
            technical_feasibility=0.8,
            resource_availability=0.7,
            strategic_fit=0.9,
            time_to_market="medium",
            score=8,
            rationale="Good capability fit",
            required_capabilities=["ai_integration", "sensor_tech"],
            existing_capabilities=["product_design", "manufacturing"]
        )
        
        dimension_scores = {
            AssessmentDimension.MARKET_SIZE.value: OpportunityScore(
                dimension=AssessmentDimension.MARKET_SIZE,
                score=8,
                rationale="Strong market",
                confidence=0.8
            ),
            AssessmentDimension.GROWTH_RATE.value: OpportunityScore(
                dimension=AssessmentDimension.GROWTH_RATE,
                score=8,
                rationale="Strong growth",
                confidence=0.7
            ),
            AssessmentDimension.COMPETITION_INTENSITY.value: OpportunityScore(
                dimension=AssessmentDimension.COMPETITION_INTENSITY,
                score=7,
                rationale="Moderate competition",
                confidence=0.8
            ),
            AssessmentDimension.CAPABILITY_ALIGNMENT.value: OpportunityScore(
                dimension=AssessmentDimension.CAPABILITY_ALIGNMENT,
                score=8,
                rationale="Good fit",
                confidence=0.9
            )
        }
        
        return OpportunityAssessment(
            opportunity_id="opp_test_001",
            opportunity_title="Test Opportunity",
            market_size=market_size,
            growth_rate=growth_rate,
            competition_intensity=competition,
            capability_alignment=capability,
            composite_score=7.8,
            dimension_scores=dimension_scores,
            assessment_date=datetime.utcnow(),
            confidence=0.8
        )
    
    def test_calculate_monthly_growth_rate(self):
        """Test monthly growth rate calculation"""
        forecaster = MarketForecaster()
        
        annual_rate = 0.12  # 12% annual growth
        monthly_rate = forecaster.calculate_monthly_growth_rate(annual_rate, 12)
        
        # Verify compound growth formula
        # (1 + monthly_rate)^12 should approximately equal (1 + annual_rate)
        compound_annual = (1 + monthly_rate) ** 12
        assert abs(compound_annual - 1.12) < 0.01
    
    def test_calculate_confidence_interval(self):
        """Test confidence interval calculation"""
        forecaster = MarketForecaster(confidence_level=0.80, volatility_factor=0.15)
        
        ci = forecaster.calculate_confidence_interval(
            projected_value=1000000.0,
            month=12,
            base_volatility=0.15
        )
        
        assert isinstance(ci, ConfidenceInterval)
        assert ci.lower_bound < 1000000.0
        assert ci.upper_bound > 1000000.0
        assert ci.lower_bound >= 0  # Should never be negative
        assert ci.confidence_level == 0.80
    
    def test_generate_monthly_projections(self):
        """Test monthly projections generation"""
        forecaster = MarketForecaster()
        
        base_value = 1000000.0
        monthly_growth_rate = 0.01  # 1% monthly
        num_months = 12
        start_date = datetime.utcnow()
        
        projections = forecaster.generate_monthly_projections(
            base_value=base_value,
            monthly_growth_rate=monthly_growth_rate,
            num_months=num_months,
            start_date=start_date
        )
        
        assert len(projections) == num_months
        
        # Verify projections are increasing
        for i in range(len(projections) - 1):
            assert projections[i+1].projected_value > projections[i].projected_value
        
        # Verify each projection has required fields
        for proj in projections:
            assert isinstance(proj, MonthlyProjection)
            assert proj.projected_value > 0
            assert isinstance(proj.confidence_interval, ConfidenceInterval)
            assert proj.growth_rate == monthly_growth_rate
    
    def test_generate_forecast_12_month(self, sample_opportunity_assessment):
        """Test 12-month forecast generation"""
        forecaster = MarketForecaster()
        
        forecast = forecaster.generate_forecast(
            opportunity_assessment=sample_opportunity_assessment,
            timeframe=ForecastTimeframe.TWELVE_MONTH,
            growth_scenario="moderate"
        )
        
        assert isinstance(forecast, MarketForecast)
        assert forecast.timeframe == ForecastTimeframe.TWELVE_MONTH
        assert len(forecast.monthly_projections) == 12
        assert forecast.final_value > forecast.base_value
        assert forecast.currency == Currency.EUR
        assert len(forecast.key_assumptions) > 0
        assert forecast.growth_scenario == "moderate"
    
    def test_generate_forecast_36_month(self, sample_opportunity_assessment):
        """Test 36-month forecast generation"""
        forecaster = MarketForecaster()
        
        forecast = forecaster.generate_forecast(
            opportunity_assessment=sample_opportunity_assessment,
            timeframe=ForecastTimeframe.THIRTY_SIX_MONTH,
            growth_scenario="moderate"
        )
        
        assert isinstance(forecast, MarketForecast)
        assert forecast.timeframe == ForecastTimeframe.THIRTY_SIX_MONTH
        assert len(forecast.monthly_projections) == 36
        assert forecast.final_value > forecast.base_value
    
    def test_growth_scenarios(self, sample_opportunity_assessment):
        """Test different growth scenarios"""
        forecaster = MarketForecaster()
        
        conservative = forecaster.generate_forecast(
            opportunity_assessment=sample_opportunity_assessment,
            timeframe=ForecastTimeframe.TWELVE_MONTH,
            growth_scenario="conservative"
        )
        
        moderate = forecaster.generate_forecast(
            opportunity_assessment=sample_opportunity_assessment,
            timeframe=ForecastTimeframe.TWELVE_MONTH,
            growth_scenario="moderate"
        )
        
        optimistic = forecaster.generate_forecast(
            opportunity_assessment=sample_opportunity_assessment,
            timeframe=ForecastTimeframe.TWELVE_MONTH,
            growth_scenario="optimistic"
        )
        
        # Verify conservative < moderate < optimistic
        assert conservative.final_value < moderate.final_value
        assert moderate.final_value < optimistic.final_value
    
    def test_generate_all_forecasts(self, sample_opportunity_assessment):
        """Test generating both 12 and 36 month forecasts"""
        forecaster = MarketForecaster()
        
        forecasts = forecaster.generate_all_forecasts(sample_opportunity_assessment)
        
        assert "12_month" in forecasts
        assert "36_month" in forecasts
        assert isinstance(forecasts["12_month"], MarketForecast)
        assert isinstance(forecasts["36_month"], MarketForecast)
        
        # 36-month should have higher final value than 12-month
        assert forecasts["36_month"].final_value > forecasts["12_month"].final_value
    
    def test_document_assumptions(self, sample_opportunity_assessment):
        """Test assumption documentation"""
        forecaster = MarketForecaster()
        
        assumptions = forecaster.document_assumptions(
            growth_assessment=sample_opportunity_assessment.growth_rate,
            opportunity_assessment=sample_opportunity_assessment,
            timeframe=ForecastTimeframe.TWELVE_MONTH
        )
        
        assert len(assumptions) > 0
        for assumption in assumptions:
            assert isinstance(assumption, ForecastAssumption)
            assert assumption.assumption
            assert assumption.impact in ["high", "medium", "low"]
            assert assumption.rationale


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
