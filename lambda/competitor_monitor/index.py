"""
Competitor Monitor Agent Lambda Handler
Monitors competitor websites and collects product data
"""
import json
import os
import sys
import logging
from datetime import datetime
from typing import List, Dict, Any, Optional

# Add parent directory to path for shared imports
parent_path = os.path.join(os.path.dirname(__file__), '..')
if parent_path not in sys.path:
    sys.path.insert(0, parent_path)

from shared.scraper import WebScraper, ScrapingError
from shared.extractors import ProductExtractor, ExtractionError
from shared.storage import DataStorage, StorageError
from shared.models import CompetitorData, Product, PriceChange

logger = logging.getLogger()
logger.setLevel(logging.INFO)


class CompetitorMonitorAgent:
    """
    Competitor monitoring agent that scrapes competitor websites,
    extracts product data, and stores results.
    """
    
    def __init__(
        self,
        storage: DataStorage,
        scraper: Optional[WebScraper] = None
    ):
        """
        Initialize competitor monitor agent.
        
        Args:
            storage: DataStorage instance for saving data
            scraper: Optional WebScraper instance (creates default if not provided)
        """
        self.storage = storage
        self.scraper = scraper or WebScraper()
        self.extractors = {
            'generic': ProductExtractor('generic'),
            'lego': ProductExtractor('lego'),
            'amazon': ProductExtractor('amazon'),
        }
    
    def _get_extractor(self, competitor_id: str) -> ProductExtractor:
        """
        Get appropriate extractor for competitor.
        
        Args:
            competitor_id: Competitor identifier
            
        Returns:
            ProductExtractor instance
        """
        # Map competitor IDs to extractors
        if 'lego' in competitor_id.lower():
            return self.extractors['lego']
        elif 'amazon' in competitor_id.lower():
            return self.extractors['amazon']
        else:
            return self.extractors['generic']
    
    def monitor_competitor(
        self,
        competitor_id: str,
        name: str,
        website: str,
        urls: List[str]
    ) -> CompetitorData:
        """
        Monitor a single competitor by scraping their website.
        
        Args:
            competitor_id: Unique competitor identifier
            name: Competitor name
            website: Competitor website domain
            urls: List of URLs to scrape
            
        Returns:
            CompetitorData object with scraped results
            
        Raises:
            ScrapingError: If scraping fails
            StorageError: If storage fails
        """
        logger.info(f"Monitoring competitor: {competitor_id} ({name})")
        
        products = []
        raw_html_parts = []
        total_duration_ms = 0
        scrape_status = "success"
        
        extractor = self._get_extractor(competitor_id)
        
        for url in urls:
            try:
                # Scrape the page
                scraped_data, soup = self.scraper.scrape_and_parse(url)
                raw_html_parts.append(scraped_data.html)
                total_duration_ms += scraped_data.duration_ms or 0
                
                logger.info(f"Scraped {url} successfully")
                
                # Extract products
                try:
                    product = extractor.extract_product(soup, url)
                    products.append(product)
                    logger.info(f"Extracted product: {product.name}")
                except ExtractionError as e:
                    logger.warning(f"Failed to extract product from {url}: {e}")
                    # Continue with other URLs
                    
            except ScrapingError as e:
                logger.error(f"Failed to scrape {url}: {e}")
                scrape_status = "partial_failure"
                # Continue with other URLs
        
        if not products:
            scrape_status = "failure"
            logger.warning(f"No products extracted for {competitor_id}")
        
        # Store raw HTML to S3
        timestamp = datetime.utcnow()
        s3_key = f"competitors/{competitor_id}/{timestamp.strftime('%Y-%m-%d')}/raw.html"
        
        try:
            combined_html = "\n\n<!-- PAGE SEPARATOR -->\n\n".join(raw_html_parts)
            self.storage.save_to_s3(s3_key, combined_html, content_type='text/html')
            logger.info(f"Saved raw HTML to S3: {s3_key}")
        except StorageError as e:
            logger.error(f"Failed to save raw HTML to S3: {e}")
            # Continue anyway - structured data is more important
            s3_key = None
        
        # Create CompetitorData object
        competitor_data = CompetitorData(
            competitor_id=competitor_id,
            name=name,
            website=website,
            snapshot_timestamp=timestamp,
            products=products,
            pricing_changes=[],  # Will be populated by price change detection
            raw_data_s3_key=s3_key,
            scrape_duration_ms=total_duration_ms,
            scrape_status=scrape_status
        )
        
        # Store structured data to DynamoDB
        try:
            self.storage.save_competitor_data(competitor_data)
            logger.info(f"Saved competitor data to DynamoDB: {competitor_id}")
        except StorageError as e:
            logger.error(f"Failed to save competitor data to DynamoDB: {e}")
            raise
        
        return competitor_data
    
    def detect_price_changes(
        self,
        competitor_id: str,
        current_data: CompetitorData,
        threshold_percent: float = 10.0
    ) -> List[PriceChange]:
        """
        Detect price changes by comparing with historical data.
        
        Args:
            competitor_id: Competitor identifier
            current_data: Current competitor data
            threshold_percent: Minimum percentage change to report
            
        Returns:
            List of PriceChange objects
        """
        logger.info(f"Detecting price changes for {competitor_id}")
        
        price_changes = []
        
        try:
            # Get previous snapshot
            previous_data = self.storage.get_latest_competitor_snapshot(competitor_id)
            
            if not previous_data:
                logger.info(f"No previous data for {competitor_id}, skipping price change detection")
                return price_changes
            
            # Create price lookup for previous products
            previous_prices = {
                p.product_id: p.price
                for p in previous_data.products
            }
            
            # Compare prices
            for product in current_data.products:
                if product.product_id in previous_prices:
                    old_price = previous_prices[product.product_id]
                    new_price = product.price
                    
                    if old_price != new_price:
                        change_percent = ((new_price - old_price) / old_price) * 100
                        
                        if abs(change_percent) >= threshold_percent:
                            price_change = PriceChange(
                                product_id=product.product_id,
                                old_price=old_price,
                                new_price=new_price,
                                change_date=current_data.snapshot_timestamp,
                                change_percent=change_percent
                            )
                            price_changes.append(price_change)
                            
                            logger.info(
                                f"Price change detected: {product.name} "
                                f"{old_price} -> {new_price} ({change_percent:+.1f}%)"
                            )
            
        except Exception as e:
            logger.error(f"Error detecting price changes: {e}")
            # Don't fail the whole operation for price change detection
        
        return price_changes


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
    if 'competitors' not in event:
        raise ValueError("Missing 'competitors' in event")
    
    competitors = event['competitors']
    if not isinstance(competitors, list) or not competitors:
        raise ValueError("'competitors' must be a non-empty list")
    
    # Validate each competitor entry
    for comp in competitors:
        if not isinstance(comp, dict):
            raise ValueError("Each competitor must be a dictionary")
        
        required_fields = ['competitor_id', 'name', 'website', 'urls']
        for field in required_fields:
            if field not in comp:
                raise ValueError(f"Missing required field '{field}' in competitor")
        
        if not isinstance(comp['urls'], list) or not comp['urls']:
            raise ValueError(f"'urls' must be a non-empty list for competitor {comp['competitor_id']}")
    
    return {
        'competitors': competitors,
        'scrape_depth': event.get('scrape_depth', 'full'),
        'detect_price_changes': event.get('detect_price_changes', True),
        'price_change_threshold': event.get('price_change_threshold', 10.0)
    }


