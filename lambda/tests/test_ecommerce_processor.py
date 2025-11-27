"""
Tests for E-commerce Processor
"""
import pytest
from datetime import datetime
import sys
import os

# Add parent directory to path
parent_path = os.path.join(os.path.dirname(__file__), '..')
if parent_path not in sys.path:
    sys.path.insert(0, parent_path)

from shared.ecommerce_processor import EcommerceProcessor


class TestEcommerceProcessor:
    """Test cases for EcommerceProcessor"""
    
    @pytest.fixture
    def processor(self):
        """Create EcommerceProcessor instance"""
        return EcommerceProcessor()
    
    def test_process_amazon_products(self, processor):
        """Test processing Amazon products"""
        data = {
            'products': [
                {
                    'asin': 'B08XYZ123',
                    'title': 'Educational STEM Building Blocks',
                    'category': 'Toys & Games > Building Toys',
                    'price': 49.99,
                    'currency': 'EUR',
                    'sales_rank': 1523,
                    'rating': 4.5,
                    'review_count': 342,
                    'availability': 'In Stock',
                    'timestamp': '2025-11-26T10:00:00Z'
                }
            ]
        }
        
        products = processor.process_products(data, 'amazon')
        
        assert len(products) == 1
        assert products[0]['platform'] == 'amazon'
        assert products[0]['product_id'] == 'B08XYZ123'
        assert products[0]['sales_rank'] == 1523
        assert products[0]['rating'] == 4.5
        assert products[0]['category'] == 'building toys'
    
    def test_process_ebay_products(self, processor):
        """Test processing eBay products"""
        data = {
            'products': [
                {
                    'item_id': '123456789',
                    'title': 'Vintage Building Blocks',
                    'category': 'Toys & Hobbies > Building Toys',
                    'price': 35.00,
                    'currency': 'EUR',
                    'sold_count': 45,
                    'rating': 4.8,
                    'review_count': 28,
                    'condition': 'New',
                    'timestamp': '2025-11-26T11:00:00Z'
                }
            ]
        }
        
        products = processor.process_products(data, 'ebay')
        
        assert len(products) == 1
        assert products[0]['platform'] == 'ebay'
        assert products[0]['product_id'] == '123456789'
        assert products[0]['sold_count'] == 45
        assert products[0]['sales_rank'] > 0  # Converted from sold_count
    
    def test_process_etsy_products(self, processor):
        """Test processing Etsy products"""
        data = {
            'products': [
                {
                    'listing_id': '987654321',
                    'title': 'Handmade Wooden Educational Toys',
                    'category': 'Toys & Games',
                    'price': 65.00,
                    'currency': 'EUR',
                    'favorites': 120,
                    'rating': 5.0,
                    'review_count': 89,
                    'timestamp': '2025-11-26T12:00:00Z'
                }
            ]
        }
        
        products = processor.process_products(data, 'etsy')
        
        assert len(products) == 1
        assert products[0]['platform'] == 'etsy'
        assert products[0]['product_id'] == '987654321'
        assert products[0]['favorites'] == 120
        assert products[0]['sales_rank'] > 0  # Converted from favorites
    
    def test_calculate_rating_trends(self, processor):
        """Test rating trend calculation"""
        current_products = [
            {
                'product_id': 'ABC123',
                'rating': 4.5,
                'review_count': 100,
                'sales_rank': 500
            }
        ]
        
        historical_products = [
            {
                'product_id': 'ABC123',
                'rating': 4.0,
                'review_count': 80,
                'sales_rank': 600
            }
        ]
        
        trends = processor.calculate_rating_trends(current_products, historical_products)
        
        assert 'ABC123' in trends
        assert trends['ABC123']['rating_change'] == 0.5
        assert trends['ABC123']['review_count_change'] == 20
        assert trends['ABC123']['sales_rank_change'] == 100  # Improved rank
        assert trends['ABC123']['trend'] == 'rising'
    
    def test_calculate_rating_trends_new_product(self, processor):
        """Test rating trend for new product"""
        current_products = [
            {
                'product_id': 'NEW123',
                'rating': 4.5,
                'review_count': 10,
                'sales_rank': 1000
            }
        ]
        
        historical_products = []
        
        trends = processor.calculate_rating_trends(current_products, historical_products)
        
        assert 'NEW123' in trends
        assert trends['NEW123']['trend'] == 'new'
        assert trends['NEW123']['review_count_change'] == 10
    
    def test_extract_top_products_by_sales_rank(self, processor):
        """Test extracting top products by sales rank"""
        products = [
            {'product_id': 'A', 'sales_rank': 100, 'rating': 4.0},
            {'product_id': 'B', 'sales_rank': 50, 'rating': 4.5},
            {'product_id': 'C', 'sales_rank': 200, 'rating': 3.5}
        ]
        
        top_products = processor.extract_top_products(products, limit=2, sort_by='sales_rank')
        
        assert len(top_products) == 2
        assert top_products[0]['product_id'] == 'B'  # Lowest rank (best)
        assert top_products[1]['product_id'] == 'A'
    
    def test_extract_top_products_by_rating(self, processor):
        """Test extracting top products by rating"""
        products = [
            {'product_id': 'A', 'sales_rank': 100, 'rating': 4.0},
            {'product_id': 'B', 'sales_rank': 50, 'rating': 4.5},
            {'product_id': 'C', 'sales_rank': 200, 'rating': 3.5}
        ]
        
        top_products = processor.extract_top_products(products, limit=2, sort_by='rating')
        
        assert len(top_products) == 2
        assert top_products[0]['product_id'] == 'B'  # Highest rating
        assert top_products[1]['product_id'] == 'A'
    
    def test_extract_top_products_by_review_count(self, processor):
        """Test extracting top products by review count"""
        products = [
            {'product_id': 'A', 'review_count': 100},
            {'product_id': 'B', 'review_count': 200},
            {'product_id': 'C', 'review_count': 50}
        ]
        
        top_products = processor.extract_top_products(products, limit=2, sort_by='review_count')
        
        assert len(top_products) == 2
        assert top_products[0]['product_id'] == 'B'  # Most reviews
        assert top_products[1]['product_id'] == 'A'
    
    def test_parse_category(self, processor):
        """Test category parsing"""
        category = 'Toys & Games > Building Toys > LEGO'
        parsed = processor._parse_category(category)
        
        assert parsed == 'lego'
    
    def test_parse_category_empty(self, processor):
        """Test parsing empty category"""
        parsed = processor._parse_category('')
        
        assert parsed == 'general'
    
    def test_parse_timestamp(self, processor):
        """Test timestamp parsing"""
        timestamp = '2025-11-26T10:00:00Z'
        dt = processor._parse_timestamp(timestamp)
        
        assert isinstance(dt, datetime)
        assert dt.year == 2025
    
    def test_process_empty_products(self, processor):
        """Test processing empty products list"""
        data = {'products': []}
        products = processor.process_products(data, 'amazon')
        
        assert len(products) == 0
    
    def test_process_product_without_id(self, processor):
        """Test processing product without ID"""
        data = {
            'products': [
                {
                    'title': 'Test Product',
                    'price': 10.00
                }
            ]
        }
        
        products = processor.process_products(data, 'amazon')
        
        assert len(products) == 0
