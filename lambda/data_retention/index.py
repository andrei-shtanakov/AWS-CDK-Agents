"""
Data Retention Lambda Function

This Lambda function enforces data retention policies by deleting data
older than 24 months from DynamoDB and S3.

Scheduled to run daily via EventBridge.
"""

import os
import logging
from datetime import datetime, timedelta
from typing import List, Dict, Any
import boto3
from botocore.exceptions import ClientError

# Configure logging
logger = logging.getLogger()
logger.setLevel(logging.INFO)

# Environment variables
DYNAMODB_TABLE_NAME = os.environ.get('DYNAMODB_TABLE_NAME', 'market-intelligence')
S3_BUCKET_NAME = os.environ.get('S3_BUCKET_NAME', 'buildlearn-market-intelligence')
RETENTION_DAYS = int(os.environ.get('RETENTION_DAYS', '730'))  # 24 months = 730 days
DRY_RUN = os.environ.get('DRY_RUN', 'false').lower() == 'true'

# AWS clients
dynamodb = boto3.resource('dynamodb')
dynamodb_client = boto3.client('dynamodb')
s3_client = boto3.client('s3')


class DataRetentionError(Exception):
    """Exception for data retention operations"""
    pass


def calculate_cutoff_date(retention_days: int = RETENTION_DAYS) -> datetime:
    """
    Calculate the cutoff date for data retention.
    
    Args:
        retention_days: Number of days to retain data
        
    Returns:
        Cutoff datetime (data older than this should be deleted)
    """
    cutoff = datetime.utcnow() - timedelta(days=retention_days)
    logger.info(f"Calculated cutoff date: {cutoff.isoformat()} ({retention_days} days ago)")
    return cutoff


def scan_old_dynamodb_records(
    table_name: str,
    cutoff_date: datetime
) -> List[Dict[str, Any]]:
    """
    Scan DynamoDB table for records older than cutoff date.
    
    Args:
        table_name: DynamoDB table name
        cutoff_date: Cutoff date for deletion
        
    Returns:
        List of items to delete (with PK and SK keys)
    """
    table = dynamodb.Table(table_name)
    items_to_delete = []
    
    try:
        # Scan table for old records
        # Note: In production, consider using GSI on timestamp for better performance
        scan_kwargs = {
            'ProjectionExpression': 'PK, SK, snapshot_timestamp, #date, generated_at',
            'ExpressionAttributeNames': {
                '#date': 'date'
            }
        }
        
        logger.info(f"Scanning table {table_name} for records older than {cutoff_date.isoformat()}")
        
        while True:
            response = table.scan(**scan_kwargs)
            items = response.get('Items', [])
            
            for item in items:
                # Check various timestamp fields
                timestamp = None
                
                if 'snapshot_timestamp' in item:
                    timestamp_str = item['snapshot_timestamp']
                    if isinstance(timestamp_str, str):
                        timestamp = datetime.fromisoformat(timestamp_str.replace('Z', '+00:00'))
                
                elif 'date' in item:
                    date_str = item['date']
                    if isinstance(date_str, str):
                        timestamp = datetime.fromisoformat(date_str.replace('Z', '+00:00'))
                
                elif 'generated_at' in item:
                    generated_str = item['generated_at']
                    if isinstance(generated_str, str):
                        timestamp = datetime.fromisoformat(generated_str.replace('Z', '+00:00'))
                
                # If timestamp is older than cutoff, mark for deletion
                if timestamp and timestamp < cutoff_date:
                    items_to_delete.append({
                        'PK': item['PK'],
                        'SK': item['SK']
                    })
            
            # Check if there are more items to scan
            if 'LastEvaluatedKey' not in response:
                break
            
            scan_kwargs['ExclusiveStartKey'] = response['LastEvaluatedKey']
        
        logger.info(f"Found {len(items_to_delete)} records to delete from DynamoDB")
        return items_to_delete
        
    except ClientError as e:
        error_msg = f"Failed to scan DynamoDB table: {e.response['Error']['Message']}"
        logger.error(error_msg)
        raise DataRetentionError(error_msg) from e


def delete_dynamodb_records(
    table_name: str,
    items: List[Dict[str, Any]],
    dry_run: bool = False
) -> int:
    """
    Delete records from DynamoDB.
    
    Args:
        table_name: DynamoDB table name
        items: List of items to delete (with PK and SK)
        dry_run: If True, don't actually delete
        
    Returns:
        Number of items deleted
    """
    if not items:
        return 0
    
    if dry_run:
        logger.info(f"DRY RUN: Would delete {len(items)} items from DynamoDB")
        return len(items)
    
    table = dynamodb.Table(table_name)
    deleted_count = 0
    batch_size = 25  # DynamoDB batch write limit
    
    try:
        for i in range(0, len(items), batch_size):
            batch = items[i:i + batch_size]
            
            with table.batch_writer() as writer:
                for item in batch:
                    writer.delete_item(Key={
                        'PK': item['PK'],
                        'SK': item['SK']
                    })
                    deleted_count += 1
            
            logger.info(f"Deleted batch of {len(batch)} items (total: {deleted_count}/{len(items)})")
        
        logger.info(f"Successfully deleted {deleted_count} items from DynamoDB")
        return deleted_count
        
    except ClientError as e:
        error_msg = f"Failed to delete DynamoDB records: {e.response['Error']['Message']}"
        logger.error(error_msg)
        raise DataRetentionError(error_msg) from e


