"""
Opportunity Assessment Pipeline

This module provides a complete pipeline for assessing, forecasting,
and ranking market opportunities.
"""

from typing import List, Dict, Any, Optional
import logging

from .models import Insight, Trend, CompetitorData
from .opportunity_assessment import OpportunityAssessor
from .forecasting import MarketForecaster, ForecastTimeframe
from .opportunity_ranking import OpportunityRanker, create_opportunity_report

logger = logging.getLogger(__name__)


class OpportunityPipeline:
    """
    Complete pipeline for opportunity assessment, forecasting, and ranking.
    """
    
    def __init__(
        self,
        company_capabilities: Optional[List[str]] = None,
        confidence_level: float = 0.80,
        volatility_factor: float = 0.15
    ):
        """
        Initialize opportunity pipeline.
        
        Args:
            company_capabilities: List of company capabilities
            confidence_level: Confidence level for forecasts
            volatility_factor: Market volatility factor
        """
        self.assessor = OpportunityAssessor(
            company_capabilities=company_capabilities
        )
        self.forecaster = MarketForecaster(
            confidence_level=confidence_level,
            volatility_factor=volatility_factor
        )
        self.ranker = OpportunityRanker()
    
    def process_single_opportunity(
        self,
        insight: Insight,
        trends: List[Trend],
        competitors: List[CompetitorData],
        include_forecasts: bool = True
    ) -> Dict[str, Any]:
        """
        Process a single opportunity through the complete pipeline.
        
        Args:
            insight: Insight to assess
            trends: Related market trends
            competitors: Competitor data
            include_forecasts: Whether to generate forecasts
            
        Returns:
            Complete opportunity analysis
        """
        logger.info(f"Processing opportunity: {insight.title}")
        
        # Step 1: Assess opportunity
        assessment = self.assessor.assess_opportunity(
            insight=insight,
            trends=trends,
            competitors=competitors
        )
        
        # Step 2: Generate forecasts (optional)
        forecasts = None
        if include_forecasts:
            forecasts = self.forecaster.generate_all_forecasts(assessment)
        
        # Step 3: Score opportunity
        scoring = self.ranker.score_single_opportunity(
            opportunity_assessment=assessment,
            forecasts=forecasts
        )
        
        # Combine results
        result = {
            'assessment': {
                'opportunity_id': assessment.opportunity_id,
                'opportunity_title': assessment.opportunity_title,
                'composite_score': assessment.composite_score,
                'confidence': assessment.confidence,
                'market_size': {
                    'tam': assessment.market_size.total_addressable_market,
                    'sam': assessment.market_size.serviceable_addressable_market,
                    'som': assessment.market_size.serviceable_obtainable_market,
                    'currency': assessment.market_size.currency.value,
                    'score': assessment.market_size.score
                },
                'growth_rate': {
                    'historical': assessment.growth_rate.historical_growth_rate,
                    'projected': assessment.growth_rate.projected_growth_rate,
                    'stage': assessment.growth_rate.growth_stage,
                    'score': assessment.growth_rate.score
                },
                'competition': {
                    'competitor_count': assessment.competition_intensity.competitor_count,
                    'market_concentration': assessment.competition_intensity.market_concentration,
                    'entry_barriers': assessment.competition_intensity.entry_barriers,
                    'score': assessment.competition_intensity.score
                },
                'capability': {
                    'technical_feasibility': assessment.capability_alignment.technical_feasibility,
                    'resource_availability': assessment.capability_alignment.resource_availability,
                    'strategic_fit': assessment.capability_alignment.strategic_fit,
                    'time_to_market': assessment.capability_alignment.time_to_market,
                    'score': assessment.capability_alignment.score
                }
            },
            'scoring': scoring
        }
        
        # Add forecasts if generated
        if forecasts:
            result['forecasts'] = {}
            
            if '12_month' in forecasts:
                forecast_12m = forecasts['12_month']
                result['forecasts']['12_month'] = {
                    'base_value': forecast_12m.base_value,
                    'final_value': forecast_12m.final_value,
                    'growth_multiplier': forecast_12m.final_value / forecast_12m.base_value,
                    'confidence_interval': {
                        'lower': forecast_12m.confidence_intervals.lower_bound,
                        'upper': forecast_12m.confidence_intervals.upper_bound,
                        'confidence_level': forecast_12m.confidence_intervals.confidence_level
                    },
                    'key_assumptions': [
                        {
                            'assumption': a.assumption,
                            'impact': a.impact,
                            'rationale': a.rationale
                        }
                        for a in forecast_12m.key_assumptions
                    ]
                }
            
            if '36_month' in forecasts:
                forecast_36m = forecasts['36_month']
                result['forecasts']['36_month'] = {
                    'base_value': forecast_36m.base_value,
                    'final_value': forecast_36m.final_value,
                    'growth_multiplier': forecast_36m.final_value / forecast_36m.base_value,
                    'confidence_interval': {
                        'lower': forecast_36m.confidence_intervals.lower_bound,
                        'upper': forecast_36m.confidence_intervals.upper_bound,
                        'confidence_level': forecast_36m.confidence_intervals.confidence_level
                    },
                    'key_assumptions': [
                        {
                            'assumption': a.assumption,
                            'impact': a.impact,
                            'rationale': a.rationale
                        }
                        for a in forecast_36m.key_assumptions
                    ]
                }
        
        return result
    
    def process_multiple_opportunities(
        self,
        insights: List[Insight],
        trends: List[Trend],
        competitors: List[CompetitorData],
        include_forecasts: bool = True,
        top_n: int = 10
    ) -> Dict[str, Any]:
        """
        Process multiple opportunities and rank them.
        
        Args:
            insights: List of insights to assess
            trends: Market trends data
            competitors: Competitor data
            include_forecasts: Whether to generate forecasts
            top_n: Number of top opportunities to return
            
        Returns:
            Ranked opportunities report
        """
        logger.info(f"Processing {len(insights)} opportunities")
        
        # Process each opportunity
        opportunities_with_forecasts = []
        
        for insight in insights:
            # Assess opportunity
            assessment = self.assessor.assess_opportunity(
                insight=insight,
                trends=trends,
                competitors=competitors
            )
            
            # Generate forecasts if requested
            forecasts = None
            if include_forecasts:
                forecasts = self.forecaster.generate_all_forecasts(assessment)
            
            opportunities_with_forecasts.append((assessment, forecasts))
        
        # Rank opportunities
        ranked_opportunities = self.ranker.rank_opportunities(
            opportunities=opportunities_with_forecasts,
            limit=top_n
        )
        
        # Create comprehensive report
        report = create_opportunity_report(
            ranked_opportunities=ranked_opportunities,
            include_forecasts=include_forecasts
        )
        
        logger.info(f"Ranked {len(ranked_opportunities)} opportunities")
        
        return report
    
    def compare_two_opportunities(
        self,
        insight1: Insight,
        insight2: Insight,
        trends: List[Trend],
        competitors: List[CompetitorData],
        include_forecasts: bool = True
    ) -> Dict[str, Any]:
        """
        Compare two opportunities side-by-side.
        
        Args:
            insight1: First insight
            insight2: Second insight
            trends: Market trends
            competitors: Competitor data
            include_forecasts: Whether to include forecasts
            
        Returns:
            Comparison report
        """
        logger.info(f"Comparing: {insight1.title} vs {insight2.title}")
        
        # Assess both opportunities
        assessment1 = self.assessor.assess_opportunity(insight1, trends, competitors)
        assessment2 = self.assessor.assess_opportunity(insight2, trends, competitors)
        
        # Generate forecasts if requested
        forecasts1 = None
        forecasts2 = None
        if include_forecasts:
            forecasts1 = self.forecaster.generate_all_forecasts(assessment1)
            forecasts2 = self.forecaster.generate_all_forecasts(assessment2)
        
        # Compare
        comparison = self.ranker.compare_opportunities(
            opportunity1=(assessment1, forecasts1),
            opportunity2=(assessment2, forecasts2)
        )
        
        return comparison
