"""
Product data extraction utilities for the AI Market Research Platform.

This module provides utilities for extracting product information from
e-commerce websites with:
- Selector-based extraction for common platforms
- Price parsing with currency detection
- Age range extraction
- Feature list extraction
"""

import re
import logging
from typing import Optional, List, Dict, Any
from decimal import Decimal, InvalidOperation

from bs4 import BeautifulSoup, Tag

from .models import Product, Currency

logger = logging.getLogger(__name__)


class ExtractionError(Exception):
    """Base exception for extraction errors"""
    pass


class PriceParser:
    """
    Parser for extracting prices and currencies from text.
    
    Handles various price formats and currency symbols.
    """
    
    # Currency symbols and their codes
    CURRENCY_SYMBOLS = {
        '€': Currency.EUR,
        '$': Currency.USD,
        '£': Currency.GBP,
        'EUR': Currency.EUR,
        'USD': Currency.USD,
        'GBP': Currency.GBP,
    }
    
    # Regex patterns for price extraction
    PRICE_PATTERNS = [
        # €149.99, $149.99, £149.99
        r'([€$£])\s*(\d+[.,]\d{2})',
        # 149.99 EUR, 149.99 USD
        r'(\d+[.,]\d{2})\s*(EUR|USD|GBP)',
        # 149,99 (European format)
        r'(\d+),(\d{2})\s*([€$£])?',
        # 149.99 (US format)
        r'(\d+)\.(\d{2})\s*([€$£])?',
    ]
    
    @classmethod
    def parse_price(cls, text: str, default_currency: Currency = Currency.EUR) -> tuple[float, Currency]:
        """
        Parse price and currency from text.
        
        Args:
            text: Text containing price information
            default_currency: Currency to use if none detected
            
        Returns:
            Tuple of (price, currency)
            
        Raises:
            ExtractionError: If price cannot be parsed
        """
        if not text:
            raise ExtractionError("Empty price text")
        
        text = text.strip()
        
        for pattern in cls.PRICE_PATTERNS:
            match = re.search(pattern, text)
            if match:
                groups = match.groups()
                
                # Extract currency
                currency = default_currency
                for group in groups:
                    if group and group in cls.CURRENCY_SYMBOLS:
                        currency = cls.CURRENCY_SYMBOLS[group]
                        break
                
                # Extract price value
                # Find numeric groups
                numeric_parts = [g for g in groups if g and re.match(r'\d+', g)]
                if len(numeric_parts) >= 2:
                    # Has integer and decimal parts
                    price_str = f"{numeric_parts[0]}.{numeric_parts[1]}"
                elif len(numeric_parts) == 1:
                    price_str = numeric_parts[0].replace(',', '.')
                else:
                    continue
                
                try:
                    price = float(price_str)
                    if price > 0:
                        return price, currency
                except (ValueError, InvalidOperation):
                    continue
        
        raise ExtractionError(f"Could not parse price from: {text}")


class AgeRangeParser:
    """
    Parser for extracting age ranges from text.
    
    Handles various age range formats.
    """
    
    # Regex patterns for age range extraction
    AGE_PATTERNS = [
        # "8-12 years", "8-12 yrs", "8-12"
        r'(\d+)\s*[-–]\s*(\d+)\s*(?:years?|yrs?)?',
        # "Ages 8-12", "Age 8-12"
        r'ages?\s*(\d+)\s*[-–]\s*(\d+)',
        # "8+ years", "8+"
        r'(\d+)\+\s*(?:years?|yrs?)?',
        # "For ages 8 and up"
        r'for\s+ages?\s+(\d+)\s+and\s+up',
    ]
    
    @classmethod
    def parse_age_range(cls, text: str) -> str:
        """
        Parse age range from text.
        
        Args:
            text: Text containing age range information
            
        Returns:
            Normalized age range string (e.g., "8-12", "8+")
            
        Raises:
            ExtractionError: If age range cannot be parsed
        """
        if not text:
            raise ExtractionError("Empty age range text")
        
        text = text.lower().strip()
        
        for pattern in cls.AGE_PATTERNS:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                groups = match.groups()
                
                if len(groups) >= 2 and groups[1]:
                    # Range format: "8-12"
                    min_age = int(groups[0])
                    max_age = int(groups[1])
                    return f"{min_age}-{max_age}"
                elif len(groups) >= 1:
                    # Plus format: "8+"
                    min_age = int(groups[0])
                    return f"{min_age}+"
        
        raise ExtractionError(f"Could not parse age range from: {text}")