def list_old_s3_objects(
    bucket_name: str,
    cutoff_date: datetime
) -> List[str]:
    """
    List S3 objects older than cutoff date.
    
    Args:
        bucket_name: S3 bucket name
        cutoff_date: Cutoff date for deletion
        
    Returns:
        List of S3 object keys to delete
    """
    objects_to_delete = []
    
    try:
        paginator = s3_client.get_paginator('list_objects_v2')
        pages = paginator.paginate(Bucket=bucket_name)
        
        logger.info(f"Listing objects in bucket {bucket_name} older than {cutoff_date.isoformat()}")
        
        for page in pages:
            if 'Contents' not in page:
                continue
            
            for obj in page['Contents']:
                # Check LastModified timestamp
                last_modified = obj['LastModified']
                
                # Remove timezone info for comparison
                if last_modified.tzinfo:
                    last_modified = last_modified.replace(tzinfo=None)
                
                if last_modified < cutoff_date:
                    objects_to_delete.append(obj['Key'])
        
        logger.info(f"Found {len(objects_to_delete)} objects to delete from S3")
        return objects_to_delete
        
    except ClientError as e:
        error_msg = f"Failed to list S3 objects: {e.response['Error']['Message']}"
        logger.error(error_msg)
        raise DataRetentionError(error_msg) from e


def delete_s3_objects(
    bucket_name: str,
    object_keys: List[str],
    dry_run: bool = False
) -> int:
    """
    Delete objects from S3.
    
    Args:
        bucket_name: S3 bucket name
        object_keys: List of object keys to delete
        dry_run: If True, don't actually delete
        
    Returns:
        Number of objects deleted
    """
    if not object_keys:
        return 0
    
    if dry_run:
        logger.info(f"DRY RUN: Would delete {len(object_keys)} objects from S3")
        return len(object_keys)
    
    deleted_count = 0
    batch_size = 1000  # S3 delete_objects limit
    
    try:
        for i in range(0, len(object_keys), batch_size):
            batch = object_keys[i:i + batch_size]
            
            # Prepare delete request
            delete_request = {
                'Objects': [{'Key': key} for key in batch]
            }
            
            response = s3_client.delete_objects(
                Bucket=bucket_name,
                Delete=delete_request
            )
            
            deleted = response.get('Deleted', [])
            deleted_count += len(deleted)
            
            # Log any errors
            errors = response.get('Errors', [])
            if errors:
                logger.warning(f"Errors deleting {len(errors)} objects: {errors}")
            
            logger.info(f"Deleted batch of {len(deleted)} objects (total: {deleted_count}/{len(object_keys)})")
        
        logger.info(f"Successfully deleted {deleted_count} objects from S3")
        return deleted_count
        
    except ClientError as e:
        error_msg = f"Failed to delete S3 objects: {e.response['Error']['Message']}"
        logger.error(error_msg)
        raise DataRetentionError(error_msg) from e


def lambda_handler(event, context):
    """
    Lambda handler for data retention enforcement.
    
    Args:
        event: Lambda event (from EventBridge schedule)
        context: Lambda context
        
    Returns:
        Response with deletion statistics
    """
    logger.info("Starting data retention enforcement")
    logger.info(f"Configuration: retention_days={RETENTION_DAYS}, dry_run={DRY_RUN}")
    
    try:
        # Calculate cutoff date
        cutoff_date = calculate_cutoff_date(RETENTION_DAYS)
        
        # Process DynamoDB
        logger.info("Processing DynamoDB records...")
        dynamodb_items = scan_old_dynamodb_records(DYNAMODB_TABLE_NAME, cutoff_date)
        dynamodb_deleted = delete_dynamodb_records(
            DYNAMODB_TABLE_NAME,
            dynamodb_items,
            dry_run=DRY_RUN
        )
        
        # Process S3
        logger.info("Processing S3 objects...")
        s3_objects = list_old_s3_objects(S3_BUCKET_NAME, cutoff_date)
        s3_deleted = delete_s3_objects(
            S3_BUCKET_NAME,
            s3_objects,
            dry_run=DRY_RUN
        )
        
        # Prepare response
        response = {
            'statusCode': 200,
            'body': {
                'message': 'Data retention enforcement completed',
                'cutoff_date': cutoff_date.isoformat(),
                'retention_days': RETENTION_DAYS,
                'dry_run': DRY_RUN,
                'dynamodb': {
                    'records_found': len(dynamodb_items),
                    'records_deleted': dynamodb_deleted
                },
                's3': {
                    'objects_found': len(s3_objects),
                    'objects_deleted': s3_deleted
                }
            }
        }
        
        logger.info(f"Data retention enforcement completed: {response['body']}")
        return response
        
    except Exception as e:
        logger.error(f"Data retention enforcement failed: {str(e)}", exc_info=True)
        return {
            'statusCode': 500,
            'body': {
                'message': 'Data retention enforcement failed',
                'error': str(e)
            }
        }


if __name__ == '__main__':
    # For local testing
    test_event = {}
    test_context = {}
    result = lambda_handler(test_event, test_context)
    print(result)
