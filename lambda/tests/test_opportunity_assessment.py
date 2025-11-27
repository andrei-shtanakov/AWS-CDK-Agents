"""
Tests for opportunity assessment module
"""
import pytest
from datetime import datetime
from decimal import Decimal

import sys
import os
parent_path = os.path.join(os.path.dirname(__file__), '..')
if parent_path not in sys.path:
    sys.path.insert(0, parent_path)

from shared.opportunity_assessment import (
    OpportunityAssessor,
    OpportunityScore,
    AssessmentDimension,
    MarketSizeAssessment,
    GrowthRateAssessment,
    CompetitionIntensityAssessment,
    CapabilityAlignmentAssessment
)
from shared.models import (
    Insight, Trend, CompetitorData, Product, PriceChange,
    TargetMarket, MarketSizeEstimate, SupportingData,
    Currency, SentimentDistribution
)


class TestOpportunityScore:
    """Test OpportunityScore validation"""
    
    def test_valid_score(self):
        """Test creating valid opportunity score"""
        score = OpportunityScore(
            dimension=AssessmentDimension.MARKET_SIZE,
            score=8,
            rationale="Strong market potential",
            confidence=0.85
        )
        assert score.score == 8
        assert score.confidence == 0.85
    
    def test_score_bounds_validation(self):
        """Test score must be between 1 and 10"""
        with pytest.raises(ValueError):
            OpportunityScore(
                dimension=AssessmentDimension.MARKET_SIZE,
                score=0,  # Too low
                rationale="Test",
                confidence=0.8
            )
        
        with pytest.raises(ValueError):
            OpportunityScore(
                dimension=AssessmentDimension.MARKET_SIZE,
                score=11,  # Too high
                rationale="Test",
                confidence=0.8
            )
    
    def test_confidence_bounds_validation(self):
        """Test confidence must be between 0 and 1"""
        with pytest.raises(ValueError):
            OpportunityScore(
                dimension=AssessmentDimension.MARKET_SIZE,
                score=5,
                rationale="Test",
                confidence=1.5  # Too high
            )


