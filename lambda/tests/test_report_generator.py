"""
Tests for Report Generator Agent
"""
import pytest
from datetime import datetime, timedelta
from unittest.mock import Mock, MagicMock, patch
import sys
import os

# Add parent directory to path
parent_path = os.path.join(os.path.dirname(__file__), '..')
if parent_path not in sys.path:
    sys.path.insert(0, parent_path)

from shared.models import (
    Report, ReportSection, ReportSummary, DateRange,
    CompetitorData, Product, Trend, Insight,
    TargetMarket, MarketSizeEstimate, Currency
)
from shared.storage import DataStorage


class TestReportGeneratorAgent:
    """Test suite for ReportGeneratorAgent"""
    
    @pytest.fixture
    def mock_storage(self):
        """Create mock storage"""
        storage = Mock(spec=DataStorage)
        storage.s3_bucket_name = 'test-bucket'
        storage.region_name = 'eu-central-1'
        return storage
    
    @pytest.fixture
    def mock_s3_client(self):
        """Create mock S3 client"""
        return Mock()
    
    @pytest.fixture
    def mock_ses_client(self):
        """Create mock SES client"""
        return Mock()
    
    @pytest.fixture
    def sample_date_range(self):
        """Create sample date range"""
        end = datetime.utcnow()
        start = end - timedelta(days=7)
        return DateRange(start=start, end=end)
    
    @pytest.fixture
    def sample_competitor_data(self):
        """Create sample competitor data"""
        return CompetitorData(
            competitor_id='test_comp',
            name='Test Competitor',
            website='test.com',
            snapshot_timestamp=datetime.utcnow(),
            products=[
                Product(
                    product_id='prod1',
                    name='Test Product',
                    price=99.99,
                    currency=Currency.EUR,
                    age_range='5-10',
                    category='toys',
                    features=['feature1'],
                    url='http://test.com/prod1'
                )
            ],
            pricing_changes=[],
            raw_data_s3_key='test/key',
            scrape_duration_ms=1000,
            scrape_status='success'
        )
    
    @pytest.fixture
    def sample_trend(self):
        """Create sample trend"""
        from shared.models import SentimentDistribution
        return Trend(
            trend_id='trend1',
            topic='sustainable toys',
            category='sustainability',
            date=datetime.utcnow(),
            sentiment_score=0.85,
            sentiment_distribution=SentimentDistribution(
                positive=0.75,
                neutral=0.20,
                negative=0.05
            ),
            mention_count=1000,
            growth_rate=0.5,
            related_keywords=['eco', 'green'],
            data_sources=['twitter'],
            confidence=0.9
        )
    
    @pytest.fixture
    def sample_insight(self):
        """Create sample insight"""
        from shared.models import SupportingData
        return Insight(
            insight_id='ins1',
            type='product_opportunity',
            title='Test Opportunity',
            description='Test description',
            target_market=TargetMarket(
                segment='test segment',
                age_group='5-10',
                income_level='middle',
                geographic_focus=['DE']
            ),
            market_size_estimate=MarketSizeEstimate(
                value=1000000,
                currency=Currency.EUR,
                timeframe='annual',
                confidence=0.8
            ),
            confidence_score=85,
            supporting_data=SupportingData(
                trends=['trend1'],
                competitor_gaps=['gap1'],
                customer_requests=[]
            ),
            generated_at=datetime.utcnow(),
            generated_by='test',
            model_used='test-model',
            prompt_tokens=100,
            completion_tokens=200,
            status='active'
        )
    
    def test_calculate_summary_stats(
        self,
        mock_storage,
        sample_competitor_data,
        sample_trend,
        sample_insight
    ):
        """Test summary statistics calculation"""
        from report_generator.index import ReportGeneratorAgent
        
        agent = ReportGeneratorAgent(storage=mock_storage)
        
        data = {
            'competitors': [sample_competitor_data],
            'trends': [sample_trend],
            'insights': [sample_insight]
        }
        
        summary = agent.calculate_summary_stats(data)
        
        assert summary.new_competitors_monitored == 1
        assert summary.new_trends_identified == 1
        assert summary.insights_generated == 1
        assert summary.high_priority_alerts == 1  # confidence > 80
        assert summary.pricing_changes_detected == 0
    
    def test_generate_report_creates_report_object(
        self,
        mock_storage,
        mock_s3_client,
        sample_date_range,
        sample_competitor_data,
        sample_trend,
        sample_insight
    ):
        """Test that generate_report creates a Report object"""
        from report_generator.index import ReportGeneratorAgent
        
        # Setup mocks
        mock_storage.query_competitors.return_value = [sample_competitor_data]
        mock_storage.query_trends.return_value = [sample_trend]
        mock_storage.query_insights.return_value = [sample_insight]
        mock_storage.save_report.return_value = 'report_id'
        
        agent = ReportGeneratorAgent(
            storage=mock_storage,
            s3_client=mock_s3_client
        )
        
        # Generate report
        report = agent.generate_report(
            report_type='weekly',
            date_range=sample_date_range,
            include_charts=False,  # Skip charts for faster test
            generate_pdf=False  # Skip PDF for faster test
        )
        
        # Verify report object
        assert isinstance(report, Report)
        assert report.report_type == 'weekly'
        assert report.date_range == sample_date_range
        assert report.summary.insights_generated == 1
        
        # Verify S3 was called
        assert mock_s3_client.put_object.called
        
        # Verify storage was called
        assert mock_storage.save_report.called


