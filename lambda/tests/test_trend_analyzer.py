"""
Tests for Trend Analyzer Agent
"""
import json
import pytest
from datetime import datetime
from unittest.mock import Mock, MagicMock, patch
import sys
import os

# Add parent directory to path
parent_path = os.path.join(os.path.dirname(__file__), '..')
if parent_path not in sys.path:
    sys.path.insert(0, parent_path)

from trend_analyzer.index import TrendAnalyzerAgent, validate_input, handler
from shared.storage import DataStorage
from shared.models import Trend


class TestTrendAnalyzerAgent:
    """Test cases for TrendAnalyzerAgent"""
    
    @pytest.fixture
    def mock_storage(self):
        """Create mock storage"""
        storage = Mock(spec=DataStorage)
        storage.region_name = 'eu-central-1'
        return storage
    
    @pytest.fixture
    def mock_comprehend(self):
        """Create mock Comprehend client"""
        comprehend = Mock()
        comprehend.detect_sentiment.return_value = {
            'Sentiment': 'POSITIVE',
            'SentimentScore': {
                'Positive': 0.85,
                'Neutral': 0.10,
                'Negative': 0.05,
                'Mixed': 0.00
            }
        }
        comprehend.detect_entities.return_value = {
            'Entities': [
                {'Text': 'LEGO', 'Type': 'ORGANIZATION'},
                {'Text': 'educational toys', 'Type': 'COMMERCIAL_ITEM'}
            ]
        }
        comprehend.detect_key_phrases.return_value = {
            'KeyPhrases': [
                {'Text': 'educational toys'},
                {'Text': 'STEM learning'}
            ]
        }
        return comprehend
    
    @pytest.fixture
    def agent(self, mock_storage, mock_comprehend):
        """Create TrendAnalyzerAgent instance"""
        return TrendAnalyzerAgent(
            storage=mock_storage,
            comprehend_client=mock_comprehend
        )
    
    def test_analyze_sentiment_positive(self, agent, mock_comprehend):
        """Test sentiment analysis for positive text"""
        result = agent.analyze_sentiment("I love these educational toys!")
        
        assert 'sentiment_score' in result
        assert 'distribution' in result
        assert result['sentiment_score'] > 0
        assert result['distribution']['positive'] > 0.5
        mock_comprehend.detect_sentiment.assert_called_once()
    
    def test_analyze_sentiment_negative(self, agent, mock_comprehend):
        """Test sentiment analysis for negative text"""
        mock_comprehend.detect_sentiment.return_value = {
            'Sentiment': 'NEGATIVE',
            'SentimentScore': {
                'Positive': 0.05,
                'Neutral': 0.10,
                'Negative': 0.85,
                'Mixed': 0.00
            }
        }
        
        result = agent.analyze_sentiment("These toys are terrible!")
        
        assert result['sentiment_score'] < 0
        assert result['distribution']['negative'] > 0.5
    
    def test_extract_entities(self, agent, mock_comprehend):
        """Test entity extraction"""
        entities = agent.extract_entities("LEGO makes great educational toys")
        
        assert len(entities) == 2
        assert 'LEGO' in entities
        assert 'educational toys' in entities
        mock_comprehend.detect_entities.assert_called_once()
    
    def test_extract_key_phrases(self, agent, mock_comprehend):
        """Test key phrase extraction"""
        phrases = agent.extract_key_phrases("Educational toys for STEM learning")
        
        assert len(phrases) == 2
        assert 'educational toys' in phrases
        assert 'STEM learning' in phrases
        mock_comprehend.detect_key_phrases.assert_called_once()
    
    def test_analyze_keyword_frequency(self, agent):
        """Test keyword frequency analysis"""
        texts = [
            "educational toys are great",
            "toys for learning",
            "educational games and toys"
        ]
        
        freq = agent.analyze_keyword_frequency(texts)
        
        assert 'toys' in freq
        assert 'educational' in freq
        assert freq['toys'] == 3
        assert freq['educational'] == 2
    
    def test_process_social_media_data(self, agent, mock_storage):
        """Test social media data processing"""
        mock_data = {
            'posts': [
                {
                    'id': '123',
                    'text': 'Love these #educational #toys!',
                    'created_at': '2025-11-26T10:00:00Z',
                    'user': {'username': 'parent1', 'followers': 100},
                    'engagement': {'likes': 10, 'retweets': 2, 'replies': 1}
                }
            ]
        }
        
        mock_storage.read_from_s3.return_value = json.dumps(mock_data)
        
        posts = agent.process_social_media_data('test-key', 'twitter')
        
        assert len(posts) == 1
        assert posts[0]['platform'] == 'twitter'
        assert 'sentiment_score' in posts[0]
        assert 'educational' in posts[0]['hashtags']
        assert 'toys' in posts[0]['hashtags']
    
    def test_process_ecommerce_data(self, agent, mock_storage):
        """Test e-commerce data processing"""
        mock_data = {
            'products': [
                {
                    'asin': 'B08XYZ123',
                    'title': 'Educational Building Blocks',
                    'category': 'Toys & Games',
                    'price': 49.99,
                    'sales_rank': 100,
                    'rating': 4.5,
                    'review_count': 50,
                    'reviews': [
                        {'text': 'Great toy for kids!'}
                    ]
                }
            ]
        }
        
        mock_storage.read_from_s3.return_value = json.dumps(mock_data)
        
        products = agent.process_ecommerce_data('test-key', 'amazon')
        
        assert len(products) == 1
        assert products[0]['platform'] == 'amazon'
        assert products[0]['sales_rank'] == 100
        assert 'avg_review_sentiment' in products[0]
    
    def test_identify_trends(self, agent):
        """Test trend identification"""
        social_posts = [
            {
                'text': 'Love #sustainable toys!',
                'platform': 'twitter',
                'sentiment_score': 0.8,
                'hashtags': ['sustainable'],
                'timestamp': '2025-11-26T10:00:00Z'
            },
            {
                'text': 'Eco-friendly #sustainable products',
                'platform': 'instagram',
                'sentiment_score': 0.7,
                'hashtags': ['sustainable'],
                'timestamp': '2025-11-26T11:00:00Z'
            }
        ]
        
        ecommerce_products = []
        
        trends = agent.identify_trends(
            social_media_posts=social_posts,
            ecommerce_products=ecommerce_products,
            date=datetime.utcnow()
        )
        
        assert len(trends) > 0
        assert any(t.topic == 'sustainable' for t in trends)
    
    def test_categorize_trend_sustainability(self, agent):
        """Test trend categorization for sustainability"""
        category = agent._categorize_trend('ecofriendly', ['sustainable', 'green', 'recycled'])
        assert category == 'sustainability'
    
    def test_categorize_trend_technology(self, agent):
        """Test trend categorization for technology"""
        category = agent._categorize_trend('smarttoys', ['ai', 'robot', 'tech'])
        assert category == 'technology'
    
    def test_categorize_trend_education(self, agent):
        """Test trend categorization for education"""
        category = agent._categorize_trend('learning', ['stem', 'education', 'science'])
        assert category == 'education'


