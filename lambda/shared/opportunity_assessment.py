"""
Opportunity Assessment Module

This module provides functionality for assessing market opportunities,
including market size calculation, growth rate estimation, competition
intensity scoring, and capability alignment assessment.
"""

from datetime import datetime
from typing import List, Dict, Any, Optional, Tuple
from dataclasses import dataclass
from enum import Enum
import logging

from .models import Trend, CompetitorData, Insight, Currency

logger = logging.getLogger(__name__)


class AssessmentDimension(str, Enum):
    """Opportunity assessment dimensions"""
    MARKET_SIZE = "market_size"
    GROWTH_RATE = "growth_rate"
    COMPETITION_INTENSITY = "competition_intensity"
    CAPABILITY_ALIGNMENT = "capability_alignment"


@dataclass
class OpportunityScore:
    """Score for a single assessment dimension"""
    dimension: AssessmentDimension
    score: int  # 1-10 scale
    rationale: str
    confidence: float  # 0.0-1.0
    
    def __post_init__(self):
        """Validate score bounds"""
        if not 1 <= self.score <= 10:
            raise ValueError(f"Score must be between 1 and 10, got {self.score}")
        if not 0.0 <= self.confidence <= 1.0:
            raise ValueError(f"Confidence must be between 0.0 and 1.0, got {self.confidence}")


@dataclass
class MarketSizeAssessment:
    """Market size assessment results"""
    total_addressable_market: float  # TAM in currency units
    serviceable_addressable_market: float  # SAM in currency units
    serviceable_obtainable_market: float  # SOM in currency units
    currency: Currency
    score: int  # 1-10 scale
    rationale: str
    data_sources: List[str]


@dataclass
class GrowthRateAssessment:
    """Growth rate assessment results"""
    historical_growth_rate: float  # Annual growth rate (e.g., 0.15 = 15%)
    projected_growth_rate: float  # Projected annual growth rate
    growth_stage: str  # "emerging", "growth", "mature", "declining"
    score: int  # 1-10 scale
    rationale: str
    trend_indicators: List[str]


@dataclass
class CompetitionIntensityAssessment:
    """Competition intensity assessment results"""
    competitor_count: int
    market_concentration: float  # 0.0-1.0, higher = more concentrated
    entry_barriers: str  # "low", "medium", "high"
    competitive_advantage_potential: str  # "low", "medium", "high"
    score: int  # 1-10 scale (higher = less intense competition)
    rationale: str
    key_competitors: List[str]


@dataclass
class CapabilityAlignmentAssessment:
    """Capability alignment assessment results"""
    technical_feasibility: float  # 0.0-1.0
    resource_availability: float  # 0.0-1.0
    strategic_fit: float  # 0.0-1.0
    time_to_market: str  # "short", "medium", "long"
    score: int  # 1-10 scale
    rationale: str
    required_capabilities: List[str]
    existing_capabilities: List[str]


@dataclass
class OpportunityAssessment:
    """Complete opportunity assessment"""
    opportunity_id: str
    opportunity_title: str
    market_size: MarketSizeAssessment
    growth_rate: GrowthRateAssessment
    competition_intensity: CompetitionIntensityAssessment
    capability_alignment: CapabilityAlignmentAssessment
    composite_score: float  # Weighted average of dimension scores
    dimension_scores: Dict[str, OpportunityScore]
    assessment_date: datetime
    confidence: float  # Overall confidence 0.0-1.0


