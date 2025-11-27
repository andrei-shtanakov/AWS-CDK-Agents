"""
Unit tests for data models.

Tests basic validation, serialization, and deserialization of data models.
"""

import pytest
from datetime import datetime
from decimal import Decimal

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from shared.models import (
    Product, CompetitorData, Trend, Insight, Report,
    Currency, SentimentDistribution, TargetMarket,
    MarketSizeEstimate, SupportingData, DateRange,
    PriceChange, Recommendation, Risk, ReportSummary
)


class TestProduct:
    """Test Product model"""
    
    def test_product_creation(self):
        """Test creating a valid product"""
        product = Product(
            product_id="test_001",
            name="Test Product",
            price=99.99,
            currency=Currency.EUR,
            age_range="8-12",
            category="construction",
            features=["feature1", "feature2"],
            url="https://example.com/product"
        )
        
        assert product.product_id == "test_001"
        assert product.name == "Test Product"
        assert product.price == 99.99
        assert product.currency == Currency.EUR
        assert len(product.features) == 2
    
    def test_product_validation_negative_price(self):
        """Test that negative prices are rejected"""
        with pytest.raises(ValueError):
            Product(
                product_id="test_001",
                name="Test Product",
                price=-10.0,
                age_range="8-12",
                category="construction",
                url="https://example.com/product"
            )
    
    def test_product_serialization(self):
        """Test product serialization to DynamoDB format"""
        product = Product(
            product_id="test_001",
            name="Test Product",
            price=99.99,
            age_range="8-12",
            category="construction",
            url="https://example.com/product"
        )
        
        data = product.to_dynamodb()
        assert 'product_id' in data
        assert 'first_seen' in data
        assert isinstance(data['first_seen'], str)
    
    def test_product_deserialization(self):
        """Test product deserialization from DynamoDB format"""
        data = {
            'product_id': 'test_001',
            'name': 'Test Product',
            'price': 99.99,
            'currency': 'EUR',
            'age_range': '8-12',
            'category': 'construction',
            'features': ['feature1'],
            'url': 'https://example.com/product',
            'first_seen': '2025-11-26T10:00:00',
            'last_updated': '2025-11-26T10:00:00'
        }
        
        product = Product.from_dynamodb(data)
        assert product.product_id == 'test_001'
        assert isinstance(product.first_seen, datetime)


class TestCompetitorData:
    """Test CompetitorData model"""
    
    def test_competitor_creation(self):
        """Test creating valid competitor data"""
        competitor = CompetitorData(
            competitor_id="lego",
            name="LEGO Group",
            website="lego.com",
            products=[],
            pricing_changes=[]
        )
        
        assert competitor.competitor_id == "lego"
        assert competitor.name == "LEGO Group"
        assert competitor.scrape_status == "success"
    
    def test_competitor_with_products(self):
        """Test competitor with products"""
        product = Product(
            product_id="lego_001",
            name="LEGO Technic",
            price=149.99,
            age_range="10-16",
            category="construction",
            url="https://lego.com/product"
        )
        
        competitor = CompetitorData(
            competitor_id="lego",
            name="LEGO Group",
            website="lego.com",
            products=[product]
        )
        
        assert len(competitor.products) == 1
        assert competitor.products[0].name == "LEGO Technic"
    
    def test_competitor_serialization(self):
        """Test competitor serialization with DynamoDB keys"""
        competitor = CompetitorData(
            competitor_id="lego",
            name="LEGO Group",
            website="lego.com"
        )
        
        data = competitor.to_dynamodb()
        assert data['PK'] == 'COMPETITOR#lego'
        assert data['SK'].startswith('SNAPSHOT#')


