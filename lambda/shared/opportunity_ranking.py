"""
Opportunity Ranking Module

This module provides functionality for scoring and ranking market opportunities,
including composite scoring algorithms and justification generation.
"""

from datetime import datetime
from typing import List, Dict, Any, Optional, Tuple
from dataclasses import dataclass
import logging

from .opportunity_assessment import OpportunityAssessment, AssessmentDimension
from .forecasting import MarketForecast, ForecastTimeframe

logger = logging.getLogger(__name__)


@dataclass
class RankedOpportunity:
    """Ranked opportunity with score and justification"""
    rank: int  # 1-based ranking
    opportunity_assessment: OpportunityAssessment
    forecasts: Dict[str, MarketForecast]
    composite_score: float
    dimension_scores: Dict[str, int]  # Individual dimension scores (1-10)
    justification: str
    ranking_date: datetime


class OpportunityRanker:
    """
    Ranks and scores market opportunities using composite scoring algorithm.
    """
    
    def __init__(
        self,
        dimension_weights: Optional[Dict[AssessmentDimension, float]] = None,
        forecast_weight: float = 0.15
    ):
        """
        Initialize opportunity ranker.
        
        Args:
            dimension_weights: Weights for each assessment dimension
            forecast_weight: Weight for forecast potential in composite score
        """
        # Default weights for composite scoring
        self.dimension_weights = dimension_weights or {
            AssessmentDimension.MARKET_SIZE: 0.30,
            AssessmentDimension.GROWTH_RATE: 0.30,
            AssessmentDimension.COMPETITION_INTENSITY: 0.20,
            AssessmentDimension.CAPABILITY_ALIGNMENT: 0.20
        }
        self.forecast_weight = forecast_weight
    
    def calculate_composite_score(
        self,
        opportunity_assessment: OpportunityAssessment,
        forecasts: Optional[Dict[str, MarketForecast]] = None
    ) -> float:
        """
        Calculate composite score for an opportunity.
        
        Args:
            opportunity_assessment: Complete opportunity assessment
            forecasts: Optional forecasts to include in scoring
            
        Returns:
            Composite score (0-10 scale)
        """
        # Base score from assessment dimensions
        base_score = sum(
            opportunity_assessment.dimension_scores[dim.value].score * weight
            for dim, weight in self.dimension_weights.items()
        )
        
        # Adjust for forecast potential if available
        if forecasts and "36_month" in forecasts:
            forecast_36m = forecasts["36_month"]
            
            # Calculate growth multiplier from forecast
            growth_multiplier = forecast_36m.final_value / forecast_36m.base_value
            
            # Normalize growth multiplier to 0-10 scale
            # 1.0x = 0, 2.0x = 5, 3.0x+ = 10
            if growth_multiplier >= 3.0:
                forecast_score = 10.0
            elif growth_multiplier >= 2.0:
                forecast_score = 5.0 + ((growth_multiplier - 2.0) * 5.0)
            elif growth_multiplier >= 1.0:
                forecast_score = (growth_multiplier - 1.0) * 5.0
            else:
                forecast_score = 0.0
            
            # Blend base score with forecast score
            composite_score = (
                base_score * (1 - self.forecast_weight) +
                forecast_score * self.forecast_weight
            )
        else:
            composite_score = base_score
        
        # Ensure score is within bounds
        composite_score = max(0.0, min(10.0, composite_score))
        
        return composite_score
    
    def generate_justification(
        self,
        opportunity_assessment: OpportunityAssessment,
        forecasts: Optional[Dict[str, MarketForecast]] = None,
        rank: Optional[int] = None
    ) -> str:
        """
        Generate detailed justification for opportunity ranking.
        
        Args:
            opportunity_assessment: Complete opportunity assessment
            forecasts: Optional forecasts
            rank: Optional rank position
            
        Returns:
            Justification text
        """
        opp = opportunity_assessment
        
        # Start with rank if provided
        if rank is not None:
            justification = f"Ranked #{rank}. "
        else:
            justification = ""
        
        # Add title and composite score
        justification += (
            f"{opp.opportunity_title} scores {opp.composite_score:.1f}/10 overall. "
        )
        
        # Highlight strongest dimensions
        sorted_dimensions = sorted(
            opp.dimension_scores.items(),
            key=lambda x: x[1].score,
            reverse=True
        )
        
        top_dimension = sorted_dimensions[0]
        justification += (
            f"Strongest in {top_dimension[0].replace('_', ' ')}: "
            f"{top_dimension[1].score}/10. "
        )
        
        # Market size details
        market_size = opp.market_size
        justification += (
            f"Market opportunity: €{market_size.serviceable_obtainable_market:,.0f} SOM. "
        )
        
        # Growth potential
        growth = opp.growth_rate
        justification += (
            f"Growth: {growth.projected_growth_rate*100:.1f}% annually ({growth.growth_stage} stage). "
        )
        
        # Competition landscape
        competition = opp.competition_intensity
        justification += (
            f"Competition: {competition.competitor_count} competitors, "
            f"{competition.entry_barriers} entry barriers. "
        )
        
        # Capability alignment
        capability = opp.capability_alignment
        justification += (
            f"Capability fit: {capability.score}/10 "
            f"(technical: {capability.technical_feasibility:.0%}, "
            f"strategic: {capability.strategic_fit:.0%}). "
        )
        
        # Forecast potential if available
        if forecasts:
            if "12_month" in forecasts:
                forecast_12m = forecasts["12_month"]
                justification += (
                    f"12-month projection: €{forecast_12m.final_value:,.0f} "
                    f"(+{((forecast_12m.final_value/forecast_12m.base_value - 1)*100):.1f}%). "
                )
            
            if "36_month" in forecasts:
                forecast_36m = forecasts["36_month"]
                justification += (
                    f"36-month projection: €{forecast_36m.final_value:,.0f} "
                    f"(+{((forecast_36m.final_value/forecast_36m.base_value - 1)*100):.1f}%). "
                )
        
        # Key recommendation
        if opp.capability_alignment.time_to_market:
            justification += (
                f"Time to market: {opp.capability_alignment.time_to_market}."
            )
        
        return justification
    
    def rank_opportunities(
        self,
        opportunities: List[Tuple[OpportunityAssessment, Optional[Dict[str, MarketForecast]]]],
        limit: int = 10
    ) -> List[RankedOpportunity]:
        """
        Rank opportunities and select top N.
        
        Args:
            opportunities: List of (assessment, forecasts) tuples
            limit: Maximum number of opportunities to return
            
        Returns:
            List of RankedOpportunity objects, sorted by score
        """
        logger.info(f"Ranking {len(opportunities)} opportunities, selecting top {limit}")
        
        # Calculate composite scores for all opportunities
        scored_opportunities = []
        for assessment, forecasts in opportunities:
            composite_score = self.calculate_composite_score(assessment, forecasts)
            scored_opportunities.append((assessment, forecasts, composite_score))
        
        # Sort by composite score (descending)
        scored_opportunities.sort(key=lambda x: x[2], reverse=True)
        
        # Select top N and create RankedOpportunity objects
        ranked_opportunities = []
        for rank, (assessment, forecasts, composite_score) in enumerate(scored_opportunities[:limit], start=1):
            # Extract dimension scores
            dimension_scores = {
                dim_name: score.score
                for dim_name, score in assessment.dimension_scores.items()
            }
            
            # Generate justification
            justification = self.generate_justification(
                opportunity_assessment=assessment,
                forecasts=forecasts,
                rank=rank
            )
            
            ranked_opp = RankedOpportunity(
                rank=rank,
                opportunity_assessment=assessment,
                forecasts=forecasts or {},
                composite_score=composite_score,
                dimension_scores=dimension_scores,
                justification=justification,
                ranking_date=datetime.utcnow()
            )
            
            ranked_opportunities.append(ranked_opp)
            
            logger.info(
                f"Rank {rank}: {assessment.opportunity_title} "
                f"(score: {composite_score:.2f})"
            )
        
        return ranked_opportunities
    
    def score_single_opportunity(
        self,
        opportunity_assessment: OpportunityAssessment,
        forecasts: Optional[Dict[str, MarketForecast]] = None
    ) -> Dict[str, Any]:
        """
        Score a single opportunity and return detailed breakdown.
        
        Args:
            opportunity_assessment: Complete opportunity assessment
            forecasts: Optional forecasts
            
        Returns:
            Dictionary with scoring details
        """
        composite_score = self.calculate_composite_score(
            opportunity_assessment,
            forecasts
        )
        
        justification = self.generate_justification(
            opportunity_assessment,
            forecasts
        )
        
        # Extract dimension scores
        dimension_scores = {
            dim_name: {
                'score': score.score,
                'rationale': score.rationale,
                'confidence': score.confidence
            }
            for dim_name, score in opportunity_assessment.dimension_scores.items()
        }
        
        return {
            'opportunity_id': opportunity_assessment.opportunity_id,
            'opportunity_title': opportunity_assessment.opportunity_title,
            'composite_score': composite_score,
            'dimension_scores': dimension_scores,
            'justification': justification,
            'overall_confidence': opportunity_assessment.confidence,
            'assessment_date': opportunity_assessment.assessment_date.isoformat()
        }
    
    def compare_opportunities(
        self,
        opportunity1: Tuple[OpportunityAssessment, Optional[Dict[str, MarketForecast]]],
        opportunity2: Tuple[OpportunityAssessment, Optional[Dict[str, MarketForecast]]]
    ) -> Dict[str, Any]:
        """
        Compare two opportunities side-by-side.
        
        Args:
            opportunity1: First (assessment, forecasts) tuple
            opportunity2: Second (assessment, forecasts) tuple
            
        Returns:
            Comparison dictionary
        """
        assessment1, forecasts1 = opportunity1
        assessment2, forecasts2 = opportunity2
        
        score1 = self.calculate_composite_score(assessment1, forecasts1)
        score2 = self.calculate_composite_score(assessment2, forecasts2)
        
        comparison = {
            'opportunity1': {
                'id': assessment1.opportunity_id,
                'title': assessment1.opportunity_title,
                'composite_score': score1,
                'market_size': assessment1.market_size.serviceable_obtainable_market,
                'growth_rate': assessment1.growth_rate.projected_growth_rate,
                'competition_score': assessment1.competition_intensity.score,
                'capability_score': assessment1.capability_alignment.score
            },
            'opportunity2': {
                'id': assessment2.opportunity_id,
                'title': assessment2.opportunity_title,
                'composite_score': score2,
                'market_size': assessment2.market_size.serviceable_obtainable_market,
                'growth_rate': assessment2.growth_rate.projected_growth_rate,
                'competition_score': assessment2.competition_intensity.score,
                'capability_score': assessment2.capability_alignment.score
            },
            'winner': assessment1.opportunity_id if score1 > score2 else assessment2.opportunity_id,
            'score_difference': abs(score1 - score2),
            'key_differentiators': []
        }
        
        # Identify key differentiators
        if abs(assessment1.market_size.serviceable_obtainable_market - 
               assessment2.market_size.serviceable_obtainable_market) > 1_000_000:
            comparison['key_differentiators'].append('market_size')
        
        if abs(assessment1.growth_rate.projected_growth_rate - 
               assessment2.growth_rate.projected_growth_rate) > 0.10:
            comparison['key_differentiators'].append('growth_rate')
        
        if abs(assessment1.competition_intensity.score - 
               assessment2.competition_intensity.score) >= 3:
            comparison['key_differentiators'].append('competition')
        
        if abs(assessment1.capability_alignment.score - 
               assessment2.capability_alignment.score) >= 3:
            comparison['key_differentiators'].append('capability_alignment')
        
        return comparison


