"""
Market Forecasting Module

This module provides functionality for generating market forecasts,
including 12-month and 36-month projections with confidence intervals
and documented assumptions.
"""

from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional, Tuple
from dataclasses import dataclass
from enum import Enum
import logging
import math

from .models import Trend, CompetitorData, Currency
from .opportunity_assessment import OpportunityAssessment, GrowthRateAssessment

logger = logging.getLogger(__name__)


class ForecastTimeframe(str, Enum):
    """Forecast timeframe options"""
    TWELVE_MONTH = "12_month"
    THIRTY_SIX_MONTH = "36_month"


@dataclass
class ConfidenceInterval:
    """Confidence interval for forecast"""
    lower_bound: float
    upper_bound: float
    confidence_level: float  # e.g., 0.95 for 95% confidence
    
    def __post_init__(self):
        """Validate confidence interval"""
        if self.lower_bound > self.upper_bound:
            raise ValueError("Lower bound must be <= upper bound")
        if not 0.0 < self.confidence_level <= 1.0:
            raise ValueError("Confidence level must be between 0 and 1")


@dataclass
class ForecastAssumption:
    """Key assumption for forecast"""
    assumption: str
    impact: str  # "high", "medium", "low"
    rationale: str


@dataclass
class MonthlyProjection:
    """Monthly market projection"""
    month: int  # Month number (1-12 or 1-36)
    date: datetime
    projected_value: float
    confidence_interval: ConfidenceInterval
    growth_rate: float  # Month-over-month growth rate


@dataclass
class MarketForecast:
    """Complete market forecast"""
    forecast_id: str
    opportunity_id: str
    timeframe: ForecastTimeframe
    base_value: float  # Starting market value
    final_value: float  # Projected final value
    currency: Currency
    monthly_projections: List[MonthlyProjection]
    confidence_intervals: ConfidenceInterval  # Overall forecast confidence
    key_assumptions: List[ForecastAssumption]
    forecast_date: datetime
    growth_scenario: str  # "conservative", "moderate", "optimistic"


