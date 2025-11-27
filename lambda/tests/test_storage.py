"""
Unit tests for DataStorage service.

Tests storage operations with mocked AWS services.
"""

import pytest
from datetime import datetime
from decimal import Decimal
from moto import mock_aws
import boto3

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from shared.storage import DataStorage, StorageError
from shared.models import (
    Product, CompetitorData, Trend, Insight, Report,
    Currency, SentimentDistribution, TargetMarket,
    MarketSizeEstimate, SupportingData, DateRange
)


@pytest.fixture
def aws_credentials(monkeypatch):
    """Mock AWS credentials for moto"""
    monkeypatch.setenv('AWS_ACCESS_KEY_ID', 'testing')
    monkeypatch.setenv('AWS_SECRET_ACCESS_KEY', 'testing')
    monkeypatch.setenv('AWS_SECURITY_TOKEN', 'testing')
    monkeypatch.setenv('AWS_SESSION_TOKEN', 'testing')
    monkeypatch.setenv('AWS_DEFAULT_REGION', 'eu-central-1')


@pytest.fixture
def storage(aws_credentials):
    """Create DataStorage instance with mocked services"""
    with mock_aws():
        # Create DynamoDB table
        dynamodb = boto3.resource('dynamodb', region_name='eu-central-1')
        dynamodb.create_table(
            TableName='test-market-intelligence',
            KeySchema=[
                {'AttributeName': 'PK', 'KeyType': 'HASH'},
                {'AttributeName': 'SK', 'KeyType': 'RANGE'}
            ],
            AttributeDefinitions=[
                {'AttributeName': 'PK', 'AttributeType': 'S'},
                {'AttributeName': 'SK', 'AttributeType': 'S'}
            ],
            BillingMode='PAY_PER_REQUEST'
        )
        
        # Create S3 bucket
        s3 = boto3.client('s3', region_name='eu-central-1')
        s3.create_bucket(
            Bucket='test-market-data',
            CreateBucketConfiguration={'LocationConstraint': 'eu-central-1'}
        )
        
        storage = DataStorage(
            dynamodb_table_name='test-market-intelligence',
            s3_bucket_name='test-market-data',
            region_name='eu-central-1'
        )
        
        yield storage


class TestDataStorageCompetitor:
    """Test competitor data storage operations"""
    
    def test_save_competitor_data(self, storage):
        """Test saving competitor data"""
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
        
        result = storage.save_competitor_data(competitor)
        assert result == "lego"
    
    def test_query_competitors(self, storage):
        """Test querying competitor data"""
        competitor = CompetitorData(
            competitor_id="lego",
            name="LEGO Group",
            website="lego.com"
        )
        
        storage.save_competitor_data(competitor)
        
        results = storage.query_competitors(competitor_id="lego")
        assert len(results) == 1
        assert results[0].competitor_id == "lego"
    
    def test_get_latest_competitor_snapshot(self, storage):
        """Test getting latest competitor snapshot"""
        competitor = CompetitorData(
            competitor_id="lego",
            name="LEGO Group",
            website="lego.com"
        )
        
        storage.save_competitor_data(competitor)
        
        latest = storage.get_latest_competitor_snapshot("lego")
        assert latest is not None
        assert latest.competitor_id == "lego"


class TestDataStorageTrend:
    """Test trend data storage operations"""
    
    def test_save_trend(self, storage):
        """Test saving trend data"""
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
        
        result = storage.save_trend(trend)
        assert result == "trend_001"
    
    def test_query_trends(self, storage):
        """Test querying trends"""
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
        
        storage.save_trend(trend)
        
        results = storage.query_trends(category="sustainability")
        assert len(results) >= 1


class TestDataStorageInsight:
    """Test insight data storage operations"""
    
    def test_save_insight(self, storage):
        """Test saving insight data"""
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
            trends=["trend_001"]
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
        
        result = storage.save_insight(insight)
        assert result == "ins_001"
    
    def test_get_latest_insights(self, storage):
        """Test getting latest insights"""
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
        
        insight = Insight(
            insight_id="ins_001",
            type="product_opportunity",
            title="Test Insight",
            description="Test",
            target_market=target_market,
            market_size_estimate=market_size,
            confidence_score=85,
            supporting_data=supporting_data,
            generated_by="test",
            model_used="test"
        )
        
        storage.save_insight(insight)
        
        results = storage.get_latest_insights(limit=10)
        assert len(results) >= 1


class TestDataStorageReport:
    """Test report data storage operations"""
    
    def test_save_report(self, storage):
        """Test saving report data"""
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
        
        result = storage.save_report(report)
        assert result == "weekly_2025_w47"
    
    def test_get_report(self, storage):
        """Test getting a specific report"""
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
        
        storage.save_report(report)
        
        retrieved = storage.get_report("weekly_2025_w47")
        assert retrieved is not None
        assert retrieved.report_id == "weekly_2025_w47"


class TestDataStorageS3:
    """Test S3 storage operations"""
    
    def test_save_to_s3(self, storage):
        """Test saving data to S3"""
        data = {"test": "data", "value": 123}
        key = "test/data.json"
        
        result = storage.save_to_s3(key, data)
        assert result == key
    
    def test_read_from_s3(self, storage):
        """Test reading data from S3"""
        data = {"test": "data", "value": 123}
        key = "test/data.json"
        
        storage.save_to_s3(key, data)
        content = storage.read_from_s3(key)
        
        assert "test" in content
        assert "data" in content


class TestDataStorageHelpers:
    """Test helper methods"""
    
    def test_convert_floats_to_decimal(self, storage):
        """Test float to Decimal conversion"""
        data = {"price": 99.99, "score": 0.85}
        converted = storage._convert_floats_to_decimal(data)
        
        assert isinstance(converted["price"], Decimal)
        assert isinstance(converted["score"], Decimal)
    
    def test_convert_decimals_to_float(self, storage):
        """Test Decimal to float conversion"""
        data = {"price": Decimal("99.99"), "score": Decimal("0.85")}
        converted = storage._convert_decimals_to_float(data)
        
        assert isinstance(converted["price"], float)
        assert isinstance(converted["score"], float)


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
