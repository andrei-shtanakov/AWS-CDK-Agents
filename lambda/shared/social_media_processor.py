"""
Social Media Data Processing Module

Handles parsing and normalization of data from Twitter, Instagram, and Facebook.
"""
import re
import logging
from datetime import datetime
from typing import Dict, List, Any, Optional

logger = logging.getLogger(__name__)


class SocialMediaProcessor:
    """
    Processor for social media data from multiple platforms.
    
    Normalizes data from Twitter, Instagram, and Facebook into a common format.
    """
    
    def __init__(self):
        """Initialize social media processor."""
        self.platform_parsers = {
            'twitter': self._parse_twitter,
            'instagram': self._parse_instagram,
            'facebook': self._parse_facebook
        }
    
    def process_posts(
        self,
        data: Dict[str, Any],
        platform: str
    ) -> List[Dict[str, Any]]:
        """
        Process posts from a specific platform.
        
        Args:
            data: Raw data from platform
            platform: Platform name (twitter, instagram, facebook)
            
        Returns:
            List of normalized post dictionaries
        """
        parser = self.platform_parsers.get(platform.lower())
        if not parser:
            logger.warning(f"Unknown platform: {platform}, using generic parser")
            parser = self._parse_generic
        
        posts = data.get('posts', [])
        normalized_posts = []
        
        for post in posts:
            try:
                normalized = parser(post)
                if normalized:
                    normalized_posts.append(normalized)
            except Exception as e:
                logger.error(f"Error parsing post from {platform}: {e}")
                continue
        
        logger.info(f"Processed {len(normalized_posts)} posts from {platform}")
        return normalized_posts
    
    def _parse_twitter(self, post: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """
        Parse Twitter post data.
        
        Twitter format:
        {
            "id": "123456789",
            "text": "Check out these amazing educational toys! #STEM #learning",
            "created_at": "2025-11-26T10:00:00Z",
            "user": {"username": "toyenthusiast", "followers": 1000},
            "engagement": {"likes": 50, "retweets": 10, "replies": 5}
        }
        """
        text = post.get('text', '')
        if not text:
            return None
        
        # Normalize text
        normalized_text = self._normalize_text(text)
        
        # Extract hashtags
        hashtags = self._extract_hashtags(text)
        
        # Extract mentions
        mentions = self._extract_mentions(text)
        
        # Parse timestamp
        timestamp = self._parse_timestamp(post.get('created_at'))
        
        # Extract engagement metrics
        engagement = post.get('engagement', {})
        total_engagement = (
            engagement.get('likes', 0) +
            engagement.get('retweets', 0) +
            engagement.get('replies', 0)
        )
        
        return {
            'id': post.get('id', ''),
            'text': normalized_text,
            'original_text': text,
            'platform': 'twitter',
            'timestamp': timestamp,
            'hashtags': hashtags,
            'mentions': mentions,
            'engagement': {
                'total': total_engagement,
                'likes': engagement.get('likes', 0),
                'shares': engagement.get('retweets', 0),
                'comments': engagement.get('replies', 0)
            },
            'author': {
                'username': post.get('user', {}).get('username', ''),
                'followers': post.get('user', {}).get('followers', 0)
            }
        }
    
    def _parse_instagram(self, post: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """
        Parse Instagram post data.
        
        Instagram format:
        {
            "id": "987654321",
            "caption": "Building creativity with these amazing blocks! 🧱 #toys #creative",
            "timestamp": "2025-11-26T12:00:00Z",
            "user": {"username": "creativemom", "followers": 5000},
            "engagement": {"likes": 200, "comments": 15}
        }
        """
        caption = post.get('caption', '')
        if not caption:
            return None
        
        # Normalize text
        normalized_text = self._normalize_text(caption)
        
        # Extract hashtags
        hashtags = self._extract_hashtags(caption)
        
        # Extract mentions
        mentions = self._extract_mentions(caption)
        
        # Parse timestamp
        timestamp = self._parse_timestamp(post.get('timestamp'))
        
        # Extract engagement metrics
        engagement = post.get('engagement', {})
        total_engagement = (
            engagement.get('likes', 0) +
            engagement.get('comments', 0)
        )
        
        return {
            'id': post.get('id', ''),
            'text': normalized_text,
            'original_text': caption,
            'platform': 'instagram',
            'timestamp': timestamp,
            'hashtags': hashtags,
            'mentions': mentions,
            'engagement': {
                'total': total_engagement,
                'likes': engagement.get('likes', 0),
                'shares': 0,  # Instagram doesn't have public share counts
                'comments': engagement.get('comments', 0)
            },
            'author': {
                'username': post.get('user', {}).get('username', ''),
                'followers': post.get('user', {}).get('followers', 0)
            }
        }
    
    def _parse_facebook(self, post: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """
        Parse Facebook post data.
        
        Facebook format:
        {
            "id": "456789123",
            "message": "Just bought these educational toys for my kids. They love them!",
            "created_time": "2025-11-26T14:00:00Z",
            "from": {"name": "Parent Group", "id": "123"},
            "reactions": {"like": 30, "love": 10, "wow": 5},
            "comments": {"count": 8},
            "shares": {"count": 3}
        }
        """
        message = post.get('message', '')
        if not message:
            return None
        
        # Normalize text
        normalized_text = self._normalize_text(message)
        
        # Extract hashtags (less common on Facebook but still possible)
        hashtags = self._extract_hashtags(message)
        
        # Extract mentions
        mentions = self._extract_mentions(message)
        
        # Parse timestamp
        timestamp = self._parse_timestamp(post.get('created_time'))
        
        # Extract engagement metrics
        reactions = post.get('reactions', {})
        total_reactions = sum(reactions.values()) if isinstance(reactions, dict) else 0
        comments_count = post.get('comments', {}).get('count', 0)
        shares_count = post.get('shares', {}).get('count', 0)
        
        total_engagement = total_reactions + comments_count + shares_count
        
        return {
            'id': post.get('id', ''),
            'text': normalized_text,
            'original_text': message,
            'platform': 'facebook',
            'timestamp': timestamp,
            'hashtags': hashtags,
            'mentions': mentions,
            'engagement': {
                'total': total_engagement,
                'likes': total_reactions,
                'shares': shares_count,
                'comments': comments_count
            },
            'author': {
                'username': post.get('from', {}).get('name', ''),
                'followers': 0  # Not typically available in Facebook API
            }
        }
    
    def _parse_generic(self, post: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """
        Parse post data using generic format.
        
        Fallback parser for unknown platforms.
        """
        text = post.get('text', '') or post.get('message', '') or post.get('caption', '')
        if not text:
            return None
        
        normalized_text = self._normalize_text(text)
        hashtags = self._extract_hashtags(text)
        mentions = self._extract_mentions(text)
        timestamp = self._parse_timestamp(
            post.get('timestamp') or post.get('created_at') or post.get('created_time')
        )
        
        return {
            'id': post.get('id', ''),
            'text': normalized_text,
            'original_text': text,
            'platform': 'unknown',
            'timestamp': timestamp,
            'hashtags': hashtags,
            'mentions': mentions,
            'engagement': {
                'total': 0,
                'likes': 0,
                'shares': 0,
                'comments': 0
            },
            'author': {
                'username': '',
                'followers': 0
            }
        }
    
    def _normalize_text(self, text: str) -> str:
        """
        Normalize text by removing extra whitespace and special characters.
        
        Args:
            text: Raw text
            
        Returns:
            Normalized text
        """
        # Remove URLs
        text = re.sub(r'http\S+|www\S+', '', text)
        
        # Remove extra whitespace
        text = ' '.join(text.split())
        
        # Remove emojis (keep basic text)
        text = text.encode('ascii', 'ignore').decode('ascii')
        
        return text.strip()
    
    def _extract_hashtags(self, text: str) -> List[str]:
        """
        Extract hashtags from text.
        
        Args:
            text: Text containing hashtags
            
        Returns:
            List of hashtags (without # symbol)
        """
        hashtags = re.findall(r'#(\w+)', text)
        return [tag.lower() for tag in hashtags]
    
    def _extract_mentions(self, text: str) -> List[str]:
        """
        Extract mentions from text.
        
        Args:
            text: Text containing mentions
            
        Returns:
            List of mentions (without @ symbol)
        """
        mentions = re.findall(r'@(\w+)', text)
        return [mention.lower() for mention in mentions]
    
    def _parse_timestamp(self, timestamp: Any) -> datetime:
        """
        Parse timestamp from various formats.
        
        Args:
            timestamp: Timestamp in various formats
            
        Returns:
            datetime object
        """
        if isinstance(timestamp, datetime):
            return timestamp
        
        if isinstance(timestamp, str):
            try:
                # Try ISO format
                return datetime.fromisoformat(timestamp.replace('Z', '+00:00'))
            except ValueError:
                try:
                    # Try common formats
                    for fmt in ['%Y-%m-%d %H:%M:%S', '%Y-%m-%dT%H:%M:%S']:
                        try:
                            return datetime.strptime(timestamp, fmt)
                        except ValueError:
                            continue
                except Exception:
                    pass
        
        # Default to current time if parsing fails
        logger.warning(f"Could not parse timestamp: {timestamp}, using current time")
        return datetime.utcnow()