class TestOpportunityAssessor:
    """Test OpportunityAssessor functionality"""
    
    @pytest.fixture
    def sample_insight(self):
        """Create sample insight for testing"""
        return Insight(
            insight_id="ins_test_001",
            type="product_opportunity",
            title="AI-Powered Learning Blocks",
            description="Educational blocks with AI integration",
            target_market=TargetMarket(
                segment="Tech-savvy parents",
                age_group="8-14",
                income_level="upper-middle",
                geographic_focus=["DE", "FR", "UK"]
            ),
            market_size_estimate=MarketSizeEstimate(
                value=10000000.0,
                currency=Currency.EUR,
                timeframe="annual",
                confidence=0.75
            ),
            confidence_score=85,
            supporting_data=SupportingData(
                trends=["trend_001", "trend_002"],
                competitor_gaps=["lego_gap", "playmobil_gap"],
                customer_requests=[]
            ),
            recommendations=[],
            risks=[],
            generated_at=datetime.utcnow(),
            generated_by="test",
            model_used="test_model"
        )
    
    @pytest.fixture
    def sample_trends(self):
        """Create sample trends for testing"""
        return [
            Trend(
                trend_id="trend_001",
                topic="AI toys",
                category="technology",
                date=datetime.utcnow(),
                sentiment_score=0.8,
                sentiment_distribution=SentimentDistribution(
                    positive=0.7,
                    neutral=0.2,
                    negative=0.1
                ),
                mention_count=1000,
                growth_rate=0.25,
                related_keywords=["ai", "learning", "adaptive"],
                data_sources=["twitter", "instagram"],
                geographic_distribution={"DE": 0.4, "FR": 0.3, "UK": 0.3},
                age_group_interest={"25-34": 0.5, "35-44": 0.5},
                confidence=0.85,
                sample_mentions=[]
            )
        ]
    
    @pytest.fixture
    def sample_competitors(self):
        """Create sample competitors for testing"""
        return [
            CompetitorData(
                competitor_id="lego",
                name="LEGO",
                website="lego.com",
                snapshot_timestamp=datetime.utcnow(),
                products=[],
                pricing_changes=[],
                scrape_status="success"
            ),
            CompetitorData(
                competitor_id="playmobil",
                name="Playmobil",
                website="playmobil.com",
                snapshot_timestamp=datetime.utcnow(),
                products=[],
                pricing_changes=[],
                scrape_status="success"
            )
        ]
    
    def test_assess_market_size(self, sample_insight, sample_trends, sample_competitors):
        """Test market size assessment"""
        assessor = OpportunityAssessor()
        
        market_size = assessor.assess_market_size(
            insight=sample_insight,
            trends=sample_trends,
            competitors=sample_competitors
        )
        
        assert isinstance(market_size, MarketSizeAssessment)
        assert market_size.total_addressable_market > 0
        assert market_size.serviceable_addressable_market > 0
        assert market_size.serviceable_obtainable_market > 0
        assert market_size.serviceable_obtainable_market <= market_size.serviceable_addressable_market
        assert market_size.serviceable_addressable_market <= market_size.total_addressable_market
        assert 1 <= market_size.score <= 10
        assert market_size.currency == Currency.EUR
    
    def test_estimate_growth_rate(self, sample_trends, sample_competitors):
        """Test growth rate estimation"""
        assessor = OpportunityAssessor()
        
        growth_rate = assessor.estimate_growth_rate(
            trends=sample_trends,
            competitors=sample_competitors
        )
        
        assert isinstance(growth_rate, GrowthRateAssessment)
        assert growth_rate.historical_growth_rate > 0
        assert growth_rate.projected_growth_rate > 0
        assert growth_rate.growth_stage in ["emerging", "growth", "mature", "declining"]
        assert 1 <= growth_rate.score <= 10
    
    def test_calculate_competition_intensity(self, sample_competitors, sample_insight):
        """Test competition intensity calculation"""
        assessor = OpportunityAssessor()
        
        competition = assessor.calculate_competition_intensity(
            competitors=sample_competitors,
            insight=sample_insight
        )
        
        assert isinstance(competition, CompetitionIntensityAssessment)
        assert competition.competitor_count == len(sample_competitors)
        assert 0.0 <= competition.market_concentration <= 1.0
        assert competition.entry_barriers in ["low", "medium", "high"]
        assert 1 <= competition.score <= 10
    
    def test_assess_capability_alignment(self, sample_insight):
        """Test capability alignment assessment"""
        assessor = OpportunityAssessor()
        
        capability = assessor.assess_capability_alignment(
            insight=sample_insight
        )
        
        assert isinstance(capability, CapabilityAlignmentAssessment)
        assert 0.0 <= capability.technical_feasibility <= 1.0
        assert 0.0 <= capability.resource_availability <= 1.0
        assert 0.0 <= capability.strategic_fit <= 1.0
        assert capability.time_to_market in ["short", "medium", "long"]
        assert 1 <= capability.score <= 10
    
    def test_assess_opportunity_complete(self, sample_insight, sample_trends, sample_competitors):
        """Test complete opportunity assessment"""
        assessor = OpportunityAssessor()
        
        assessment = assessor.assess_opportunity(
            insight=sample_insight,
            trends=sample_trends,
            competitors=sample_competitors
        )
        
        # Verify all dimensions are assessed
        assert assessment.opportunity_id.startswith("opp_")
        assert assessment.opportunity_title == sample_insight.title
        assert assessment.market_size is not None
        assert assessment.growth_rate is not None
        assert assessment.competition_intensity is not None
        assert assessment.capability_alignment is not None
        
        # Verify composite score
        assert 0.0 <= assessment.composite_score <= 10.0
        
        # Verify dimension scores
        assert len(assessment.dimension_scores) == 4
        for dim_name, score in assessment.dimension_scores.items():
            assert isinstance(score, OpportunityScore)
            assert 1 <= score.score <= 10
            assert 0.0 <= score.confidence <= 1.0
        
        # Verify overall confidence
        assert 0.0 <= assessment.confidence <= 1.0


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
