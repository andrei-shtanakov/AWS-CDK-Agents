"""
Tests for opportunity ranking module
"""
import pytest
from datetime import datetime

import sys
import os
parent_path = os.path.join(os.path.dirname(__file__), '..')
if parent_path not in sys.path:
    sys.path.insert(0, parent_path)

from shared.opportunity_ranking import (
    OpportunityRanker,
    RankedOpportunity,
    create_opportunity_report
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
from shared.forecasting import (
    MarketForecast,
    ForecastTimeframe,
    ConfidenceInterval,
    ForecastAssumption
)
from shared.models import Currency


class TestOpportunityRanker:
    """Test OpportunityRanker functionality"""
    
    @pytest.fixture
    def sample_opportunity_assessment(self):
        """Create sample opportunity assessment"""
        market_size = MarketSizeAssessment(
            total_addressable_market=15000000.0,
            serviceable_addressable_market=10000000.0,
            serviceable_obtainable_market=1000000.0,
            currency=Currency.EUR,
            score=8,
            rationale="Strong market",
            data_sources=["insight_001"]
        )
        
        growth_rate = GrowthRateAssessment(
            historical_growth_rate=0.15,
            projected_growth_rate=0.12,
            growth_stage="growth",
            score=8,
            rationale="Strong growth",
            trend_indicators=["ai_toys"]
        )
        
        competition = CompetitionIntensityAssessment(
            competitor_count=5,
            market_concentration=0.3,
            entry_barriers="medium",
            competitive_advantage_potential="high",
            score=7,
            rationale="Moderate competition",
            key_competitors=["LEGO"]
        )
        
        capability = CapabilityAlignmentAssessment(
            technical_feasibility=0.8,
            resource_availability=0.7,
            strategic_fit=0.9,
            time_to_market="medium",
            score=8,
            rationale="Good fit",
            required_capabilities=["ai"],
            existing_capabilities=["design"]
        )
        
        dimension_scores = {
            AssessmentDimension.MARKET_SIZE.value: OpportunityScore(
                dimension=AssessmentDimension.MARKET_SIZE,
                score=8,
                rationale="Strong",
                confidence=0.8
            ),
            AssessmentDimension.GROWTH_RATE.value: OpportunityScore(
                dimension=AssessmentDimension.GROWTH_RATE,
                score=8,
                rationale="Strong",
                confidence=0.7
            ),
            AssessmentDimension.COMPETITION_INTENSITY.value: OpportunityScore(
                dimension=AssessmentDimension.COMPETITION_INTENSITY,
                score=7,
                rationale="Moderate",
                confidence=0.8
            ),
            AssessmentDimension.CAPABILITY_ALIGNMENT.value: OpportunityScore(
                dimension=AssessmentDimension.CAPABILITY_ALIGNMENT,
                score=8,
                rationale="Good",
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
    
    def test_calculate_composite_score_without_forecast(self, sample_opportunity_assessment):
        """Test composite score calculation without forecasts"""
        ranker = OpportunityRanker()
        
        score = ranker.calculate_composite_score(
            opportunity_assessment=sample_opportunity_assessment,
            forecasts=None
        )
        
        assert 0.0 <= score <= 10.0
        # Should be close to the assessment's composite score
        assert abs(score - sample_opportunity_assessment.composite_score) < 0.5
    
    def test_generate_justification(self, sample_opportunity_assessment):
        """Test justification generation"""
        ranker = OpportunityRanker()
        
        justification = ranker.generate_justification(
            opportunity_assessment=sample_opportunity_assessment,
            forecasts=None,
            rank=1
        )
        
        assert isinstance(justification, str)
        assert len(justification) > 0
        assert "Test Opportunity" in justification
        assert "Ranked #1" in justification
    
    def test_score_single_opportunity(self, sample_opportunity_assessment):
        """Test scoring a single opportunity"""
        ranker = OpportunityRanker()
        
        scoring = ranker.score_single_opportunity(
            opportunity_assessment=sample_opportunity_assessment,
            forecasts=None
        )
        
        assert isinstance(scoring, dict)
        assert "opportunity_id" in scoring
        assert "composite_score" in scoring
        assert "dimension_scores" in scoring
        assert "justification" in scoring
        assert 0.0 <= scoring["composite_score"] <= 10.0
    
    def test_rank_opportunities(self):
        """Test ranking multiple opportunities"""
        ranker = OpportunityRanker()
        
        # Create multiple opportunities with different scores
        opportunities = []
        for i in range(5):
            score = 5 + i  # Scores from 5 to 9
            
            market_size = MarketSizeAssessment(
                total_addressable_market=10000000.0,
                serviceable_addressable_market=5000000.0,
                serviceable_obtainable_market=500000.0,
                currency=Currency.EUR,
                score=score,
                rationale=f"Score {score}",
                data_sources=[]
            )
            
            growth_rate = GrowthRateAssessment(
                historical_growth_rate=0.1,
                projected_growth_rate=0.1,
                growth_stage="growth",
                score=score,
                rationale=f"Score {score}",
                trend_indicators=[]
            )
            
            competition = CompetitionIntensityAssessment(
                competitor_count=5,
                market_concentration=0.3,
                entry_barriers="medium",
                competitive_advantage_potential="medium",
                score=score,
                rationale=f"Score {score}",
                key_competitors=[]
            )
            
            capability = CapabilityAlignmentAssessment(
                technical_feasibility=0.7,
                resource_availability=0.7,
                strategic_fit=0.7,
                time_to_market="medium",
                score=score,
                rationale=f"Score {score}",
                required_capabilities=[],
                existing_capabilities=[]
            )
            
            dimension_scores = {
                AssessmentDimension.MARKET_SIZE.value: OpportunityScore(
                    dimension=AssessmentDimension.MARKET_SIZE,
                    score=score,
                    rationale=f"Score {score}",
                    confidence=0.8
                ),
                AssessmentDimension.GROWTH_RATE.value: OpportunityScore(
                    dimension=AssessmentDimension.GROWTH_RATE,
                    score=score,
                    rationale=f"Score {score}",
                    confidence=0.8
                ),
                AssessmentDimension.COMPETITION_INTENSITY.value: OpportunityScore(
                    dimension=AssessmentDimension.COMPETITION_INTENSITY,
                    score=score,
                    rationale=f"Score {score}",
                    confidence=0.8
                ),
                AssessmentDimension.CAPABILITY_ALIGNMENT.value: OpportunityScore(
                    dimension=AssessmentDimension.CAPABILITY_ALIGNMENT,
                    score=score,
                    rationale=f"Score {score}",
                    confidence=0.8
                )
            }
            
            assessment = OpportunityAssessment(
                opportunity_id=f"opp_{i}",
                opportunity_title=f"Opportunity {i}",
                market_size=market_size,
                growth_rate=growth_rate,
                competition_intensity=competition,
                capability_alignment=capability,
                composite_score=float(score),
                dimension_scores=dimension_scores,
                assessment_date=datetime.utcnow(),
                confidence=0.8
            )
            
            opportunities.append((assessment, None))
        
        # Rank opportunities
        ranked = ranker.rank_opportunities(opportunities, limit=3)
        
        assert len(ranked) == 3
        
        # Verify ranking order (highest scores first)
        for i in range(len(ranked) - 1):
            assert ranked[i].composite_score >= ranked[i+1].composite_score
        
        # Verify rank numbers
        for i, ranked_opp in enumerate(ranked, start=1):
            assert ranked_opp.rank == i
            assert isinstance(ranked_opp, RankedOpportunity)
    
    def test_compare_opportunities(self):
        """Test comparing two opportunities"""
        ranker = OpportunityRanker()
        
        # Create two opportunities with different scores
        def create_assessment(opp_id, title, score):
            market_size = MarketSizeAssessment(
                total_addressable_market=10000000.0,
                serviceable_addressable_market=5000000.0,
                serviceable_obtainable_market=500000.0,
                currency=Currency.EUR,
                score=score,
                rationale="Test",
                data_sources=[]
            )
            
            growth_rate = GrowthRateAssessment(
                historical_growth_rate=0.1,
                projected_growth_rate=0.1,
                growth_stage="growth",
                score=score,
                rationale="Test",
                trend_indicators=[]
            )
            
            competition = CompetitionIntensityAssessment(
                competitor_count=5,
                market_concentration=0.3,
                entry_barriers="medium",
                competitive_advantage_potential="medium",
                score=score,
                rationale="Test",
                key_competitors=[]
            )
            
            capability = CapabilityAlignmentAssessment(
                technical_feasibility=0.7,
                resource_availability=0.7,
                strategic_fit=0.7,
                time_to_market="medium",
                score=score,
                rationale="Test",
                required_capabilities=[],
                existing_capabilities=[]
            )
            
            dimension_scores = {
                dim.value: OpportunityScore(
                    dimension=dim,
                    score=score,
                    rationale="Test",
                    confidence=0.8
                )
                for dim in AssessmentDimension
            }
            
            return OpportunityAssessment(
                opportunity_id=opp_id,
                opportunity_title=title,
                market_size=market_size,
                growth_rate=growth_rate,
                competition_intensity=competition,
                capability_alignment=capability,
                composite_score=float(score),
                dimension_scores=dimension_scores,
                assessment_date=datetime.utcnow(),
                confidence=0.8
            )
        
        opp1 = create_assessment("opp_1", "Opportunity 1", 8)
        opp2 = create_assessment("opp_2", "Opportunity 2", 6)
        
        comparison = ranker.compare_opportunities(
            opportunity1=(opp1, None),
            opportunity2=(opp2, None)
        )
        
        assert isinstance(comparison, dict)
        assert "opportunity1" in comparison
        assert "opportunity2" in comparison
        assert "winner" in comparison
        assert "score_difference" in comparison
        assert comparison["winner"] == "opp_1"  # Higher score wins


def test_create_opportunity_report():
    """Test opportunity report creation"""
    # Create a simple ranked opportunity
    market_size = MarketSizeAssessment(
        total_addressable_market=10000000.0,
        serviceable_addressable_market=5000000.0,
        serviceable_obtainable_market=500000.0,
        currency=Currency.EUR,
        score=8,
        rationale="Test",
        data_sources=[]
    )
    
    growth_rate = GrowthRateAssessment(
        historical_growth_rate=0.1,
        projected_growth_rate=0.1,
        growth_stage="growth",
        score=8,
        rationale="Test",
        trend_indicators=[]
    )
    
    competition = CompetitionIntensityAssessment(
        competitor_count=5,
        market_concentration=0.3,
        entry_barriers="medium",
        competitive_advantage_potential="medium",
        score=7,
        rationale="Test",
        key_competitors=[]
    )
    
    capability = CapabilityAlignmentAssessment(
        technical_feasibility=0.7,
        resource_availability=0.7,
        strategic_fit=0.7,
        time_to_market="medium",
        score=8,
        rationale="Test",
        required_capabilities=[],
        existing_capabilities=[]
    )
    
    dimension_scores = {
        dim.value: OpportunityScore(
            dimension=dim,
            score=8,
            rationale="Test",
            confidence=0.8
        )
        for dim in AssessmentDimension
    }
    
    assessment = OpportunityAssessment(
        opportunity_id="opp_1",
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
    
    ranked_opp = RankedOpportunity(
        rank=1,
        opportunity_assessment=assessment,
        forecasts={},
        composite_score=7.8,
        dimension_scores={dim.value: 8 for dim in AssessmentDimension},
        justification="Test justification",
        ranking_date=datetime.utcnow()
    )
    
    report = create_opportunity_report([ranked_opp], include_forecasts=False)
    
    assert isinstance(report, dict)
    assert "report_date" in report
    assert "total_opportunities_assessed" in report
    assert "top_opportunities" in report
    assert len(report["top_opportunities"]) == 1
    assert report["top_opportunities"][0]["rank"] == 1


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
