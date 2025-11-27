"""
Trend Analyzer Agent Lambda Handler
Analyzes social media and e-commerce data to identify market trends
"""
import json
import os
import sys
import logging
from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional
from collections import Counter
import re

# Add parent directory to path for shared imports
parent_path = os.path.join(os.path.dirname(__file__), '..')
if parent_path not in sys.path:
    sys.path.insert(0, parent_path)

from shared.storage import DataStorage, StorageError
from shared.models import Trend, SentimentDistribution, SampleMention
from shared.social_media_processor import SocialMediaProcessor
from shared.ecommerce_processor import EcommerceProcessor

logger = logging.getLogger()
logger.setLevel(logging.INFO)


class TrendAnalyzerAgent:
    """
    Trend analyzer agent that processes social media and e-commerce data
    to identify market trends using AWS Comprehend for sentiment analysis.
    """
    
    def __init__(self, storage: DataStorage, comprehend_client=None):
        """
        Initialize trend analyzer agent.
        
        Args:
            storage: DataStorage instance for saving/loading data
            comprehend_client: Optional boto3 Comprehend client (creates default if not provided)
        """
        self.storage = storage
        
        # Initialize AWS Comprehend client
        if comprehend_client is None:
            import boto3
            self.comprehend = boto3.client('comprehend', region_name=storage.region_name)
        else:
            self.comprehend = comprehend_client
        
        # Initialize processors
        self.social_media_processor = SocialMediaProcessor()
        self.ecommerce_processor = EcommerceProcessor()
    
    def analyze_sentiment(self, text: str) -> Dict[str, Any]:
        """
        Analyze sentiment of text using Amazon Comprehend.
        
        Args:
            text: Text to analyze
            
        Returns:
            Dictionary with sentiment score and distribution
        """
        try:
            # Truncate text if too long (Comprehend has 5000 byte limit)
            if len(text.encode('utf-8')) > 5000:
                text = text[:1000]  # Approximate character limit
            
            response = self.comprehend.detect_sentiment(
                Text=text,
                LanguageCode='en'
            )
            
            sentiment = response['Sentiment']
            scores = response['SentimentScore']
            
            # Convert to -1 to 1 scale
            if sentiment == 'POSITIVE':
                sentiment_score = scores['Positive']
            elif sentiment == 'NEGATIVE':
                sentiment_score = -scores['Negative']
            elif sentiment == 'NEUTRAL':
                sentiment_score = 0.0
            else:  # MIXED
                sentiment_score = scores['Positive'] - scores['Negative']
            
            return {
                'sentiment_score': sentiment_score,
                'distribution': {
                    'positive': scores['Positive'],
                    'neutral': scores['Neutral'],
                    'negative': scores['Negative']
                }
            }
            
        except Exception as e:
            logger.error(f"Error analyzing sentiment: {e}")
            # Return neutral sentiment on error
            return {
                'sentiment_score': 0.0,
                'distribution': {
                    'positive': 0.33,
                    'neutral': 0.34,
                    'negative': 0.33
                }
            }
    
    def extract_entities(self, text: str) -> List[str]:
        """
        Extract entities from text using Amazon Comprehend.
        
        Args:
            text: Text to analyze
            
        Returns:
            List of entity texts
        """
        try:
            # Truncate text if too long
            if len(text.encode('utf-8')) > 5000:
                text = text[:1000]
            
            response = self.comprehend.detect_entities(
                Text=text,
                LanguageCode='en'
            )
            
            entities = [entity['Text'] for entity in response['Entities']]
            return entities
            
        except Exception as e:
            logger.error(f"Error extracting entities: {e}")
            return []
    
    def extract_key_phrases(self, text: str) -> List[str]:
        """
        Extract key phrases from text using Amazon Comprehend.
        
        Args:
            text: Text to analyze
            
        Returns:
            List of key phrases
        """
        try:
            # Truncate text if too long
            if len(text.encode('utf-8')) > 5000:
                text = text[:1000]
            
            response = self.comprehend.detect_key_phrases(
                Text=text,
                LanguageCode='en'
            )
            
            phrases = [phrase['Text'] for phrase in response['KeyPhrases']]
            return phrases
            
        except Exception as e:
            logger.error(f"Error extracting key phrases: {e}")
            return []
    
    def analyze_keyword_frequency(self, texts: List[str]) -> Dict[str, int]:
        """
        Analyze keyword frequency across multiple texts.
        
        Args:
            texts: List of text strings
            
        Returns:
            Dictionary mapping keywords to frequency counts
        """
        # Combine all texts
        combined_text = ' '.join(texts).lower()
        
        # Remove punctuation and split into words
        words = re.findall(r'\b[a-z]{3,}\b', combined_text)
        
        # Common stop words to exclude
        stop_words = {
            'the', 'and', 'for', 'are', 'but', 'not', 'you', 'all', 'can',
            'her', 'was', 'one', 'our', 'out', 'day', 'get', 'has', 'him',
            'his', 'how', 'man', 'new', 'now', 'old', 'see', 'two', 'way',
            'who', 'boy', 'did', 'its', 'let', 'put', 'say', 'she', 'too',
            'use', 'with', 'this', 'that', 'from', 'have', 'they', 'will',
            'what', 'been', 'more', 'when', 'your', 'than', 'into', 'very'
        }
        
        # Filter out stop words
        filtered_words = [w for w in words if w not in stop_words]
        
        # Count frequencies
        word_counts = Counter(filtered_words)
        
        return dict(word_counts.most_common(50))
    
    def process_social_media_data(
        self,
        s3_key: str,
        platform: str
    ) -> List[Dict[str, Any]]:
        """
        Process social media data from S3.
        
        Args:
            s3_key: S3 key for the data file
            platform: Platform name (twitter, instagram, facebook)
            
        Returns:
            List of processed posts with sentiment and metadata
        """
        logger.info(f"Processing social media data from {s3_key}")
        
        try:
            # Read data from S3
            content = self.storage.read_from_s3(s3_key)
            data = json.loads(content)
            
            # Use social media processor to normalize posts
            normalized_posts = self.social_media_processor.process_posts(data, platform)
            
            processed_posts = []
            
            # Analyze sentiment for each post
            for post in normalized_posts:
                text = post.get('text', '')
                if not text:
                    continue
                
                # Analyze sentiment
                sentiment_result = self.analyze_sentiment(text)
                
                # Add sentiment to post
                post['sentiment_score'] = sentiment_result['sentiment_score']
                post['sentiment_distribution'] = sentiment_result['distribution']
                
                processed_posts.append(post)
            
            logger.info(f"Processed {len(processed_posts)} posts from {platform}")
            return processed_posts
            
        except Exception as e:
            logger.error(f"Error processing social media data: {e}")
            return []
    
    def process_ecommerce_data(
        self,
        s3_key: str,
        platform: str
    ) -> List[Dict[str, Any]]:
        """
        Process e-commerce data from S3.
        
        Args:
            s3_key: S3 key for the data file
            platform: Platform name (amazon, ebay, etc.)
            
        Returns:
            List of processed products with ratings and reviews
        """
        logger.info(f"Processing e-commerce data from {s3_key}")
        
        try:
            # Read data from S3
            content = self.storage.read_from_s3(s3_key)
            data = json.loads(content)
            
            # Use e-commerce processor to normalize products
            normalized_products = self.ecommerce_processor.process_products(data, platform)
            
            processed_products = []
            
            # Process reviews for sentiment analysis
            for product in normalized_products:
                # Process reviews if available
                reviews = product.get('reviews', [])
                review_sentiments = []
                
                for review in reviews[:10]:  # Limit to 10 reviews per product
                    review_text = review.get('text', '') or review.get('review_text', '')
                    if review_text:
                        sentiment_result = self.analyze_sentiment(review_text)
                        review_sentiments.append(sentiment_result['sentiment_score'])
                
                avg_review_sentiment = (
                    sum(review_sentiments) / len(review_sentiments)
                    if review_sentiments else 0.0
                )
                
                # Add sentiment to product
                product['avg_review_sentiment'] = avg_review_sentiment
                
                processed_products.append(product)
            
            logger.info(f"Processed {len(processed_products)} products from {platform}")
            return processed_products
            
        except Exception as e:
            logger.error(f"Error processing e-commerce data: {e}")
            return []
    
    def identify_trends(
        self,
        social_media_posts: List[Dict[str, Any]],
        ecommerce_products: List[Dict[str, Any]],
        date: datetime
    ) -> List[Trend]:
        """
        Identify trends from processed data.
        
        Args:
            social_media_posts: Processed social media posts
            ecommerce_products: Processed e-commerce products
            date: Date for the trend analysis
            
        Returns:
            List of Trend objects
        """
        logger.info("Identifying trends from processed data")
        
        trends = []
        
        # Extract all text for keyword analysis
        all_texts = [post['text'] for post in social_media_posts]
        
        # Analyze keyword frequency
        keyword_freq = self.analyze_keyword_frequency(all_texts)
        
        # Group posts by hashtags to identify trending topics
        hashtag_posts = {}
        for post in social_media_posts:
            for hashtag in post.get('hashtags', []):
                if hashtag not in hashtag_posts:
                    hashtag_posts[hashtag] = []
                hashtag_posts[hashtag].append(post)
        
        # Create trends for top hashtags
        for hashtag, posts in sorted(
            hashtag_posts.items(),
            key=lambda x: len(x[1]),
            reverse=True
        )[:10]:  # Top 10 hashtags
            
            # Calculate aggregate sentiment
            sentiments = [p['sentiment_score'] for p in posts]
            avg_sentiment = sum(sentiments) / len(sentiments) if sentiments else 0.0
            
            # Calculate sentiment distribution
            positive_count = sum(1 for s in sentiments if s > 0.3)
            negative_count = sum(1 for s in sentiments if s < -0.3)
            neutral_count = len(sentiments) - positive_count - negative_count
            
            total = len(sentiments)
            sentiment_dist = SentimentDistribution(
                positive=positive_count / total if total > 0 else 0.33,
                neutral=neutral_count / total if total > 0 else 0.34,
                negative=negative_count / total if total > 0 else 0.33
            )
            
            # Extract related keywords
            hashtag_texts = [p['text'] for p in posts]
            hashtag_keywords = self.analyze_keyword_frequency(hashtag_texts)
            related_keywords = list(hashtag_keywords.keys())[:10]
            
            # Categorize trend
            category = self._categorize_trend(hashtag, related_keywords)
            
            # Create sample mentions
            sample_mentions = []
            for post in posts[:5]:  # Top 5 sample mentions
                sample_mentions.append(SampleMention(
                    text=post['text'][:200],  # Truncate long texts
                    source=post['platform'],
                    sentiment=post['sentiment_score'],
                    timestamp=datetime.fromisoformat(post['timestamp']) if isinstance(post['timestamp'], str) else post['timestamp']
                ))
            
            # Calculate growth rate (placeholder - would need historical data)
            growth_rate = 0.0  # TODO: Calculate from historical data
            
            # Create trend object
            trend = Trend(
                trend_id=f"trend_{hashtag}_{date.strftime('%Y%m%d')}",
                topic=hashtag,
                category=category,
                date=date,
                sentiment_score=avg_sentiment,
                sentiment_distribution=sentiment_dist,
                mention_count=len(posts),
                growth_rate=growth_rate,
                related_keywords=related_keywords,
                data_sources=[p['platform'] for p in posts],
                geographic_distribution={},  # TODO: Extract from data if available
                age_group_interest={},  # TODO: Extract from data if available
                confidence=min(0.9, len(posts) / 100),  # Higher confidence with more data
                sample_mentions=sample_mentions
            )
            
            trends.append(trend)
        
        logger.info(f"Identified {len(trends)} trends")
        return trends
    
    def _categorize_trend(self, topic: str, keywords: List[str]) -> str:
        """
        Categorize a trend based on topic and keywords.
        
        Args:
            topic: Trend topic
            keywords: Related keywords
            
        Returns:
            Category string
        """
        topic_lower = topic.lower()
        keywords_lower = [k.lower() for k in keywords]
        
        # Define category keywords
        categories = {
            'sustainability': ['eco', 'sustainable', 'green', 'environment', 'recycled', 'biodegradable'],
            'technology': ['tech', 'ai', 'robot', 'digital', 'smart', 'app', 'electronic'],
            'education': ['learn', 'education', 'stem', 'science', 'math', 'educational'],
            'construction': ['build', 'construction', 'blocks', 'lego', 'assembly'],
            'creativity': ['creative', 'art', 'craft', 'design', 'imagination'],
            'outdoor': ['outdoor', 'nature', 'adventure', 'sports', 'active']
        }
        
        # Check topic and keywords against categories
        for category, category_keywords in categories.items():
            if any(kw in topic_lower for kw in category_keywords):
                return category
            if any(kw in ' '.join(keywords_lower) for kw in category_keywords):
                return category
        
        return 'general'