class TestAlertDetector:
    """Test suite for AlertDetector"""
    
    @pytest.fixture
    def sample_competitor_with_price_change(self):
        """Create competitor with price change"""
        from shared.models import PriceChange
        
        return CompetitorData(
            competitor_id='comp1',
            name='Competitor 1',
            website='comp1.com',
            snapshot_timestamp=datetime.utcnow(),
            products=[],
            pricing_changes=[
                PriceChange(
                    product_id='prod1',
                    old_price=100.0,
                    new_price=120.0,
                    change_date=datetime.utcnow(),
                    change_percent=20.0
                )
            ],
            raw_data_s3_key='test/key',
            scrape_duration_ms=1000,
            scrape_status='success'
        )
    
    def test_detect_price_change_alerts(self, sample_competitor_with_price_change):
        """Test price change alert detection"""
        from report_generator.alert_detector import AlertDetector
        
        detector = AlertDetector(price_change_threshold=10.0)
        
        alerts = detector.detect_price_change_alerts([sample_competitor_with_price_change])
        
        assert len(alerts) == 1
        assert alerts[0]['type'] == 'price_change'
        assert alerts[0]['priority'] == 'medium'  # 20% change (high is > 20)
        assert 'Competitor 1' in alerts[0]['title']
    
    def test_detect_trend_alerts(self):
        """Test trend growth alert detection"""
        from report_generator.alert_detector import AlertDetector
        from shared.models import SentimentDistribution
        
        detector = AlertDetector(trend_growth_threshold=50.0)
        
        high_growth_trend = Trend(
            trend_id='trend1',
            topic='AI toys',
            category='technology',
            date=datetime.utcnow(),
            sentiment_score=0.8,
            sentiment_distribution=SentimentDistribution(
                positive=0.7,
                neutral=0.2,
                negative=0.1
            ),
            mention_count=5000,
            growth_rate=0.75,  # 75% growth
            related_keywords=['AI', 'robot'],
            data_sources=['twitter'],
            confidence=0.9
        )
        
        alerts = detector.detect_trend_alerts([high_growth_trend])
        
        assert len(alerts) == 1
        assert alerts[0]['type'] == 'trend_growth'
        assert alerts[0]['priority'] == 'medium'  # 75% growth (high is > 100)
        assert 'AI toys' in alerts[0]['title']
    
    def test_detect_insight_alerts(self):
        """Test high-confidence insight alert detection"""
        from report_generator.alert_detector import AlertDetector
        from shared.models import SupportingData
        
        detector = AlertDetector(high_confidence_threshold=85)
        
        high_conf_insight = Insight(
            insight_id='ins1',
            type='product_opportunity',
            title='Great Opportunity',
            description='Test',
            target_market=TargetMarket(
                segment='test',
                age_group='5-10',
                income_level='middle',
                geographic_focus=['DE']
            ),
            market_size_estimate=MarketSizeEstimate(
                value=1000000,
                currency=Currency.EUR,
                timeframe='annual',
                confidence=0.8
            ),
            confidence_score=90,
            supporting_data=SupportingData(
                trends=['trend1'],
                competitor_gaps=['gap1'],
                customer_requests=[]
            ),
            generated_at=datetime.utcnow(),
            generated_by='test',
            model_used='test',
            prompt_tokens=100,
            completion_tokens=200,
            status='active'
        )
        
        alerts = detector.detect_insight_alerts([high_conf_insight])
        
        assert len(alerts) == 1
        assert alerts[0]['type'] == 'high_confidence_insight'
        assert alerts[0]['priority'] == 'high'
        assert 'Great Opportunity' in alerts[0]['title']
    
    def test_prioritize_alerts(self):
        """Test alert prioritization"""
        from report_generator.alert_detector import AlertDetector
        
        detector = AlertDetector()
        
        now = datetime.utcnow()
        alerts = [
            {'type': 'test', 'priority': 'low', 'timestamp': now - timedelta(hours=1)},
            {'type': 'test', 'priority': 'high', 'timestamp': now - timedelta(hours=2)},
            {'type': 'test', 'priority': 'medium', 'timestamp': now}
        ]
        
        prioritized = detector.prioritize_alerts(alerts)
        
        # Should be sorted by priority first (high, medium, low), then by timestamp (newest first)
        assert prioritized[0]['priority'] == 'high'
        assert prioritized[1]['priority'] == 'medium'
        assert prioritized[2]['priority'] == 'low'