def handler(event, context):
    """
    Lambda handler for competitor monitoring.
    
    Args:
        event: Lambda event containing competitor list and configuration
            {
                "competitors": [
                    {
                        "competitor_id": "lego",
                        "name": "LEGO Group",
                        "website": "lego.com",
                        "urls": ["https://www.lego.com/product1", ...]
                    }
                ],
                "scrape_depth": "full|quick",
                "detect_price_changes": true,
                "price_change_threshold": 10.0
            }
        context: Lambda context
        
    Returns:
        Response with monitoring results
    """
    logger.info(f"Competitor Monitor Agent started: {json.dumps(event)}")
    
    # Environment variables
    data_bucket = os.environ.get('DATA_BUCKET', 'buildlearn-market-intelligence')
    dynamodb_table = os.environ.get('COMPETITORS_TABLE', os.environ.get('DYNAMODB_TABLE', 'market-intelligence'))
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
        
        agent = CompetitorMonitorAgent(storage=storage)
        
        # Monitor each competitor
        results = []
        total_products = 0
        total_price_changes = 0
        
        for comp in validated_input['competitors']:
            try:
                # Monitor competitor
                competitor_data = agent.monitor_competitor(
                    competitor_id=comp['competitor_id'],
                    name=comp['name'],
                    website=comp['website'],
                    urls=comp['urls']
                )
                
                # Detect price changes if enabled
                price_changes = []
                if validated_input['detect_price_changes']:
                    price_changes = agent.detect_price_changes(
                        competitor_id=comp['competitor_id'],
                        current_data=competitor_data,
                        threshold_percent=validated_input['price_change_threshold']
                    )
                    
                    # Update competitor data with price changes
                    if price_changes:
                        competitor_data.pricing_changes = price_changes
                        storage.save_competitor_data(competitor_data)
                
                results.append({
                    'competitor_id': comp['competitor_id'],
                    'status': competitor_data.scrape_status,
                    'products_collected': len(competitor_data.products),
                    'price_changes_detected': len(price_changes),
                    'duration_ms': competitor_data.scrape_duration_ms
                })
                
                total_products += len(competitor_data.products)
                total_price_changes += len(price_changes)
                
            except Exception as e:
                logger.error(f"Error monitoring competitor {comp['competitor_id']}: {e}", exc_info=True)
                results.append({
                    'competitor_id': comp['competitor_id'],
                    'status': 'error',
                    'error': str(e)
                })
        
        # Prepare response
        response = {
            'status': 'success',
            'timestamp': datetime.utcnow().isoformat(),
            'competitors_monitored': len(validated_input['competitors']),
            'products_collected': total_products,
            'price_changes_detected': total_price_changes,
            'results': results
        }
        
        logger.info(f"Competitor monitoring completed: {json.dumps(response)}")
        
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
        logger.error(f"Error in competitor monitoring: {str(e)}", exc_info=True)
        return {
            'statusCode': 500,
            'body': json.dumps({
                'status': 'error',
                'error': str(e)
            })
        }