def create_opportunity_report(
    ranked_opportunities: List[RankedOpportunity],
    include_forecasts: bool = True
) -> Dict[str, Any]:
    """
    Create a comprehensive opportunity report.
    
    Args:
        ranked_opportunities: List of ranked opportunities
        include_forecasts: Whether to include forecast details
        
    Returns:
        Report dictionary
    """
    report = {
        'report_date': datetime.utcnow().isoformat(),
        'total_opportunities_assessed': len(ranked_opportunities),
        'top_opportunities': []
    }
    
    for ranked_opp in ranked_opportunities:
        opp_data = {
            'rank': ranked_opp.rank,
            'opportunity_id': ranked_opp.opportunity_assessment.opportunity_id,
            'title': ranked_opp.opportunity_assessment.opportunity_title,
            'composite_score': ranked_opp.composite_score,
            'dimension_scores': ranked_opp.dimension_scores,
            'justification': ranked_opp.justification,
            'market_size': {
                'tam': ranked_opp.opportunity_assessment.market_size.total_addressable_market,
                'sam': ranked_opp.opportunity_assessment.market_size.serviceable_addressable_market,
                'som': ranked_opp.opportunity_assessment.market_size.serviceable_obtainable_market,
                'currency': ranked_opp.opportunity_assessment.market_size.currency.value
            },
            'growth': {
                'projected_rate': ranked_opp.opportunity_assessment.growth_rate.projected_growth_rate,
                'stage': ranked_opp.opportunity_assessment.growth_rate.growth_stage
            },
            'competition': {
                'competitor_count': ranked_opp.opportunity_assessment.competition_intensity.competitor_count,
                'entry_barriers': ranked_opp.opportunity_assessment.competition_intensity.entry_barriers
            },
            'capability': {
                'score': ranked_opp.opportunity_assessment.capability_alignment.score,
                'time_to_market': ranked_opp.opportunity_assessment.capability_alignment.time_to_market
            }
        }
        
        # Add forecast data if requested
        if include_forecasts and ranked_opp.forecasts:
            opp_data['forecasts'] = {}
            
            if '12_month' in ranked_opp.forecasts:
                forecast_12m = ranked_opp.forecasts['12_month']
                opp_data['forecasts']['12_month'] = {
                    'final_value': forecast_12m.final_value,
                    'growth_multiplier': forecast_12m.final_value / forecast_12m.base_value,
                    'confidence_interval': {
                        'lower': forecast_12m.confidence_intervals.lower_bound,
                        'upper': forecast_12m.confidence_intervals.upper_bound
                    }
                }
            
            if '36_month' in ranked_opp.forecasts:
                forecast_36m = ranked_opp.forecasts['36_month']
                opp_data['forecasts']['36_month'] = {
                    'final_value': forecast_36m.final_value,
                    'growth_multiplier': forecast_36m.final_value / forecast_36m.base_value,
                    'confidence_interval': {
                        'lower': forecast_36m.confidence_intervals.lower_bound,
                        'upper': forecast_36m.confidence_intervals.upper_bound
                    }
                }
        
        report['top_opportunities'].append(opp_data)
    
    return report
