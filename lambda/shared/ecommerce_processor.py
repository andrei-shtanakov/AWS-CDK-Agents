"""
E-commerce Data Processing Module

Handles extraction and processing of data from Amazon, eBay, and other e-commerce platforms.
"""
import logging
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional

logger = logging.getLogger(__name__)


class EcommerceProcessor:
    """
    Processor for e-commerce data from multiple platforms.
    
    Extracts sales rankings, review counts, ratings, and calculates trends.
    """
    
    def __init__(self):
        """Initialize e-commerce processor."""
        self.platform_parsers = {
            'amazon': self._parse_amazon,
            'ebay': self._parse_ebay,
            'etsy': self._parse_etsy
        }
    
    def process_products(
        self,
        data: Dict[str, Any],
        platform: str
    ) -> List[Dict[str, Any]]:
        """
        Process products from a specific platform.
        
        Args:
            data: Raw data from platform
            platform: Platform name (amazon, ebay, etsy)
            
        Returns:
            List of normalized product dictionaries
        """
        parser = self.platform_parsers.get(platform.lower())
        if not parser:
            logger.warning(f"Unknown platform: {platform}, using generic parser")
            parser = self._parse_generic
        
        products = data.get('products', [])
        normalized_products = []
        
        for product in products:
            try:
                normalized = parser(product)
                if normalized:
                    normalized_products.append(normalized)
            except Exception as e:
                logger.error(f"Error parsing product from {platform}: {e}")
                continue
        
        logger.info(f"Processed {len(normalized_products)} products from {platform}")
        return normalized_products
    
    def _parse_amazon(self, product: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """
        Parse Amazon product data.
        
        Amazon format:
        {
            "asin": "B08XYZ123",
            "title": "Educational STEM Building Blocks Set",
            "category": "Toys & Games > Building Toys",
            "price": 49.99,
            "currency": "EUR",
            "sales_rank": 1523,
            "rating": 4.5,
            "review_count": 342,
            "reviews": [...],
            "availability": "In Stock",
            "timestamp": "2025-11-26T10:00:00Z"
        }
        """
        product_id = product.get('asin', '')
        if not product_id:
            return None
        
        # Extract sales ranking
        sales_rank = product.get('sales_rank', 0)
        
        # Extract review data
        review_count = product.get('review_count', 0)
        rating = product.get('rating', 0.0)
        
        # Parse category
        category = self._parse_category(product.get('category', ''))
        
        # Extract price
        price = product.get('price', 0.0)
        currency = product.get('currency', 'EUR')
        
        # Parse timestamp
        timestamp = self._parse_timestamp(product.get('timestamp'))
        
        return {
            'product_id': product_id,
            'name': product.get('title', ''),
            'platform': 'amazon',
            'category': category,
            'price': price,
            'currency': currency,
            'sales_rank': sales_rank,
            'review_count': review_count,
            'rating': rating,
            'availability': product.get('availability', 'Unknown'),
            'timestamp': timestamp,
            'reviews': product.get('reviews', [])
        }
    
    def _parse_ebay(self, product: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """
        Parse eBay product data.
        
        eBay format:
        {
            "item_id": "123456789",
            "title": "Vintage Building Blocks Collection",
            "category": "Toys & Hobbies > Building Toys",
            "price": 35.00,
            "currency": "EUR",
            "sold_count": 45,
            "rating": 4.8,
            "review_count": 28,
            "condition": "New",
            "timestamp": "2025-11-26T11:00:00Z"
        }
        """
        product_id = product.get('item_id', '')
        if not product_id:
            return None
        
        # eBay uses sold count instead of sales rank
        sold_count = product.get('sold_count', 0)
        # Convert to approximate rank (inverse relationship)
        sales_rank = max(1, 10000 - sold_count) if sold_count > 0 else 0
        
        # Extract review data
        review_count = product.get('review_count', 0)
        rating = product.get('rating', 0.0)
        
        # Parse category
        category = self._parse_category(product.get('category', ''))
        
        # Extract price
        price = product.get('price', 0.0)
        currency = product.get('currency', 'EUR')
        
        # Parse timestamp
        timestamp = self._parse_timestamp(product.get('timestamp'))
        
        return {
            'product_id': product_id,
            'name': product.get('title', ''),
            'platform': 'ebay',
            'category': category,
            'price': price,
            'currency': currency,
            'sales_rank': sales_rank,
            'sold_count': sold_count,
            'review_count': review_count,
            'rating': rating,
            'condition': product.get('condition', 'Unknown'),
            'timestamp': timestamp,
            'reviews': product.get('reviews', [])
        }
    
    def _parse_etsy(self, product: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """
        Parse Etsy product data.
        
        Etsy format:
        {
            "listing_id": "987654321",
            "title": "Handmade Wooden Educational Toys",
            "category": "Toys & Games",
            "price": 65.00,
            "currency": "EUR",
            "favorites": 120,
            "rating": 5.0,
            "review_count": 89,
            "timestamp": "2025-11-26T12:00:00Z"
        }
        """
        product_id = product.get('listing_id', '')
        if not product_id:
            return None
        
        # Etsy uses favorites as popularity metric
        favorites = product.get('favorites', 0)
        # Convert to approximate rank
        sales_rank = max(1, 5000 - favorites) if favorites > 0 else 0
        
        # Extract review data
        review_count = product.get('review_count', 0)
        rating = product.get('rating', 0.0)
        
        # Parse category
        category = self._parse_category(product.get('category', ''))
        
        # Extract price
        price = product.get('price', 0.0)
        currency = product.get('currency', 'EUR')
        
        # Parse timestamp
        timestamp = self._parse_timestamp(product.get('timestamp'))
        
        return {
            'product_id': product_id,
            'name': product.get('title', ''),
            'platform': 'etsy',
            'category': category,
            'price': price,
            'currency': currency,
            'sales_rank': sales_rank,
            'favorites': favorites,
            'review_count': review_count,
            'rating': rating,
            'timestamp': timestamp,
            'reviews': product.get('reviews', [])
        }
    
    def _parse_generic(self, product: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """
        Parse product data using generic format.
        
        Fallback parser for unknown platforms.
        """
        product_id = (
            product.get('product_id') or
            product.get('id') or
            product.get('sku') or
            ''
        )
        
        if not product_id:
            return None
        
        name = (
            product.get('name') or
            product.get('title') or
            ''
        )
        
        return {
            'product_id': product_id,
            'name': name,
            'platform': 'unknown',
            'category': self._parse_category(product.get('category', '')),
            'price': product.get('price', 0.0),
            'currency': product.get('currency', 'EUR'),
            'sales_rank': product.get('sales_rank', 0),
            'review_count': product.get('review_count', 0),
            'rating': product.get('rating', 0.0),
            'timestamp': self._parse_timestamp(product.get('timestamp')),
            'reviews': product.get('reviews', [])
        }
    
    def calculate_rating_trends(
        self,
        current_products: List[Dict[str, Any]],
        historical_products: List[Dict[str, Any]]
    ) -> Dict[str, Dict[str, Any]]:
        """
        Calculate rating trends by comparing current and historical data.
        
        Args:
            current_products: Current product data
            historical_products: Historical product data
            
        Returns:
            Dictionary mapping product_id to trend data
        """
        trends = {}
        
        # Create lookup for historical products
        historical_lookup = {
            p['product_id']: p
            for p in historical_products
        }
        
        for current in current_products:
            product_id = current['product_id']
            
            if product_id not in historical_lookup:
                # New product, no trend data
                trends[product_id] = {
                    'rating_change': 0.0,
                    'review_count_change': current['review_count'],
                    'sales_rank_change': 0,
                    'trend': 'new'
                }
                continue
            
            historical = historical_lookup[product_id]
            
            # Calculate changes
            rating_change = current['rating'] - historical['rating']
            review_count_change = current['review_count'] - historical['review_count']
            sales_rank_change = historical['sales_rank'] - current['sales_rank']  # Lower rank is better
            
            # Determine trend direction
            if rating_change > 0.2 or sales_rank_change > 100:
                trend = 'rising'
            elif rating_change < -0.2 or sales_rank_change < -100:
                trend = 'falling'
            else:
                trend = 'stable'
            
            trends[product_id] = {
                'rating_change': rating_change,
                'review_count_change': review_count_change,
                'sales_rank_change': sales_rank_change,
                'trend': trend,
                'current_rating': current['rating'],
                'historical_rating': historical['rating'],
                'current_rank': current['sales_rank'],
                'historical_rank': historical['sales_rank']
            }
        
        logger.info(f"Calculated trends for {len(trends)} products")
        return trends
    
    def extract_top_products(
        self,
        products: List[Dict[str, Any]],
        limit: int = 10,
        sort_by: str = 'sales_rank'
    ) -> List[Dict[str, Any]]:
        """
        Extract top products based on specified metric.
        
        Args:
            products: List of products
            limit: Maximum number of products to return
            sort_by: Metric to sort by (sales_rank, rating, review_count)
            
        Returns:
            List of top products
        """
        if sort_by == 'sales_rank':
            # Lower rank is better
            sorted_products = sorted(
                products,
                key=lambda p: p.get('sales_rank', float('inf'))
            )
        elif sort_by == 'rating':
            # Higher rating is better
            sorted_products = sorted(
                products,
                key=lambda p: p.get('rating', 0.0),
                reverse=True
            )
        elif sort_by == 'review_count':
            # More reviews is better
            sorted_products = sorted(
                products,
                key=lambda p: p.get('review_count', 0),
                reverse=True
            )
        else:
            logger.warning(f"Unknown sort_by: {sort_by}, using sales_rank")
            sorted_products = sorted(
                products,
                key=lambda p: p.get('sales_rank', float('inf'))
            )
        
        return sorted_products[:limit]
    
    def _parse_category(self, category: str) -> str:
        """
        Parse and normalize category string.
        
        Args:
            category: Raw category string
            
        Returns:
            Normalized category
        """
        if not category:
            return 'general'
        
        # Split by common separators
        parts = category.replace('>', '|').replace('/', '|').split('|')
        
        # Take the most specific category (usually the last one)
        if parts:
            return parts[-1].strip().lower()
        
        return 'general'
    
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
