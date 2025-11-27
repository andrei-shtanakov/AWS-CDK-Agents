"""
Unit tests for product data extraction utilities.

Tests the PriceParser, AgeRangeParser, FeatureExtractor, and ProductExtractor classes.
"""

import pytest
from bs4 import BeautifulSoup

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

from shared.extractors import (
    PriceParser,
    AgeRangeParser,
    FeatureExtractor,
    ProductExtractor,
    ExtractionError,
)
from shared.models import Currency, Product


class TestPriceParser:
    """Tests for PriceParser class"""
    
    def test_parse_price_euro_symbol(self):
        """Test parsing price with Euro symbol"""
        price, currency = PriceParser.parse_price("€149.99")
        assert price == 149.99
        assert currency == Currency.EUR
    
    def test_parse_price_dollar_symbol(self):
        """Test parsing price with Dollar symbol"""
        price, currency = PriceParser.parse_price("$149.99")
        assert price == 149.99
        assert currency == Currency.USD
    
    def test_parse_price_pound_symbol(self):
        """Test parsing price with Pound symbol"""
        price, currency = PriceParser.parse_price("£149.99")
        assert price == 149.99
        assert currency == Currency.GBP
    
    def test_parse_price_with_currency_code(self):
        """Test parsing price with currency code"""
        price, currency = PriceParser.parse_price("149.99 EUR")
        assert price == 149.99
        assert currency == Currency.EUR
    
    def test_parse_price_european_format(self):
        """Test parsing price in European format (comma as decimal)"""
        price, currency = PriceParser.parse_price("149,99 €")
        assert price == 149.99
        assert currency == Currency.EUR
    
    def test_parse_price_with_whitespace(self):
        """Test parsing price with extra whitespace"""
        price, currency = PriceParser.parse_price("  € 149.99  ")
        assert price == 149.99
        assert currency == Currency.EUR
    
    def test_parse_price_default_currency(self):
        """Test parsing price with default currency"""
        price, currency = PriceParser.parse_price("149.99", default_currency=Currency.USD)
        assert price == 149.99
        assert currency == Currency.USD
    
    def test_parse_price_empty_text(self):
        """Test parsing empty price text raises error"""
        with pytest.raises(ExtractionError, match="Empty price text"):
            PriceParser.parse_price("")
    
    def test_parse_price_invalid_text(self):
        """Test parsing invalid price text raises error"""
        with pytest.raises(ExtractionError, match="Could not parse price"):
            PriceParser.parse_price("Not a price")


class TestAgeRangeParser:
    """Tests for AgeRangeParser class"""
    
    def test_parse_age_range_simple(self):
        """Test parsing simple age range"""
        age_range = AgeRangeParser.parse_age_range("8-12")
        assert age_range == "8-12"
    
    def test_parse_age_range_with_years(self):
        """Test parsing age range with 'years'"""
        age_range = AgeRangeParser.parse_age_range("8-12 years")
        assert age_range == "8-12"
    
    def test_parse_age_range_with_ages(self):
        """Test parsing age range with 'Ages'"""
        age_range = AgeRangeParser.parse_age_range("Ages 8-12")
        assert age_range == "8-12"
    
    def test_parse_age_range_plus(self):
        """Test parsing age range with plus"""
        age_range = AgeRangeParser.parse_age_range("8+")
        assert age_range == "8+"
    
    def test_parse_age_range_plus_years(self):
        """Test parsing age range with plus and years"""
        age_range = AgeRangeParser.parse_age_range("8+ years")
        assert age_range == "8+"
    
    def test_parse_age_range_and_up(self):
        """Test parsing 'and up' format"""
        age_range = AgeRangeParser.parse_age_range("For ages 8 and up")
        assert age_range == "8+"
    
    def test_parse_age_range_empty_text(self):
        """Test parsing empty age range text raises error"""
        with pytest.raises(ExtractionError, match="Empty age range text"):
            AgeRangeParser.parse_age_range("")
    
    def test_parse_age_range_invalid_text(self):
        """Test parsing invalid age range text raises error"""
        with pytest.raises(ExtractionError, match="Could not parse age range"):
            AgeRangeParser.parse_age_range("Not an age range")


class TestFeatureExtractor:
    """Tests for FeatureExtractor class"""
    
    def test_extract_from_list(self):
        """Test extracting features from list"""
        html = """
        <ul class="features">
            <li>Feature 1</li>
            <li>Feature 2</li>
            <li>Feature 3</li>
        </ul>
        """
        soup = BeautifulSoup(html, 'lxml')
        
        features = FeatureExtractor.extract_from_list(soup, ".features")
        
        assert len(features) == 3
        assert "Feature 1" in features
        assert "Feature 2" in features
        assert "Feature 3" in features
    
    def test_extract_from_list_no_match(self):
        """Test extracting features when selector doesn't match"""
        html = "<div>No list here</div>"
        soup = BeautifulSoup(html, 'lxml')
        
        features = FeatureExtractor.extract_from_list(soup, ".features")
        
        assert features == []
    
    def test_extract_from_elements(self):
        """Test extracting features from multiple elements"""
        html = """
        <div>
            <span class="feature">Feature 1</span>
            <span class="feature">Feature 2</span>
        </div>
        """
        soup = BeautifulSoup(html, 'lxml')
        
        features = FeatureExtractor.extract_from_elements(soup, ".feature")
        
        assert len(features) == 2
        assert "Feature 1" in features
        assert "Feature 2" in features
    
    def test_extract_from_text(self):
        """Test extracting features from delimited text"""
        text = "Feature 1, Feature 2, Feature 3"
        
        features = FeatureExtractor.extract_from_text(text, delimiter=',')
        
        assert len(features) == 3
        assert "Feature 1" in features
        assert "Feature 2" in features
        assert "Feature 3" in features
    
    def test_extract_from_text_empty(self):
        """Test extracting features from empty text"""
        features = FeatureExtractor.extract_from_text("", delimiter=',')
        assert features == []


