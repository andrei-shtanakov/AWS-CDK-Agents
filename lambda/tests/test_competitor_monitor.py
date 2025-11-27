"""
Tests for Competitor Monitor Agent
"""
import pytest
import sys
import os
import json
from datetime import datetime
from unittest.mock import Mock, MagicMock, patch

# Add shared directory to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from competitor_monitor.index import CompetitorMonitorAgent, validate_input, handler
from shared.models import CompetitorData, Product, PriceChange, Currency
from shared.storage import DataStorage
from shared.scraper import WebScraper, ScrapedData
from bs4 import BeautifulSoup


class TestInputValidation:
    """Test input validation"""
    
    def test_validate_input_valid(self):
        """Test validation with valid input"""
        event = {
            'competitors': [
                {
                    'competitor_id': 'test',
                    'name': 'Test Competitor',
                    'website': 'test.com',
                    'urls': ['https://test.com/product1']
                }
            ]
        }
        
        result = validate_input(event)
        assert result['competitors'] == event['competitors']
        assert result['scrape_depth'] == 'full'
        assert result['detect_price_changes'] is True
    
    def test_validate_input_missing_competitors(self):
        """Test validation fails when competitors missing"""
        event = {}
        
        with pytest.raises(ValueError, match="Missing 'competitors'"):
            validate_input(event)
    
    def test_validate_input_empty_competitors(self):
        """Test validation fails when competitors list is empty"""
        event = {'competitors': []}
        
        with pytest.raises(ValueError, match="non-empty list"):
            validate_input(event)
    
    def test_validate_input_missing_required_field(self):
        """Test validation fails when required field missing"""
        event = {
            'competitors': [
                {
                    'competitor_id': 'test',
                    'name': 'Test'
                    # Missing 'website' and 'urls'
                }
            ]
        }
        
        with pytest.raises(ValueError, match="Missing required field"):
            validate_input(event)