class MarketForecaster:
    """
    Generates market forecasts with confidence intervals and assumptions.
    """
    
    def __init__(
        self,
        confidence_level: float = 0.80,
        volatility_factor: float = 0.15
    ):
        """
        Initialize market forecaster.
        
        Args:
            confidence_level: Confidence level for intervals (e.g., 0.80 = 80%)
            volatility_factor: Market volatility factor for uncertainty
        """
        self.confidence_level = confidence_level
        self.volatility_factor = volatility_factor
    
    def calculate_monthly_growth_rate(
        self,
        annual_growth_rate: float,
        months: int
    ) -> float:
        """
        Convert annual growth rate to monthly compound growth rate.
        
        Args:
            annual_growth_rate: Annual growth rate (e.g., 0.15 = 15%)
            months: Number of months
            
        Returns:
            Monthly compound growth rate
        """
        # Convert annual to monthly using compound growth formula
        # (1 + annual_rate)^(1/12) - 1
        monthly_rate = (1 + annual_growth_rate) ** (1/12) - 1
        return monthly_rate
    
    def calculate_confidence_interval(
        self,
        projected_value: float,
        month: int,
        base_volatility: float
    ) -> ConfidenceInterval:
        """
        Calculate confidence interval for a projection.
        
        Args:
            projected_value: Projected market value
            month: Month number (increases uncertainty over time)
            base_volatility: Base volatility factor
            
        Returns:
            ConfidenceInterval object
        """
        # Uncertainty increases with time (square root of time)
        time_factor = math.sqrt(month / 12.0)
        
        # Calculate standard deviation
        std_dev = projected_value * base_volatility * time_factor
        
        # Z-score for confidence level (using normal approximation)
        # For 80% confidence: z ≈ 1.28
        # For 90% confidence: z ≈ 1.645
        # For 95% confidence: z ≈ 1.96
        if self.confidence_level >= 0.95:
            z_score = 1.96
        elif self.confidence_level >= 0.90:
            z_score = 1.645
        elif self.confidence_level >= 0.80:
            z_score = 1.28
        else:
            z_score = 1.0
        
        # Calculate bounds
        margin = z_score * std_dev
        lower_bound = max(0, projected_value - margin)
        upper_bound = projected_value + margin
        
        return ConfidenceInterval(
            lower_bound=lower_bound,
            upper_bound=upper_bound,
            confidence_level=self.confidence_level
        )
    
    def generate_monthly_projections(
        self,
        base_value: float,
        monthly_growth_rate: float,
        num_months: int,
        start_date: datetime
    ) -> List[MonthlyProjection]:
        """
        Generate monthly projections with confidence intervals.
        
        Args:
            base_value: Starting market value
            monthly_growth_rate: Monthly compound growth rate
            num_months: Number of months to project
            start_date: Starting date for projections
            
        Returns:
            List of MonthlyProjection objects
        """
        projections = []
        current_value = base_value
        
        for month in range(1, num_months + 1):
            # Calculate projected value with compound growth
            current_value = current_value * (1 + monthly_growth_rate)
            
            # Calculate date for this month
            projection_date = start_date + timedelta(days=30 * month)
            
            # Calculate confidence interval
            confidence_interval = self.calculate_confidence_interval(
                projected_value=current_value,
                month=month,
                base_volatility=self.volatility_factor
            )
            
            projection = MonthlyProjection(
                month=month,
                date=projection_date,
                projected_value=current_value,
                confidence_interval=confidence_interval,
                growth_rate=monthly_growth_rate
            )
            
            projections.append(projection)
        
        return projections
    
    def document_assumptions(
        self,
        growth_assessment: GrowthRateAssessment,
        opportunity_assessment: OpportunityAssessment,
        timeframe: ForecastTimeframe
    ) -> List[ForecastAssumption]:
        """
        Document key assumptions underlying the forecast.
        
        Args:
            growth_assessment: Growth rate assessment
            opportunity_assessment: Opportunity assessment
            timeframe: Forecast timeframe
            
        Returns:
            List of ForecastAssumption objects
        """
        assumptions = []
        
        # Growth rate assumption
        assumptions.append(ForecastAssumption(
            assumption=f"Market will maintain {growth_assessment.growth_stage} growth trajectory",
            impact="high",
            rationale=(
                f"Based on historical growth rate of {growth_assessment.historical_growth_rate*100:.1f}% "
                f"and current market trends indicating {growth_assessment.growth_stage} stage."
            )
        ))
        
        # Competition assumption
        comp_intensity = opportunity_assessment.competition_intensity
        assumptions.append(ForecastAssumption(
            assumption=f"Competition intensity remains {comp_intensity.entry_barriers}",
            impact="medium",
            rationale=(
                f"Current competitor count: {comp_intensity.competitor_count}. "
                f"Market concentration: {comp_intensity.market_concentration:.2f}."
            )
        ))
        
        # Market size assumption
        market_size = opportunity_assessment.market_size
        assumptions.append(ForecastAssumption(
            assumption="Serviceable obtainable market remains accessible",
            impact="high",
            rationale=(
                f"SOM estimated at €{market_size.serviceable_obtainable_market:,.0f}. "
                f"Assumes no major regulatory or market access changes."
            )
        ))
        
        # Economic conditions assumption
        if timeframe == ForecastTimeframe.THIRTY_SIX_MONTH:
            assumptions.append(ForecastAssumption(
                assumption="Stable macroeconomic conditions over 3-year period",
                impact="medium",
                rationale=(
                    "Longer-term forecast assumes no major economic disruptions, "
                    "recessions, or significant currency fluctuations."
                )
            ))
        
        # Technology assumption
        if any("ai" in cap.lower() or "sensor" in cap.lower() 
               for cap in opportunity_assessment.capability_alignment.required_capabilities):
            assumptions.append(ForecastAssumption(
                assumption="Technology adoption continues at current pace",
                impact="medium",
                rationale=(
                    "Forecast assumes continued consumer adoption of AI and sensor-based toys "
                    "without major technology disruptions or privacy concerns."
                )
            ))
        
        # Consumer behavior assumption
        assumptions.append(ForecastAssumption(
            assumption="Consumer preferences remain aligned with identified trends",
            impact="medium",
            rationale=(
                f"Based on trend indicators: {', '.join(growth_assessment.trend_indicators[:3])}. "
                "Assumes no major shifts in consumer preferences."
            )
        ))
        
        return assumptions
    
    def generate_forecast(
        self,
        opportunity_assessment: OpportunityAssessment,
        timeframe: ForecastTimeframe,
        growth_scenario: str = "moderate"
    ) -> MarketForecast:
        """
        Generate complete market forecast for specified timeframe.
        
        Args:
            opportunity_assessment: Complete opportunity assessment
            timeframe: Forecast timeframe (12 or 36 months)
            growth_scenario: Growth scenario ("conservative", "moderate", "optimistic")
            
        Returns:
            Complete MarketForecast object
        """
        logger.info(
            f"Generating {timeframe.value} forecast for {opportunity_assessment.opportunity_title}"
        )
        
        # Determine number of months
        num_months = 12 if timeframe == ForecastTimeframe.TWELVE_MONTH else 36
        
        # Get base market value (SOM)
        base_value = opportunity_assessment.market_size.serviceable_obtainable_market
        currency = opportunity_assessment.market_size.currency
        
        # Get growth rate and adjust for scenario
        base_growth_rate = opportunity_assessment.growth_rate.projected_growth_rate
        
        # Adjust growth rate based on scenario
        if growth_scenario == "conservative":
            annual_growth_rate = base_growth_rate * 0.7
        elif growth_scenario == "optimistic":
            annual_growth_rate = base_growth_rate * 1.3
        else:  # moderate
            annual_growth_rate = base_growth_rate
        
        # Convert to monthly growth rate
        monthly_growth_rate = self.calculate_monthly_growth_rate(
            annual_growth_rate=annual_growth_rate,
            months=num_months
        )
        
        # Generate monthly projections
        start_date = datetime.utcnow()
        monthly_projections = self.generate_monthly_projections(
            base_value=base_value,
            monthly_growth_rate=monthly_growth_rate,
            num_months=num_months,
            start_date=start_date
        )
        
        # Calculate final value
        final_value = monthly_projections[-1].projected_value
        
        # Calculate overall confidence interval
        overall_confidence = self.calculate_confidence_interval(
            projected_value=final_value,
            month=num_months,
            base_volatility=self.volatility_factor
        )
        
        # Document assumptions
        key_assumptions = self.document_assumptions(
            growth_assessment=opportunity_assessment.growth_rate,
            opportunity_assessment=opportunity_assessment,
            timeframe=timeframe
        )
        
        # Create forecast ID
        forecast_id = (
            f"forecast_{opportunity_assessment.opportunity_id}_"
            f"{timeframe.value}_{growth_scenario}"
        )
        
        return MarketForecast(
            forecast_id=forecast_id,
            opportunity_id=opportunity_assessment.opportunity_id,
            timeframe=timeframe,
            base_value=base_value,
            final_value=final_value,
            currency=currency,
            monthly_projections=monthly_projections,
            confidence_intervals=overall_confidence,
            key_assumptions=key_assumptions,
            forecast_date=datetime.utcnow(),
            growth_scenario=growth_scenario
        )
    
    def generate_all_forecasts(
        self,
        opportunity_assessment: OpportunityAssessment
    ) -> Dict[str, MarketForecast]:
        """
        Generate both 12-month and 36-month forecasts.
        
        Args:
            opportunity_assessment: Complete opportunity assessment
            
        Returns:
            Dictionary with both forecasts
        """
        logger.info(f"Generating all forecasts for {opportunity_assessment.opportunity_title}")
        
        forecasts = {}
        
        # Generate 12-month forecast
        forecast_12m = self.generate_forecast(
            opportunity_assessment=opportunity_assessment,
            timeframe=ForecastTimeframe.TWELVE_MONTH,
            growth_scenario="moderate"
        )
        forecasts["12_month"] = forecast_12m
        
        # Generate 36-month forecast
        forecast_36m = self.generate_forecast(
            opportunity_assessment=opportunity_assessment,
            timeframe=ForecastTimeframe.THIRTY_SIX_MONTH,
            growth_scenario="moderate"
        )
        forecasts["36_month"] = forecast_36m
        
        logger.info(
            f"Generated forecasts: 12m final value: €{forecast_12m.final_value:,.0f}, "
            f"36m final value: €{forecast_36m.final_value:,.0f}"
        )
        
        return forecasts