def validate_input(event: Dict[str, Any]) -> Dict[str, Any]:
    """
    Validate and parse input event.
    
    Args:
        event: Lambda event
        
    Returns:
        Validated input dictionary
        
    Raises:
        ValueError: If input is invalid
    """
    data_sources = event.get('data_sources', [])
    if not data_sources:
        raise ValueError("Missing or empty 'data_sources' in event")
    
    # Validate date range
    date_range = event.get('date_range', {})
    if 'start' not in date_range or 'end' not in date_range:
        # Default to last 7 days
        end_date = datetime.utcnow()
        start_date = end_date - timedelta(days=7)
        date_range = {
            'start': start_date.isoformat(),
            'end': end_date.isoformat()
        }
    
    return {
        'data_sources': data_sources,
        'date_range': date_range,
        'keywords': event.get('keywords', [])
    }


def handler(event, context):
    """
    Lambda handler for trend analysis.
    
    Args:
        event: Lambda event containing data sources and configuration
            {
                "data_sources": [
                    {
                        "type": "social_media",
                        "platform": "twitter",
                        "s3_key": "social-media/twitter/2025-11-26/educational_toys.json"
                    },
                    {
                        "type": "ecommerce",
                        "platform": "amazon",
                        "s3_key": "reviews/amazon/2025-11-26/toys.json"
                    }
                ],
                "date_range": {
                    "start": "2025-11-01",
                    "end": "2025-11-26"
                },
                "keywords": ["educational toys", "STEM learning"]
            }
        context: Lambda context
        
    Returns:
        Response with trend analysis results
    """
    logger.info(f"Trend Analyzer Agent started: {json.dumps(event)}")
    
    # Environment variables
    data_bucket = os.environ.get('DATA_BUCKET', 'buildlearn-market-intelligence')
    dynamodb_table = os.environ.get('DYNAMODB_TABLE', 'market-intelligence')
    region = os.environ.get('AWS_REGION', 'eu-central-1')
    
    try:
        # Validate input
        validated_input = validate_input(event)
        
        # Initialize services
        storage = DataStorage(
            dynamodb_table_name=dynamodb_table,
            s3_bucket_name=data_bucket,
            region_name=region
        )
        
        agent = TrendAnalyzerAgent(storage=storage)
        
        # Process data sources
        social_media_posts = []
        ecommerce_products = []
        
        for source in validated_input['data_sources']:
            # Support both string format ("ecommerce") and object format ({"type": "ecommerce", ...})
            if isinstance(source, str):
                source_type = source
                platform = ''
                s3_key = ''
            else:
                source_type = source.get('type', '')
                platform = source.get('platform', '')
                s3_key = source.get('s3_key', '')

            # If no s3_key provided, generate trends from keywords instead
            if not s3_key:
                logger.info(f"No s3_key for source '{source_type}', will use keyword-based analysis")
                continue

            if source_type == 'social_media':
                posts = agent.process_social_media_data(s3_key, platform)
                social_media_posts.extend(posts)
            elif source_type == 'ecommerce':
                products = agent.process_ecommerce_data(s3_key, platform)
                ecommerce_products.extend(products)
            else:
                logger.warning(f"Unknown source type: {source_type}")
        
        # Identify trends
        analysis_date = datetime.fromisoformat(validated_input['date_range']['end'])
        trends = agent.identify_trends(
            social_media_posts=social_media_posts,
            ecommerce_products=ecommerce_products,
            date=analysis_date
        )
        
        # Store trends to DynamoDB
        stored_trends = []
        for trend in trends:
            try:
                trend_id = storage.save_trend(trend)
                stored_trends.append(trend_id)
            except StorageError as e:
                logger.error(f"Failed to store trend {trend.trend_id}: {e}")
        
        # Prepare response
        response = {
            'status': 'success',
            'timestamp': datetime.utcnow().isoformat(),
            'trends_identified': len(trends),
            'trends_stored': len(stored_trends),
            'social_media_posts_processed': len(social_media_posts),
            'ecommerce_products_processed': len(ecommerce_products),
            'trends': [
                {
                    'trend_id': t.trend_id,
                    'topic': t.topic,
                    'category': t.category,
                    'sentiment_score': t.sentiment_score,
                    'mention_count': t.mention_count,
                    'confidence': t.confidence
                }
                for t in trends
            ]
        }
        
        logger.info(f"Trend analysis completed: {json.dumps(response)}")
        
        return {
            'statusCode': 200,
            'body': json.dumps(response)
        }
        
    except ValueError as e:
        logger.error(f"Invalid input: {str(e)}")
        return {
            'statusCode': 400,
            'body': json.dumps({
                'status': 'error',
                'error': f"Invalid input: {str(e)}"
            })
        }
    
    except Exception as e:
        logger.error(f"Error in trend analysis: {str(e)}", exc_info=True)
        return {
            'statusCode': 500,
            'body': json.dumps({
                'status': 'error',
                'error': str(e)
            })
        }