class TestTrend:
    """Test Trend model"""
    
    def test_trend_creation(self):
        """Test creating a valid trend"""
        sentiment_dist = SentimentDistribution(
            positive=0.7,
            neutral=0.2,
            negative=0.1
        )
        
        trend = Trend(
            trend_id="trend_001",
            topic="sustainable materials",
            category="sustainability",
            sentiment_score=0.85,
            sentiment_distribution=sentiment_dist,
            mention_count=1247,
            growth_rate=0.34,
            confidence=0.92
        )
        
        assert trend.trend_id == "trend_001"
        assert trend.sentiment_score == 0.85
        assert trend.confidence == 0.92
    
    def test_trend_sentiment_validation(self):
        """Test sentiment score validation"""
        sentiment_dist = SentimentDistribution(
            positive=0.7,
            neutral=0.2,
            negative=0.1
        )
        
        with pytest.raises(ValueError):
            Trend(
                trend_id="trend_001",
                topic="test",
                category="test",
                sentiment_score=2.0,  # Invalid: > 1.0
                sentiment_distribution=sentiment_dist,
                mention_count=100,
                growth_rate=0.1,
                confidence=0.9
            )


class TestInsight:
    """Test Insight model"""
    
    def test_insight_creation(self):
        """Test creating a valid insight"""
        target_market = TargetMarket(
            segment="Tech-savvy parents",
            age_group="8-14",
            income_level="upper-middle"
        )
        
        market_size = MarketSizeEstimate(
            value=17500000.0,
            currency=Currency.EUR,
            timeframe="annual",
            confidence=0.75
        )
        
        supporting_data = SupportingData(
            trends=["trend_001"],
            competitor_gaps=["gap_001"]
        )
        
        insight = Insight(
            insight_id="ins_001",
            type="product_opportunity",
            title="AI-Powered Learning Blocks",
            description="Construction blocks with AI",
            target_market=target_market,
            market_size_estimate=market_size,
            confidence_score=87,
            supporting_data=supporting_data,
            generated_by="insight_generator_v1",
            model_used="claude-3-sonnet"
        )
        
        assert insight.insight_id == "ins_001"
        assert insight.confidence_score == 87
        assert 0 <= insight.confidence_score <= 100
    
    def test_insight_confidence_validation(self):
        """Test confidence score bounds validation"""
        target_market = TargetMarket(
            segment="Test",
            age_group="8-14",
            income_level="middle"
        )
        
        market_size = MarketSizeEstimate(
            value=1000000.0,
            currency=Currency.EUR,
            timeframe="annual",
            confidence=0.5
        )
        
        supporting_data = SupportingData()
        
        with pytest.raises(ValueError):
            Insight(
                insight_id="ins_001",
                type="test",
                title="Test",
                description="Test",
                target_market=target_market,
                market_size_estimate=market_size,
                confidence_score=150,  # Invalid: > 100
                supporting_data=supporting_data,
                generated_by="test",
                model_used="test"
            )


class TestReport:
    """Test Report model"""
    
    def test_report_creation(self):
        """Test creating a valid report"""
        date_range = DateRange(
            start=datetime(2025, 11, 19),
            end=datetime(2025, 11, 26)
        )
        
        report = Report(
            report_id="weekly_2025_w47",
            report_type="weekly",
            title="Weekly Report",
            date_range=date_range,
            generated_by="report_generator_v1"
        )
        
        assert report.report_id == "weekly_2025_w47"
        assert report.report_type == "weekly"
        assert report.delivery_status == "pending"
    
    def test_report_serialization(self):
        """Test report serialization with DynamoDB keys"""
        date_range = DateRange(
            start=datetime(2025, 11, 19),
            end=datetime(2025, 11, 26)
        )
        
        report = Report(
            report_id="weekly_2025_w47",
            report_type="weekly",
            title="Weekly Report",
            date_range=date_range,
            generated_by="report_generator_v1"
        )
        
        data = report.to_dynamodb()
        assert data['PK'] == 'REPORT#weekly_2025_w47'
        assert data['SK'] == 'METADATA'


class TestPriceChange:
    """Test PriceChange model"""
    
    def test_price_change_creation(self):
        """Test creating a price change record"""
        price_change = PriceChange(
            product_id="prod_001",
            old_price=99.99,
            new_price=109.99,
            change_percent=10.0
        )
        
        assert price_change.product_id == "prod_001"
        assert price_change.old_price == 99.99
        assert price_change.new_price == 109.99
        assert price_change.change_percent == 10.0


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