class TestCompetitorMonitorAgent:
    """Test CompetitorMonitorAgent class"""
    
    @pytest.fixture
    def mock_storage(self):
        """Create mock storage"""
        storage = Mock(spec=DataStorage)
        storage.save_to_s3 = Mock()
        storage.save_competitor_data = Mock()
        storage.get_latest_competitor_snapshot = Mock(return_value=None)
        return storage
    
    @pytest.fixture
    def mock_scraper(self):
        """Create mock scraper"""
        scraper = Mock(spec=WebScraper)
        return scraper
    
    @pytest.fixture
    def agent(self, mock_storage, mock_scraper):
        """Create agent instance"""
        return CompetitorMonitorAgent(storage=mock_storage, scraper=mock_scraper)
    
    def test_monitor_competitor_success(self, agent, mock_scraper, mock_storage):
        """Test successful competitor monitoring"""
        # Setup mock scraper
        html = '<html><body><h1>Test Product</h1><span class="price">€99.99</span></body></html>'
        soup = BeautifulSoup(html, 'lxml')
        scraped_data = ScrapedData(
            url='https://test.com/product1',
            html=html,
            status_code=200,
            headers={},
            duration_ms=100
        )
        mock_scraper.scrape_and_parse = Mock(return_value=(scraped_data, soup))
        
        # Execute
        result = agent.monitor_competitor(
            competitor_id='test',
            name='Test Competitor',
            website='test.com',
            urls=['https://test.com/product1']
        )
        
        # Verify
        assert result.competitor_id == 'test'
        assert result.name == 'Test Competitor'
        assert result.scrape_status in ['success', 'partial_failure']
        assert mock_storage.save_to_s3.called
        assert mock_storage.save_competitor_data.called
    
    def test_detect_price_changes_no_previous_data(self, agent, mock_storage):
        """Test price change detection with no previous data"""
        current_data = CompetitorData(
            competitor_id='test',
            name='Test',
            website='test.com',
            products=[
                Product(
                    product_id='prod1',
                    name='Product 1',
                    price=100.0,
                    currency=Currency.EUR,
                    age_range='8-12',
                    category='test',
                    url='https://test.com/prod1'
                )
            ]
        )
        
        mock_storage.get_latest_competitor_snapshot = Mock(return_value=None)
        
        price_changes = agent.detect_price_changes('test', current_data)
        
        assert len(price_changes) == 0
    
    def test_detect_price_changes_with_changes(self, agent, mock_storage):
        """Test price change detection with actual changes"""
        # Previous data
        previous_data = CompetitorData(
            competitor_id='test',
            name='Test',
            website='test.com',
            products=[
                Product(
                    product_id='prod1',
                    name='Product 1',
                    price=100.0,
                    currency=Currency.EUR,
                    age_range='8-12',
                    category='test',
                    url='https://test.com/prod1'
                )
            ]
        )
        
        # Current data with price change
        current_data = CompetitorData(
            competitor_id='test',
            name='Test',
            website='test.com',
            products=[
                Product(
                    product_id='prod1',
                    name='Product 1',
                    price=120.0,  # 20% increase
                    currency=Currency.EUR,
                    age_range='8-12',
                    category='test',
                    url='https://test.com/prod1'
                )
            ]
        )
        
        mock_storage.get_latest_competitor_snapshot = Mock(return_value=previous_data)
        
        price_changes = agent.detect_price_changes('test', current_data, threshold_percent=10.0)
        
        assert len(price_changes) == 1
        assert price_changes[0].product_id == 'prod1'
        assert price_changes[0].old_price == 100.0
        assert price_changes[0].new_price == 120.0
        assert price_changes[0].change_percent == 20.0
    
    def test_detect_price_changes_below_threshold(self, agent, mock_storage):
        """Test price change detection ignores changes below threshold"""
        # Previous data
        previous_data = CompetitorData(
            competitor_id='test',
            name='Test',
            website='test.com',
            products=[
                Product(
                    product_id='prod1',
                    name='Product 1',
                    price=100.0,
                    currency=Currency.EUR,
                    age_range='8-12',
                    category='test',
                    url='https://test.com/prod1'
                )
            ]
        )
        
        # Current data with small price change
        current_data = CompetitorData(
            competitor_id='test',
            name='Test',
            website='test.com',
            products=[
                Product(
                    product_id='prod1',
                    name='Product 1',
                    price=105.0,  # 5% increase (below 10% threshold)
                    currency=Currency.EUR,
                    age_range='8-12',
                    category='test',
                    url='https://test.com/prod1'
                )
            ]
        )
        
        mock_storage.get_latest_competitor_snapshot = Mock(return_value=previous_data)
        
        price_changes = agent.detect_price_changes('test', current_data, threshold_percent=10.0)
        
        assert len(price_changes) == 0


class TestLambdaHandler:
    """Test Lambda handler function"""
    
    @patch('competitor_monitor.index.DataStorage')
    @patch('competitor_monitor.index.WebScraper')
    def test_handler_invalid_input(self, mock_scraper_class, mock_storage_class):
        """Test handler with invalid input"""
        event = {}  # Missing competitors
        context = {}
        
        response = handler(event, context)
        
        assert response['statusCode'] == 400
        assert 'error' in json.loads(response['body'])
    
    @patch('competitor_monitor.index.CompetitorMonitorAgent')
    @patch('competitor_monitor.index.DataStorage')
    def test_handler_success(self, mock_storage_class, mock_agent_class):
        """Test handler with valid input"""
        event = {
            'competitors': [
                {
                    'competitor_id': 'test',
                    'name': 'Test Competitor',
                    'website': 'test.com',
                    'urls': ['https://test.com/product1']
                }
            ]
        }
        context = {}
        
        # Setup mocks
        mock_storage = Mock()
        mock_storage_class.return_value = mock_storage
        
        mock_agent = Mock()
        mock_agent_class.return_value = mock_agent
        
        mock_competitor_data = CompetitorData(
            competitor_id='test',
            name='Test',
            website='test.com',
            products=[],
            scrape_status='success',
            scrape_duration_ms=100
        )
        mock_agent.monitor_competitor = Mock(return_value=mock_competitor_data)
        mock_agent.detect_price_changes = Mock(return_value=[])
        
        response = handler(event, context)
        
        assert response['statusCode'] == 200
        body = json.loads(response['body'])
        assert body['status'] == 'success'
        assert body['competitors_monitored'] == 1


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