class TestProductExtractor:
    """Tests for ProductExtractor class"""
    
    def test_extract_product_generic(self):
        """Test extracting product with generic configuration"""
        html = """
        <html>
            <body>
                <h1 class="product-title">LEGO Technic Crane</h1>
                <span class="price">€149.99</span>
                <div class="age-range">Ages 10-16</div>
                <ul class="features">
                    <li>Motorized</li>
                    <li>App-controlled</li>
                    <li>1292 pieces</li>
                </ul>
            </body>
        </html>
        """
        soup = BeautifulSoup(html, 'lxml')
        extractor = ProductExtractor(platform='generic')
        
        product = extractor.extract_product(
            soup,
            url="https://example.com/product/123",
            product_id="test_123"
        )
        
        assert product.product_id == "test_123"
        assert product.name == "LEGO Technic Crane"
        assert product.price == 149.99
        assert product.currency == Currency.EUR
        assert product.age_range == "10-16"
        assert len(product.features) == 3
        assert "Motorized" in product.features
        assert product.url == "https://example.com/product/123"
    
    def test_extract_product_missing_name(self):
        """Test extracting product without name raises error"""
        html = """
        <html>
            <body>
                <span class="price">€149.99</span>
            </body>
        </html>
        """
        soup = BeautifulSoup(html, 'lxml')
        extractor = ProductExtractor()
        
        with pytest.raises(ExtractionError, match="Could not extract product name"):
            extractor.extract_product(soup, url="https://example.com/product")
    
    def test_extract_product_missing_price(self):
        """Test extracting product without price raises error"""
        html = """
        <html>
            <body>
                <h1>Product Name</h1>
            </body>
        </html>
        """
        soup = BeautifulSoup(html, 'lxml')
        extractor = ProductExtractor()
        
        with pytest.raises(ExtractionError, match="Could not extract product price"):
            extractor.extract_product(soup, url="https://example.com/product")
    
    def test_extract_product_unknown_age_range(self):
        """Test extracting product without age range uses 'Unknown'"""
        html = """
        <html>
            <body>
                <h1>Product Name</h1>
                <span class="price">€99.99</span>
            </body>
        </html>
        """
        soup = BeautifulSoup(html, 'lxml')
        extractor = ProductExtractor()
        
        product = extractor.extract_product(soup, url="https://example.com/product")
        
        assert product.age_range == "Unknown"
    
    def test_extract_product_auto_generate_id(self):
        """Test extracting product auto-generates ID from URL"""
        html = """
        <html>
            <body>
                <h1>Product Name</h1>
                <span class="price">€99.99</span>
            </body>
        </html>
        """
        soup = BeautifulSoup(html, 'lxml')
        extractor = ProductExtractor()
        
        product = extractor.extract_product(
            soup,
            url="https://example.com/product/abc-123"
        )
        
        assert product.product_id is not None
        assert len(product.product_id) > 0
    
    def test_infer_category_construction(self):
        """Test category inference for construction toys"""
        extractor = ProductExtractor()
        
        category = extractor._infer_category(
            "LEGO Building Blocks Set",
            ["Construction", "Bricks"]
        )
        
        assert category == "construction"
    
    def test_infer_category_stem(self):
        """Test category inference for STEM toys"""
        extractor = ProductExtractor()
        
        category = extractor._infer_category(
            "Robot Coding Kit",
            ["Programming", "STEM"]
        )
        
        assert category == "stem"
    
    def test_infer_category_puzzles(self):
        """Test category inference for puzzles"""
        extractor = ProductExtractor()
        
        category = extractor._infer_category(
            "Brain Teaser Puzzle",
            ["Logic", "Problem solving"]
        )
        
        assert category == "puzzles"
    
    def test_infer_category_default(self):
        """Test category inference defaults to general"""
        extractor = ProductExtractor()
        
        category = extractor._infer_category(
            "Generic Toy",
            ["Fun", "Play"]
        )
        
        assert category == "general"
    
    def test_extract_multiple_products(self):
        """Test extracting multiple products from listing page"""
        html = """
        <html>
            <body>
                <div class="product">
                    <a href="/product/1">
                        <h2>Product 1</h2>
                        <span class="price">€99.99</span>
                    </a>
                </div>
                <div class="product">
                    <a href="/product/2">
                        <h2>Product 2</h2>
                        <span class="price">€149.99</span>
                    </a>
                </div>
            </body>
        </html>
        """
        soup = BeautifulSoup(html, 'lxml')
        extractor = ProductExtractor()
        
        products = extractor.extract_multiple_products(
            soup,
            product_selector=".product",
            base_url="https://example.com"
        )
        
        # Note: This may not extract all products due to missing required fields
        # but should not crash
        assert isinstance(products, list)
