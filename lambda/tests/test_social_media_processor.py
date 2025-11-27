"""
Tests for Social Media Processor
"""
import pytest
from datetime import datetime
import sys
import os

# Add parent directory to path
parent_path = os.path.join(os.path.dirname(__file__), '..')
if parent_path not in sys.path:
    sys.path.insert(0, parent_path)

from shared.social_media_processor import SocialMediaProcessor


class TestSocialMediaProcessor:
    """Test cases for SocialMediaProcessor"""
    
    @pytest.fixture
    def processor(self):
        """Create SocialMediaProcessor instance"""
        return SocialMediaProcessor()
    
    def test_process_twitter_posts(self, processor):
        """Test processing Twitter posts"""
        data = {
            'posts': [
                {
                    'id': '123',
                    'text': 'Check out these #educational #toys!',
                    'created_at': '2025-11-26T10:00:00Z',
                    'user': {'username': 'parent1', 'followers': 100},
                    'engagement': {'likes': 10, 'retweets': 2, 'replies': 1}
                }
            ]
        }
        
        posts = processor.process_posts(data, 'twitter')
        
        assert len(posts) == 1
        assert posts[0]['platform'] == 'twitter'
        assert posts[0]['id'] == '123'
        assert 'educational' in posts[0]['hashtags']
        assert 'toys' in posts[0]['hashtags']
        assert posts[0]['engagement']['total'] == 13
    
    def test_process_instagram_posts(self, processor):
        """Test processing Instagram posts"""
        data = {
            'posts': [
                {
                    'id': '456',
                    'caption': 'Building creativity! 🧱 #creative #toys',
                    'timestamp': '2025-11-26T12:00:00Z',
                    'user': {'username': 'creativemom', 'followers': 5000},
                    'engagement': {'likes': 200, 'comments': 15}
                }
            ]
        }
        
        posts = processor.process_posts(data, 'instagram')
        
        assert len(posts) == 1
        assert posts[0]['platform'] == 'instagram'
        assert 'creative' in posts[0]['hashtags']
        assert posts[0]['engagement']['total'] == 215
    
    def test_process_facebook_posts(self, processor):
        """Test processing Facebook posts"""
        data = {
            'posts': [
                {
                    'id': '789',
                    'message': 'Just bought these educational toys for my kids!',
                    'created_time': '2025-11-26T14:00:00Z',
                    'from': {'name': 'Parent Group', 'id': '123'},
                    'reactions': {'like': 30, 'love': 10},
                    'comments': {'count': 8},
                    'shares': {'count': 3}
                }
            ]
        }
        
        posts = processor.process_posts(data, 'facebook')
        
        assert len(posts) == 1
        assert posts[0]['platform'] == 'facebook'
        assert posts[0]['engagement']['total'] == 51  # 40 + 8 + 3
    
    def test_normalize_text(self, processor):
        """Test text normalization"""
        text = "Check out   this  link: http://example.com  🎉"
        normalized = processor._normalize_text(text)
        
        assert 'http://example.com' not in normalized
        assert '  ' not in normalized
        assert normalized == 'Check out this link:'
    
    def test_extract_hashtags(self, processor):
        """Test hashtag extraction"""
        text = "Love these #Educational #STEM #toys!"
        hashtags = processor._extract_hashtags(text)
        
        assert len(hashtags) == 3
        assert 'educational' in hashtags
        assert 'stem' in hashtags
        assert 'toys' in hashtags
    
    def test_extract_mentions(self, processor):
        """Test mention extraction"""
        text = "Thanks @LEGO and @Playmobil for great toys!"
        mentions = processor._extract_mentions(text)
        
        assert len(mentions) == 2
        assert 'lego' in mentions
        assert 'playmobil' in mentions
    
    def test_parse_timestamp_iso_format(self, processor):
        """Test timestamp parsing with ISO format"""
        timestamp = '2025-11-26T10:00:00Z'
        dt = processor._parse_timestamp(timestamp)
        
        assert isinstance(dt, datetime)
        assert dt.year == 2025
        assert dt.month == 11
        assert dt.day == 26
    
    def test_parse_timestamp_datetime_object(self, processor):
        """Test timestamp parsing with datetime object"""
        dt_input = datetime(2025, 11, 26, 10, 0, 0)
        dt_output = processor._parse_timestamp(dt_input)
        
        assert dt_output == dt_input
    
    def test_process_empty_posts(self, processor):
        """Test processing empty posts list"""
        data = {'posts': []}
        posts = processor.process_posts(data, 'twitter')
        
        assert len(posts) == 0
    
    def test_process_post_without_text(self, processor):
        """Test processing post without text"""
        data = {
            'posts': [
                {
                    'id': '123',
                    'text': '',
                    'created_at': '2025-11-26T10:00:00Z'
                }
            ]
        }
        
        posts = processor.process_posts(data, 'twitter')
        
        assert len(posts) == 0