class FeatureExtractor:
    """
    Extractor for product features from HTML.
    
    Handles various list formats and structures.
    """
    
    @staticmethod
    def extract_from_list(soup: BeautifulSoup, selector: str) -> List[str]:
        """
        Extract features from a list (ul/ol) element.
        
        Args:
            soup: BeautifulSoup object
            selector: CSS selector for the list element
            
        Returns:
            List of feature strings
        """
        features = []
        list_element = soup.select_one(selector)
        
        if list_element:
            items = list_element.find_all('li')
            for item in items:
                text = item.get_text(strip=True)
                if text:
                    features.append(text)
        
        return features
    
    @staticmethod
    def extract_from_elements(soup: BeautifulSoup, selector: str) -> List[str]:
        """
        Extract features from multiple elements.
        
        Args:
            soup: BeautifulSoup object
            selector: CSS selector for feature elements
            
        Returns:
            List of feature strings
        """
        features = []
        elements = soup.select(selector)
        
        for element in elements:
            text = element.get_text(strip=True)
            if text:
                features.append(text)
        
        return features
    
    @staticmethod
    def extract_from_text(text: str, delimiter: str = ',') -> List[str]:
        """
        Extract features from delimited text.
        
        Args:
            text: Text containing features
            delimiter: Delimiter separating features
            
        Returns:
            List of feature strings
        """
        if not text:
            return []
        
        features = [f.strip() for f in text.split(delimiter)]
        return [f for f in features if f]


