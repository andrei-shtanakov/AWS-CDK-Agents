"""
Data storage service for DynamoDB and S3 operations.

This module provides an abstraction layer for storing and retrieving
data from AWS DynamoDB and S3, with built-in error handling and retries.
"""

import json
import logging
from typing import List, Dict, Any, Optional, Tuple
from datetime import datetime, timedelta
from decimal import Decimal
import boto3
from botocore.exceptions import ClientError
from botocore.config import Config

from .models import CompetitorData, Trend, Insight, Report
from .pii_anonymizer import get_anonymizer

# Configure logging
logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)


class DecimalEncoder(json.JSONEncoder):
    """JSON encoder that handles Decimal types from DynamoDB"""
    def default(self, obj):
        if isinstance(obj, Decimal):
            return float(obj)
        return super(DecimalEncoder, self).default(obj)


class StorageError(Exception):
    """Base exception for storage operations"""
    pass


class DataStorage:
    """
    Abstraction layer for DynamoDB and S3 operations.
    
    Provides methods for saving and querying competitor data, trends,
    insights, and reports with automatic retry logic and error handling.
    """
    
    def __init__(
        self,
        dynamodb_table_name: str,
        s3_bucket_name: str,
        region_name: str = 'eu-central-1',
        max_retries: int = 3,
        enable_pii_anonymization: bool = True
    ):
        """
        Initialize DataStorage service.
        
        Args:
            dynamodb_table_name: Name of the DynamoDB table
            s3_bucket_name: Name of the S3 bucket
            region_name: AWS region name
            max_retries: Maximum number of retry attempts
            enable_pii_anonymization: Whether to anonymize PII before storage
        """
        self.dynamodb_table_name = dynamodb_table_name
        self.s3_bucket_name = s3_bucket_name
        self.region_name = region_name
        self.enable_pii_anonymization = enable_pii_anonymization
        
        # Configure boto3 with retry logic
        config = Config(
            region_name=region_name,
            retries={
                'max_attempts': max_retries,
                'mode': 'adaptive'
            }
        )
        
        self.dynamodb = boto3.resource('dynamodb', config=config)
        self.dynamodb_client = boto3.client('dynamodb', config=config)
        self.s3_client = boto3.client('s3', config=config)
        self.table = self.dynamodb.Table(dynamodb_table_name)
        
        # Initialize PII anonymizer if enabled
        if self.enable_pii_anonymization:
            self.anonymizer = get_anonymizer()
            logger.info("PII anonymization enabled")
        else:
            self.anonymizer = None
            logger.info("PII anonymization disabled")
        
        logger.info(f"Initialized DataStorage with table={dynamodb_table_name}, bucket={s3_bucket_name}")
    
    def _convert_floats_to_decimal(self, obj: Any) -> Any:
        """
        Convert float values to Decimal for DynamoDB compatibility.
        
        Args:
            obj: Object to convert
            
        Returns:
            Object with floats converted to Decimal
        """
        if isinstance(obj, float):
            return Decimal(str(obj))
        elif isinstance(obj, dict):
            return {k: self._convert_floats_to_decimal(v) for k, v in obj.items()}
        elif isinstance(obj, list):
            return [self._convert_floats_to_decimal(item) for item in obj]
        return obj
    
    def _convert_decimals_to_float(self, obj: Any) -> Any:
        """
        Convert Decimal values to float for JSON serialization.
        
        Args:
            obj: Object to convert
            
        Returns:
            Object with Decimals converted to float
        """
        if isinstance(obj, Decimal):
            return float(obj)
        elif isinstance(obj, dict):
            return {k: self._convert_decimals_to_float(v) for k, v in obj.items()}
        elif isinstance(obj, list):
            return [self._convert_decimals_to_float(item) for item in obj]
        return obj
    
    # Competitor Data Methods
    
    def save_competitor_data(self, data: CompetitorData) -> str:
        """
        Save competitor data to DynamoDB.
        
        Args:
            data: CompetitorData instance
            
        Returns:
            Competitor ID
            
        Raises:
            StorageError: If save operation fails
        """
        try:
            item = data.to_dynamodb()
            
            # Anonymize PII if enabled
            if self.enable_pii_anonymization and self.anonymizer:
                item = self.anonymizer.sanitize_for_storage(item)
            
            item = self._convert_floats_to_decimal(item)
            
            self.table.put_item(Item=item)
            
            logger.info(f"Saved competitor data: {data.competitor_id} at {data.snapshot_timestamp}")
            return data.competitor_id
            
        except ClientError as e:
            error_msg = f"Failed to save competitor data: {e.response['Error']['Message']}"
            logger.error(error_msg)
            raise StorageError(error_msg) from e
    
    def query_competitors(
        self,
        competitor_id: Optional[str] = None,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
        limit: int = 100
    ) -> List[CompetitorData]:
        """
        Query competitor data from DynamoDB.
        
        Args:
            competitor_id: Optional competitor ID to filter by
            start_date: Optional start date for time range
            end_date: Optional end date for time range
            limit: Maximum number of results
            
        Returns:
            List of CompetitorData instances
            
        Raises:
            StorageError: If query operation fails
        """
        try:
            items = []
            
            if competitor_id:
                # Query specific competitor
                key_condition = 'PK = :pk'
                expression_values = {':pk': f'COMPETITOR#{competitor_id}'}
                
                if start_date:
                    key_condition += ' AND SK >= :start'
                    expression_values[':start'] = f'SNAPSHOT#{start_date.isoformat()}'
                
                if end_date:
                    key_condition += ' AND SK <= :end'
                    expression_values[':end'] = f'SNAPSHOT#{end_date.isoformat()}'
                
                response = self.table.query(
                    KeyConditionExpression=key_condition,
                    ExpressionAttributeValues=expression_values,
                    Limit=limit
                )
                items = response.get('Items', [])
            else:
                # Scan all competitors (less efficient, use sparingly)
                response = self.table.scan(
                    FilterExpression='begins_with(PK, :prefix)',
                    ExpressionAttributeValues={':prefix': 'COMPETITOR#'},
                    Limit=limit
                )
                items = response.get('Items', [])
            
            # Convert to CompetitorData objects
            items = [self._convert_decimals_to_float(item) for item in items]
            competitors = [CompetitorData.from_dynamodb(item) for item in items]
            
            logger.info(f"Queried {len(competitors)} competitor records")
            return competitors
            
        except ClientError as e:
            error_msg = f"Failed to query competitors: {e.response['Error']['Message']}"
            logger.error(error_msg)
            raise StorageError(error_msg) from e
    
    def get_latest_competitor_snapshot(self, competitor_id: str) -> Optional[CompetitorData]:
        """
        Get the most recent snapshot for a competitor.
        
        Args:
            competitor_id: Competitor ID
            
        Returns:
            CompetitorData instance or None if not found
        """
        try:
            response = self.table.query(
                KeyConditionExpression='PK = :pk',
                ExpressionAttributeValues={':pk': f'COMPETITOR#{competitor_id}'},
                ScanIndexForward=False,  # Descending order
                Limit=1
            )
            
            items = response.get('Items', [])
            if not items:
                return None
            
            item = self._convert_decimals_to_float(items[0])
            return CompetitorData.from_dynamodb(item)
            
        except ClientError as e:
            logger.error(f"Failed to get latest snapshot: {e.response['Error']['Message']}")
            return None
    
    # Trend Methods
    
    def save_trend(self, trend: Trend) -> str:
        """
        Save trend data to DynamoDB.
        
        Args:
            trend: Trend instance
            
        Returns:
            Trend ID
            
        Raises:
            StorageError: If save operation fails
        """
        try:
            item = trend.to_dynamodb()
            
            # Anonymize PII if enabled
            if self.enable_pii_anonymization and self.anonymizer:
                item = self.anonymizer.sanitize_for_storage(item)
            
            item = self._convert_floats_to_decimal(item)
            
            self.table.put_item(Item=item)
            
            logger.info(f"Saved trend: {trend.trend_id} for date {trend.date}")
            return trend.trend_id
            
        except ClientError as e:
            error_msg = f"Failed to save trend: {e.response['Error']['Message']}"
            logger.error(error_msg)
            raise StorageError(error_msg) from e
    
    def query_trends(
        self,
        date_range: Optional[Tuple[datetime, datetime]] = None,
        category: Optional[str] = None,
        limit: int = 100
    ) -> List[Trend]:
        """
        Query trends from DynamoDB.
        
        Args:
            date_range: Optional tuple of (start_date, end_date)
            category: Optional category filter
            limit: Maximum number of results
            
        Returns:
            List of Trend instances
            
        Raises:
            StorageError: If query operation fails
        """
        try:
            # Scan with filters (in production, consider using GSI for better performance)
            filter_expression = 'begins_with(PK, :prefix)'
            expression_values = {':prefix': 'TREND#'}
            scan_kwargs = {
                'FilterExpression': filter_expression,
                'ExpressionAttributeValues': expression_values,
                'Limit': limit
            }
            
            if date_range:
                start_date, end_date = date_range
                filter_expression += ' AND #date BETWEEN :start AND :end'
                expression_values[':start'] = start_date.isoformat()
                expression_values[':end'] = end_date.isoformat()
                scan_kwargs['ExpressionAttributeNames'] = {'#date': 'date'}
            
            if category:
                filter_expression += ' AND category = :category'
                expression_values[':category'] = category
            
            scan_kwargs['FilterExpression'] = filter_expression
            scan_kwargs['ExpressionAttributeValues'] = expression_values
            
            response = self.table.scan(**scan_kwargs)
            
            items = response.get('Items', [])
            items = [self._convert_decimals_to_float(item) for item in items]
            trends = [Trend.from_dynamodb(item) for item in items]
            
            logger.info(f"Queried {len(trends)} trend records")
            return trends
            
        except ClientError as e:
            error_msg = f"Failed to query trends: {e.response['Error']['Message']}"
            logger.error(error_msg)
            raise StorageError(error_msg) from e
    
    # Insight Methods
    
    def save_insight(self, insight: Insight) -> str:
        """
        Save insight to DynamoDB.
        
        Args:
            insight: Insight instance
            
        Returns:
            Insight ID
            
        Raises:
            StorageError: If save operation fails
        """
        try:
            item = insight.to_dynamodb()
            
            # Anonymize PII if enabled
            if self.enable_pii_anonymization and self.anonymizer:
                item = self.anonymizer.sanitize_for_storage(item)
            
            item = self._convert_floats_to_decimal(item)
            
            self.table.put_item(Item=item)
            
            logger.info(f"Saved insight: {insight.insight_id}")
            return insight.insight_id
            
        except ClientError as e:
            error_msg = f"Failed to save insight: {e.response['Error']['Message']}"
            logger.error(error_msg)
            raise StorageError(error_msg) from e
    
    def get_latest_insights(
        self,
        limit: int = 10,
        insight_type: Optional[str] = None,
        min_confidence: Optional[int] = None
    ) -> List[Insight]:
        """
        Get the most recent insights.
        
        Args:
            limit: Maximum number of results
            insight_type: Optional filter by insight type
            min_confidence: Optional minimum confidence score
            
        Returns:
            List of Insight instances sorted by generation time (newest first)
            
        Raises:
            StorageError: If query operation fails
        """
        try:
            filter_expression = 'begins_with(PK, :prefix)'
            expression_values = {':prefix': 'INSIGHT#'}
            scan_kwargs = {
                'FilterExpression': filter_expression,
                'ExpressionAttributeValues': expression_values,
                'Limit': limit * 2  # Get more to sort and filter
            }
            
            if insight_type:
                filter_expression += ' AND #type = :type'
                expression_values[':type'] = insight_type
                scan_kwargs['ExpressionAttributeNames'] = {'#type': 'type'}
            
            if min_confidence is not None:
                filter_expression += ' AND confidence_score >= :min_conf'
                expression_values[':min_conf'] = min_confidence
            
            scan_kwargs['FilterExpression'] = filter_expression
            scan_kwargs['ExpressionAttributeValues'] = expression_values
            
            response = self.table.scan(**scan_kwargs)
            
            items = response.get('Items', [])
            items = [self._convert_decimals_to_float(item) for item in items]
            insights = [Insight.from_dynamodb(item) for item in items]
            
            # Sort by generated_at descending
            insights.sort(key=lambda x: x.generated_at, reverse=True)
            
            logger.info(f"Retrieved {len(insights[:limit])} latest insights")
            return insights[:limit]
            
        except ClientError as e:
            error_msg = f"Failed to get latest insights: {e.response['Error']['Message']}"
            logger.error(error_msg)
            raise StorageError(error_msg) from e
    
    def query_insights(
        self,
        start_date: datetime,
        end_date: datetime,
        limit: int = 100,
        insight_type: Optional[str] = None
    ) -> List[Insight]:
        """
        Query insights within a date range.
        
        Args:
            start_date: Start date for query
            end_date: End date for query
            limit: Maximum number of results
            insight_type: Optional filter by insight type
            
        Returns:
            List of Insight instances
            
        Raises:
            StorageError: If query operation fails
        """
        try:
            filter_expression = 'begins_with(PK, :prefix) AND generated_at BETWEEN :start AND :end'
            expression_values = {
                ':prefix': 'INSIGHT#',
                ':start': start_date.isoformat(),
                ':end': end_date.isoformat()
            }
            
            scan_kwargs = {
                'FilterExpression': filter_expression,
                'ExpressionAttributeValues': expression_values,
                'Limit': limit
            }
            
            if insight_type:
                filter_expression += ' AND #type = :type'
                expression_values[':type'] = insight_type
                scan_kwargs['ExpressionAttributeNames'] = {'#type': 'type'}
                scan_kwargs['FilterExpression'] = filter_expression
            
            response = self.table.scan(**scan_kwargs)
            
            items = response.get('Items', [])
            items = [self._convert_decimals_to_float(item) for item in items]
            insights = [Insight.from_dynamodb(item) for item in items]
            
            logger.info(f"Queried {len(insights)} insights from {start_date} to {end_date}")
            return insights
            
        except ClientError as e:
            error_msg = f"Failed to query insights: {e.response['Error']['Message']}"
            logger.error(error_msg)
            raise StorageError(error_msg) from e
    
    # Report Methods
    
    def save_report(self, report: Report) -> str:
        """
        Save report metadata to DynamoDB.
        
        Args:
            report: Report instance
            
        Returns:
            Report ID
            
        Raises:
            StorageError: If save operation fails
        """
        try:
            item = report.to_dynamodb()
            item = self._convert_floats_to_decimal(item)
            
            self.table.put_item(Item=item)
            
            logger.info(f"Saved report: {report.report_id}")
            return report.report_id
            
        except ClientError as e:
            error_msg = f"Failed to save report: {e.response['Error']['Message']}"
            logger.error(error_msg)
            raise StorageError(error_msg) from e
    
    def get_report(self, report_id: str) -> Optional[Report]:
        """
        Get a specific report by ID.
        
        Args:
            report_id: Report ID
            
        Returns:
            Report instance or None if not found
        """
        try:
            response = self.table.get_item(
                Key={
                    'PK': f'REPORT#{report_id}',
                    'SK': 'METADATA'
                }
            )
            
            item = response.get('Item')
            if not item:
                return None
            
            item = self._convert_decimals_to_float(item)
            return Report.from_dynamodb(item)
            
        except ClientError as e:
            logger.error(f"Failed to get report: {e.response['Error']['Message']}")
            return None
    
    # Batch Operations
    
    def batch_save_items(self, items: List[Dict[str, Any]]) -> int:
        """
        Batch write items to DynamoDB.
        
        Args:
            items: List of items to save (already in DynamoDB format)
            
        Returns:
            Number of items successfully saved
            
        Raises:
            StorageError: If batch operation fails
        """
        try:
            saved_count = 0
            batch_size = 25  # DynamoDB batch write limit
            
            for i in range(0, len(items), batch_size):
                batch = items[i:i + batch_size]
                
                with self.table.batch_writer() as writer:
                    for item in batch:
                        item = self._convert_floats_to_decimal(item)
                        writer.put_item(Item=item)
                        saved_count += 1
            
            logger.info(f"Batch saved {saved_count} items")
            return saved_count
            
        except ClientError as e:
            error_msg = f"Failed to batch save items: {e.response['Error']['Message']}"
            logger.error(error_msg)
            raise StorageError(error_msg) from e
    
    # S3 Methods
    
    def save_to_s3(
        self,
        key: str,
        data: Any,
        content_type: str = 'application/json'
    ) -> str:
        """
        Save data to S3.
        
        Args:
            key: S3 object key
            data: Data to save (will be JSON serialized if dict/list)
            content_type: Content type
            
        Returns:
            S3 key
            
        Raises:
            StorageError: If save operation fails
        """
        try:
            # Anonymize PII if enabled and data is dict/list
            if self.enable_pii_anonymization and self.anonymizer and isinstance(data, dict):
                data = self.anonymizer.sanitize_for_storage(data)
            
            if isinstance(data, (dict, list)):
                body = json.dumps(data, cls=DecimalEncoder)
            elif isinstance(data, str):
                # Anonymize text data
                if self.enable_pii_anonymization and self.anonymizer:
                    body, _ = self.anonymizer.anonymize_text(data)
                else:
                    body = data
            else:
                body = str(data)
            
            self.s3_client.put_object(
                Bucket=self.s3_bucket_name,
                Key=key,
                Body=body,
                ContentType=content_type
            )
            
            logger.info(f"Saved to S3: s3://{self.s3_bucket_name}/{key}")
            return key
            
        except ClientError as e:
            error_msg = f"Failed to save to S3: {e.response['Error']['Message']}"
            logger.error(error_msg)
            raise StorageError(error_msg) from e
    
    def read_from_s3(self, key: str) -> str:
        """
        Read data from S3.
        
        Args:
            key: S3 object key
            
        Returns:
            Object content as string
            
        Raises:
            StorageError: If read operation fails
        """
        try:
            response = self.s3_client.get_object(
                Bucket=self.s3_bucket_name,
                Key=key
            )
            
            content = response['Body'].read().decode('utf-8')
            logger.info(f"Read from S3: s3://{self.s3_bucket_name}/{key}")
            return content
            
        except ClientError as e:
            error_msg = f"Failed to read from S3: {e.response['Error']['Message']}"
            logger.error(error_msg)
            raise StorageError(error_msg) from e