class TestEmailDistributor:
    """Test suite for EmailDistributor"""
    
    @pytest.fixture
    def mock_ses_client(self):
        """Create mock SES client"""
        client = Mock()
        client.send_email.return_value = {'MessageId': 'test-message-id'}
        return client
    
    def test_send_simple_email(self, mock_ses_client):
        """Test sending simple email without attachments"""
        from report_generator.email_distributor import EmailDistributor
        
        distributor = EmailDistributor(
            ses_client=mock_ses_client,
            sender_email='test@example.com'
        )
        
        result = distributor.send_report_email(
            recipients=['recipient@example.com'],
            subject='Test Report',
            html_body='<h1>Test</h1>'
        )
        
        assert result['status'] == 'sent'
        assert result['message_id'] == 'test-message-id'
        assert mock_ses_client.send_email.called
    
    def test_send_alert_email(self, mock_ses_client):
        """Test sending alert email"""
        from report_generator.email_distributor import EmailDistributor
        
        distributor = EmailDistributor(
            ses_client=mock_ses_client,
            sender_email='test@example.com'
        )
        
        result = distributor.send_alert_email(
            recipients=['recipient@example.com'],
            alert_title='Test Alert',
            alert_message='This is a test alert',
            priority='high'
        )
        
        assert result['status'] == 'sent'
        assert mock_ses_client.send_email.called


class TestChartGenerator:
    """Test suite for ChartGenerator"""
    
    def test_generate_price_comparison_chart(self):
        """Test price comparison chart generation"""
        from report_generator.chart_generator import ChartGenerator
        
        generator = ChartGenerator()
        
        competitors = [
            {'name': 'Comp1', 'products': [{'price': 100}, {'price': 120}]},
            {'name': 'Comp2', 'products': [{'price': 90}, {'price': 110}]}
        ]
        
        chart = generator.generate_price_comparison_chart(competitors)
        
        assert chart.startswith('data:image/png;base64,')
        assert len(chart) > 100  # Should have substantial content
    
    def test_generate_trend_timeline_chart(self):
        """Test trend timeline chart generation"""
        from report_generator.chart_generator import ChartGenerator
        
        generator = ChartGenerator()
        
        trends = [
            {
                'date': datetime.utcnow().isoformat(),
                'mention_count': 1000
            },
            {
                'date': (datetime.utcnow() - timedelta(days=1)).isoformat(),
                'mention_count': 800
            }
        ]
        
        chart = generator.generate_trend_timeline_chart(trends)
        
        assert chart.startswith('data:image/png;base64,')
        assert len(chart) > 100


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