class OpportunityAssessor:
    """
    Assesses market opportunities across multiple dimensions.
    """
    
    def __init__(
        self,
        company_capabilities: Optional[List[str]] = None,
        dimension_weights: Optional[Dict[AssessmentDimension, float]] = None
    ):
        """
        Initialize opportunity assessor.
        
        Args:
            company_capabilities: List of company capabilities for alignment assessment
            dimension_weights: Weights for each dimension in composite scoring
        """
        self.company_capabilities = company_capabilities or [
            "educational_toy_design",
            "premium_manufacturing",
            "european_distribution",
            "stem_education_expertise"
        ]
        
        # Default weights for composite scoring
        self.dimension_weights = dimension_weights or {
            AssessmentDimension.MARKET_SIZE: 0.30,
            AssessmentDimension.GROWTH_RATE: 0.30,
            AssessmentDimension.COMPETITION_INTENSITY: 0.20,
            AssessmentDimension.CAPABILITY_ALIGNMENT: 0.20
        }
    
    def assess_market_size(
        self,
        insight: Insight,
        trends: List[Trend],
        competitors: List[CompetitorData]
    ) -> MarketSizeAssessment:
        """
        Calculate market size and score the opportunity.
        
        Args:
            insight: Insight object with market size estimate
            trends: Related market trends
            competitors: Competitor data
            
        Returns:
            MarketSizeAssessment with TAM, SAM, SOM and score
        """
        logger.info(f"Assessing market size for: {insight.title}")
        
        # Extract base market size from insight
        base_market_size = insight.market_size_estimate.value
        currency = insight.market_size_estimate.currency
        
        # Calculate TAM (Total Addressable Market)
        # Use trend data to estimate total market
        tam = base_market_size * 1.5  # Assume insight captures ~67% of TAM
        
        # Calculate SAM (Serviceable Addressable Market)
        # Based on geographic focus and target demographics
        geographic_factor = len(insight.target_market.geographic_focus) / 10.0
        geographic_factor = min(geographic_factor, 1.0)
        sam = tam * geographic_factor
        
        # Calculate SOM (Serviceable Obtainable Market)
        # Realistic market share we can capture (5-15% depending on competition)
        competitor_count = len(competitors)
        market_share_potential = max(0.05, min(0.15, 0.20 - (competitor_count * 0.01)))
        som = sam * market_share_potential
        
        # Score market size (1-10 scale)
        # Based on SOM value
        if som >= 5_000_000:
            score = 10
        elif som >= 2_000_000:
            score = 8
        elif som >= 1_000_000:
            score = 6
        elif som >= 500_000:
            score = 4
        else:
            score = 2
        
        rationale = (
            f"TAM: €{tam:,.0f}, SAM: €{sam:,.0f}, SOM: €{som:,.0f}. "
            f"Market size score based on obtainable market potential. "
            f"Geographic coverage: {len(insight.target_market.geographic_focus)} regions."
        )
        
        data_sources = [
            f"insight_{insight.insight_id}",
            *[f"trend_{t.trend_id}" for t in trends[:3]]
        ]
        
        return MarketSizeAssessment(
            total_addressable_market=tam,
            serviceable_addressable_market=sam,
            serviceable_obtainable_market=som,
            currency=currency,
            score=score,
            rationale=rationale,
            data_sources=data_sources
        )
    
    def estimate_growth_rate(
        self,
        trends: List[Trend],
        competitors: List[CompetitorData]
    ) -> GrowthRateAssessment:
        """
        Estimate market growth rate based on trends.
        
        Args:
            trends: Market trends data
            competitors: Competitor data
            
        Returns:
            GrowthRateAssessment with growth rates and score
        """
        logger.info("Estimating growth rate")
        
        # Calculate average growth rate from trends
        if trends:
            avg_growth_rate = sum(t.growth_rate for t in trends) / len(trends)
        else:
            avg_growth_rate = 0.05  # Default 5% growth
        
        # Historical growth rate (use trend data)
        historical_growth_rate = avg_growth_rate
        
        # Project future growth (slightly conservative)
        projected_growth_rate = avg_growth_rate * 0.9
        
        # Determine growth stage
        if projected_growth_rate >= 0.20:
            growth_stage = "emerging"
            score = 10
        elif projected_growth_rate >= 0.10:
            growth_stage = "growth"
            score = 8
        elif projected_growth_rate >= 0.05:
            growth_stage = "mature"
            score = 5
        elif projected_growth_rate >= 0.0:
            growth_stage = "mature"
            score = 3
        else:
            growth_stage = "declining"
            score = 1
        
        rationale = (
            f"Historical growth: {historical_growth_rate*100:.1f}%, "
            f"Projected growth: {projected_growth_rate*100:.1f}%. "
            f"Market is in {growth_stage} stage based on trend analysis."
        )
        
        trend_indicators = [t.topic for t in trends[:5]]
        
        return GrowthRateAssessment(
            historical_growth_rate=historical_growth_rate,
            projected_growth_rate=projected_growth_rate,
            growth_stage=growth_stage,
            score=score,
            rationale=rationale,
            trend_indicators=trend_indicators
        )
    
    def calculate_competition_intensity(
        self,
        competitors: List[CompetitorData],
        insight: Insight
    ) -> CompetitionIntensityAssessment:
        """
        Calculate competition intensity score.
        
        Args:
            competitors: Competitor data
            insight: Insight with competitor gap analysis
            
        Returns:
            CompetitionIntensityAssessment with intensity score
        """
        logger.info("Calculating competition intensity")
        
        competitor_count = len(competitors)
        
        # Calculate market concentration (simplified Herfindahl index)
        # Assume equal market share for simplicity
        if competitor_count > 0:
            market_concentration = sum([(1.0/competitor_count)**2 for _ in range(competitor_count)])
        else:
            market_concentration = 0.0
        
        # Determine entry barriers based on competitor count and market concentration
        if competitor_count < 5 and market_concentration < 0.3:
            entry_barriers = "low"
            competitive_advantage_potential = "high"
            score = 8
        elif competitor_count < 10 and market_concentration < 0.5:
            entry_barriers = "medium"
            competitive_advantage_potential = "medium"
            score = 6
        else:
            entry_barriers = "high"
            competitive_advantage_potential = "low"
            score = 3
        
        # Adjust score based on identified gaps
        gap_count = len(insight.supporting_data.competitor_gaps)
        if gap_count > 3:
            score = min(10, score + 2)
            competitive_advantage_potential = "high"
        
        rationale = (
            f"{competitor_count} competitors identified. "
            f"Market concentration: {market_concentration:.2f}. "
            f"Entry barriers: {entry_barriers}. "
            f"Competitive advantage potential: {competitive_advantage_potential}."
        )
        
        key_competitors = [c.name for c in competitors[:5]]
        
        return CompetitionIntensityAssessment(
            competitor_count=competitor_count,
            market_concentration=market_concentration,
            entry_barriers=entry_barriers,
            competitive_advantage_potential=competitive_advantage_potential,
            score=score,
            rationale=rationale,
            key_competitors=key_competitors
        )
    
    def assess_capability_alignment(
        self,
        insight: Insight,
        required_capabilities: Optional[List[str]] = None
    ) -> CapabilityAlignmentAssessment:
        """
        Assess alignment with company capabilities.
        
        Args:
            insight: Insight object
            required_capabilities: Optional list of required capabilities
            
        Returns:
            CapabilityAlignmentAssessment with alignment score
        """
        logger.info("Assessing capability alignment")
        
        # Extract required capabilities from insight recommendations
        if required_capabilities is None:
            required_capabilities = []
            for rec in insight.recommendations:
                # Extract capability keywords from recommendations
                action_lower = rec.action.lower()
                if "ai" in action_lower or "machine learning" in action_lower:
                    required_capabilities.append("ai_integration")
                if "sensor" in action_lower or "iot" in action_lower:
                    required_capabilities.append("sensor_technology")
                if "app" in action_lower or "digital" in action_lower:
                    required_capabilities.append("digital_platform")
                if "partner" in action_lower:
                    required_capabilities.append("partnership_management")
        
        # Default required capabilities if none extracted
        if not required_capabilities:
            required_capabilities = ["product_design", "manufacturing", "distribution"]
        
        # Calculate alignment scores
        # Technical feasibility
        tech_overlap = len(set(required_capabilities) & set(self.company_capabilities))
        technical_feasibility = tech_overlap / max(len(required_capabilities), 1)
        
        # Resource availability (based on recommendations and costs)
        high_cost_recs = sum(
            1 for rec in insight.recommendations
            if rec.estimated_cost and "€100" in rec.estimated_cost
        )
        resource_availability = max(0.3, 1.0 - (high_cost_recs * 0.2))
        
        # Strategic fit (based on target market alignment)
        # Check if target market aligns with company focus
        target_age = insight.target_market.age_group
        strategic_fit = 0.8 if "8-14" in target_age or "5-12" in target_age else 0.6
        
        # Determine time to market
        high_priority_count = sum(
            1 for rec in insight.recommendations
            if rec.priority.lower() == "high"
        )
        if high_priority_count >= 3:
            time_to_market = "long"
            time_score = 5
        elif high_priority_count >= 2:
            time_to_market = "medium"
            time_score = 7
        else:
            time_to_market = "short"
            time_score = 9
        
        # Calculate overall capability alignment score
        alignment_avg = (technical_feasibility + resource_availability + strategic_fit) / 3.0
        score = int(alignment_avg * 10)
        score = max(1, min(10, score))
        
        # Adjust for time to market
        score = int((score + time_score) / 2)
        
        rationale = (
            f"Technical feasibility: {technical_feasibility:.2f}, "
            f"Resource availability: {resource_availability:.2f}, "
            f"Strategic fit: {strategic_fit:.2f}. "
            f"Time to market: {time_to_market}."
        )
        
        return CapabilityAlignmentAssessment(
            technical_feasibility=technical_feasibility,
            resource_availability=resource_availability,
            strategic_fit=strategic_fit,
            time_to_market=time_to_market,
            score=score,
            rationale=rationale,
            required_capabilities=required_capabilities,
            existing_capabilities=self.company_capabilities
        )
    
    def assess_opportunity(
        self,
        insight: Insight,
        trends: List[Trend],
        competitors: List[CompetitorData]
    ) -> OpportunityAssessment:
        """
        Perform complete opportunity assessment across all dimensions.
        
        Args:
            insight: Insight to assess
            trends: Related market trends
            competitors: Competitor data
            
        Returns:
            Complete OpportunityAssessment
        """
        logger.info(f"Performing complete opportunity assessment for: {insight.title}")
        
        # Assess each dimension
        market_size = self.assess_market_size(insight, trends, competitors)
        growth_rate = self.estimate_growth_rate(trends, competitors)
        competition = self.calculate_competition_intensity(competitors, insight)
        capability = self.assess_capability_alignment(insight)
        
        # Create dimension scores
        dimension_scores = {
            AssessmentDimension.MARKET_SIZE.value: OpportunityScore(
                dimension=AssessmentDimension.MARKET_SIZE,
                score=market_size.score,
                rationale=market_size.rationale,
                confidence=insight.market_size_estimate.confidence
            ),
            AssessmentDimension.GROWTH_RATE.value: OpportunityScore(
                dimension=AssessmentDimension.GROWTH_RATE,
                score=growth_rate.score,
                rationale=growth_rate.rationale,
                confidence=0.7  # Default confidence for growth estimates
            ),
            AssessmentDimension.COMPETITION_INTENSITY.value: OpportunityScore(
                dimension=AssessmentDimension.COMPETITION_INTENSITY,
                score=competition.score,
                rationale=competition.rationale,
                confidence=0.8  # Higher confidence for competition analysis
            ),
            AssessmentDimension.CAPABILITY_ALIGNMENT.value: OpportunityScore(
                dimension=AssessmentDimension.CAPABILITY_ALIGNMENT,
                score=capability.score,
                rationale=capability.rationale,
                confidence=0.9  # High confidence for internal assessment
            )
        }
        
        # Calculate composite score (weighted average)
        composite_score = sum(
            dimension_scores[dim.value].score * weight
            for dim, weight in self.dimension_weights.items()
        )
        
        # Calculate overall confidence (weighted average)
        overall_confidence = sum(
            dimension_scores[dim.value].confidence * weight
            for dim, weight in self.dimension_weights.items()
        )
        
        opportunity_id = f"opp_{insight.insight_id}"
        
        return OpportunityAssessment(
            opportunity_id=opportunity_id,
            opportunity_title=insight.title,
            market_size=market_size,
            growth_rate=growth_rate,
            competition_intensity=competition,
            capability_alignment=capability,
            composite_score=composite_score,
            dimension_scores=dimension_scores,
            assessment_date=datetime.utcnow(),
            confidence=overall_confidence
        )