class TestValidateInput:
    """Test cases for input validation"""
    
    def test_validate_input_valid(self):
        """Test validation with valid input"""
        event = {
            'data_sources': [
                {
                    'type': 'social_media',
                    'platform': 'twitter',
                    's3_key': 'test-key'
                }
            ],
            'date_range': {
                'start': '2025-11-01',
                'end': '2025-11-26'
            }
        }
        
        result = validate_input(event)
        
        assert 'data_sources' in result
        assert 'date_range' in result
        assert len(result['data_sources']) == 1
    
    def test_validate_input_missing_data_sources(self):
        """Test validation with missing data sources"""
        event = {}
        
        with pytest.raises(ValueError, match="Missing or empty 'data_sources'"):
            validate_input(event)
    
    def test_validate_input_default_date_range(self):
        """Test validation with default date range"""
        event = {
            'data_sources': [
                {'type': 'social_media', 'platform': 'twitter', 's3_key': 'test'}
            ]
        }
        
        result = validate_input(event)
        
        assert 'date_range' in result
        assert 'start' in result['date_range']
        assert 'end' in result['date_range']


class TestHandler:
    """Test cases for Lambda handler"""
    
    @patch('trend_analyzer.index.DataStorage')
    @patch('trend_analyzer.index.TrendAnalyzerAgent')
    def test_handler_success(self, mock_agent_class, mock_storage_class):
        """Test successful handler execution"""
        # Setup mocks
        mock_storage = Mock()
        mock_storage_class.return_value = mock_storage
        
        mock_agent = Mock()
        mock_agent_class.return_value = mock_agent
        
        mock_agent.process_social_media_data.return_value = [
            {
                'text': 'test',
                'platform': 'twitter',
                'sentiment_score': 0.5,
                'hashtags': ['test'],
                'timestamp': '2025-11-26T10:00:00Z'
            }
        ]
        mock_agent.process_ecommerce_data.return_value = []
        mock_agent.identify_trends.return_value = []
        
        # Create event
        event = {
            'data_sources': [
                {
                    'type': 'social_media',
                    'platform': 'twitter',
                    's3_key': 'test-key'
                }
            ],
            'date_range': {
                'start': '2025-11-01',
                'end': '2025-11-26'
            }
        }
        
        # Call handler
        response = handler(event, None)
        
        # Verify response
        assert response['statusCode'] == 200
        body = json.loads(response['body'])
        assert body['status'] == 'success'
        assert 'trends_identified' in body
    
    def test_handler_invalid_input(self):
        """Test handler with invalid input"""
        event = {}
        
        response = handler(event, None)
        
        assert response['statusCode'] == 400
        body = json.loads(response['body'])
        assert body['status'] == 'error'