class ProductExtractor:
    """
    Main product data extractor with platform-specific configurations.
    
    Supports common e-commerce platforms with configurable selectors.
    """
    
    # Platform-specific selector configurations
    PLATFORM_CONFIGS = {
        'generic': {
            'name': ['h1.product-title', 'h1.product-name', '.product-title', 'h1'],
            'price': ['.price', '.product-price', '[itemprop="price"]', '.cost'],
            'age_range': ['.age-range', '.recommended-age', '[data-age]'],
            'features': ['ul.features', '.features ul', '.product-features ul', '.specs ul'],
            'description': ['.description', '.product-description', '[itemprop="description"]'],
        },
        'lego': {
            'name': ['h1[data-test="product-overview-name"]', 'h1.product-name'],
            'price': ['span[data-test="product-price"]', '.product-price'],
            'age_range': ['[data-test="ages-value"]', '.age-recommendation'],
            'features': ['.product-features ul', '.key-features ul'],
            'description': ['.product-description', '[data-test="product-description"]'],
        },
        'amazon': {
            'name': ['#productTitle', 'h1.product-title'],
            'price': ['#priceblock_ourprice', '#priceblock_dealprice', '.a-price-whole'],
            'age_range': ['#productDetails_detailBullets_sections1 th:contains("Age") + td'],
            'features': ['#feature-bullets ul', '.a-unordered-list.a-vertical'],
            'description': ['#productDescription', '#feature-bullets'],
        },
    }
    
    def __init__(self, platform: str = 'generic'):
        """
        Initialize product extractor.
        
        Args:
            platform: Platform identifier (generic, lego, amazon, etc.)
        """
        self.platform = platform
        self.config = self.PLATFORM_CONFIGS.get(platform, self.PLATFORM_CONFIGS['generic'])
        self.price_parser = PriceParser()
        self.age_parser = AgeRangeParser()
        self.feature_extractor = FeatureExtractor()
    
    def _extract_with_selectors(
        self,
        soup: BeautifulSoup,
        selectors: List[str],
        extract_func=None
    ) -> Optional[str]:
        """
        Try multiple selectors until one succeeds.
        
        Args:
            soup: BeautifulSoup object
            selectors: List of CSS selectors to try
            extract_func: Optional function to extract text from element
            
        Returns:
            Extracted text or None
        """
        for selector in selectors:
            try:
                element = soup.select_one(selector)
                if element:
                    if extract_func:
                        return extract_func(element)
                    return element.get_text(strip=True)
            except Exception as e:
                logger.debug(f"Selector {selector} failed: {e}")
                continue
        
        return None
    
    def extract_product(
        self,
        soup: BeautifulSoup,
        url: str,
        product_id: Optional[str] = None,
        default_currency: Currency = Currency.EUR
    ) -> Product:
        """
        Extract product data from HTML.
        
        Args:
            soup: BeautifulSoup object of product page
            url: Product URL
            product_id: Optional product ID (generated if not provided)
            default_currency: Default currency if not detected
            
        Returns:
            Product object
            
        Raises:
            ExtractionError: If required fields cannot be extracted
        """
        # Extract name
        name = self._extract_with_selectors(soup, self.config['name'])
        if not name:
            raise ExtractionError("Could not extract product name")
        
        # Extract price
        price_text = self._extract_with_selectors(soup, self.config['price'])
        if not price_text:
            raise ExtractionError("Could not extract product price")
        
        try:
            price, currency = self.price_parser.parse_price(price_text, default_currency)
        except ExtractionError as e:
            raise ExtractionError(f"Could not parse price: {e}")
        
        # Extract age range
        age_text = self._extract_with_selectors(soup, self.config['age_range'])
        if not age_text:
            # Try to find age in description or other text
            description = self._extract_with_selectors(soup, self.config['description'])
            if description:
                try:
                    age_range = self.age_parser.parse_age_range(description)
                except ExtractionError:
                    age_range = "Unknown"
            else:
                age_range = "Unknown"
        else:
            try:
                age_range = self.age_parser.parse_age_range(age_text)
            except ExtractionError:
                age_range = age_text  # Use raw text if parsing fails
        
        # Extract features
        features = []
        for selector in self.config['features']:
            try:
                extracted = self.feature_extractor.extract_from_list(soup, selector)
                if extracted:
                    features.extend(extracted)
                    break  # Stop after first successful extraction
            except Exception as e:
                logger.debug(f"Feature extraction with {selector} failed: {e}")
        
        # Determine category (simplified - could be enhanced)
        category = self._infer_category(name, features)
        
        # Generate product ID if not provided
        if not product_id:
            # Simple ID generation from URL
            product_id = re.sub(r'[^a-z0-9_]', '_', url.lower())[-100:]
        
        return Product(
            product_id=product_id,
            name=name,
            price=price,
            currency=currency,
            age_range=age_range,
            category=category,
            features=features,
            url=url
        )
    
    def _infer_category(self, name: str, features: List[str]) -> str:
        """
        Infer product category from name and features.
        
        Args:
            name: Product name
            features: Product features
            
        Returns:
            Category string
        """
        text = (name + ' ' + ' '.join(features)).lower()
        
        # Simple keyword-based categorization
        if any(word in text for word in ['construction', 'building', 'blocks', 'brick']):
            return 'construction'
        elif any(word in text for word in ['robot', 'coding', 'programming', 'stem']):
            return 'stem'
        elif any(word in text for word in ['doll', 'figure', 'action']):
            return 'figures'
        elif any(word in text for word in ['puzzle', 'brain', 'logic']):
            return 'puzzles'
        elif any(word in text for word in ['art', 'craft', 'creative']):
            return 'arts_crafts'
        else:
            return 'general'
    
    def extract_multiple_products(
        self,
        soup: BeautifulSoup,
        product_selector: str,
        base_url: str
    ) -> List[Product]:
        """
        Extract multiple products from a listing page.
        
        Args:
            soup: BeautifulSoup object of listing page
            product_selector: CSS selector for product containers
            base_url: Base URL for resolving relative links
            
        Returns:
            List of Product objects
        """
        products = []
        product_elements = soup.select(product_selector)
        
        for element in product_elements:
            try:
                # Create a mini-soup for this product
                product_soup = BeautifulSoup(str(element), 'lxml')
                
                # Extract product URL
                link = element.find('a', href=True)
                if link:
                    url = link['href']
                    if not url.startswith('http'):
                        from urllib.parse import urljoin
                        url = urljoin(base_url, url)
                else:
                    logger.warning("Product element has no link, skipping")
                    continue
                
                # Extract product (may fail for some products)
                product = self.extract_product(product_soup, url)
                products.append(product)
                
            except ExtractionError as e:
                logger.warning(f"Failed to extract product: {e}")
                continue
            except Exception as e:
                logger.error(f"Unexpected error extracting product: {e}")
                continue
        
        return products
