"""
GDPR Compliance Module

This module provides functionality for GDPR compliance including:
- Data export for user requests (Right to Access)
- Right to deletion (Right to be Forgotten)
- Consent management
"""

import json
import logging
from typing import Dict, List, Any, Optional
from datetime import datetime
import boto3
from botocore.exceptions import ClientError

logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)


class GDPRComplianceError(Exception):
    """Exception for GDPR compliance operations"""
    pass


class GDPRCompliance:
    """
    Handles GDPR compliance operations for the market intelligence system.
    """
    
    def __init__(
        self,
        dynamodb_table_name: str,
        s3_bucket_name: str,
        region_name: str = 'eu-central-1'
    ):
        """
        Initialize GDPR compliance handler.
        
        Args:
            dynamodb_table_name: Name of the DynamoDB table
            s3_bucket_name: Name of the S3 bucket
            region_name: AWS region name
        """
        self.dynamodb_table_name = dynamodb_table_name
        self.s3_bucket_name = s3_bucket_name
        self.region_name = region_name
        
        self.dynamodb = boto3.resource('dynamodb', region_name=region_name)
        self.s3_client = boto3.client('s3', region_name=region_name)
        self.table = self.dynamodb.Table(dynamodb_table_name)
        
        logger.info(f"Initialized GDPR compliance handler for table={dynamodb_table_name}")
    
    def export_user_data(
        self,
        user_identifier: str,
        export_format: str = 'json'
    ) -> Dict[str, Any]:
        """
        Export all data related to a user (Right to Access).
        
        Args:
            user_identifier: User identifier (email, user_id, etc.)
            export_format: Export format ('json', 'csv')
            
        Returns:
            Dictionary containing exported data and metadata
            
        Raises:
            GDPRComplianceError: If export fails
        """
        try:
            logger.info(f"Exporting data for user: {user_identifier}")
            
            # Search for user data across all records
            user_data = {
                'user_identifier': user_identifier,
                'export_date': datetime.utcnow().isoformat(),
                'data_categories': {}
            }
            
            # Scan DynamoDB for user-related data
            # Note: In production, use GSI on user fields for better performance
            scan_kwargs = {
                'FilterExpression': 'contains(#data, :user_id)',
                'ExpressionAttributeNames': {
                    '#data': 'data'  # Adjust based on actual schema
                },
                'ExpressionAttributeValues': {
                    ':user_id': user_identifier
                }
            }
            
            try:
                response = self.table.scan(**scan_kwargs)
                items = response.get('Items', [])
                
                # Continue scanning if there are more items
                while 'LastEvaluatedKey' in response:
                    scan_kwargs['ExclusiveStartKey'] = response['LastEvaluatedKey']
                    response = self.table.scan(**scan_kwargs)
                    items.extend(response.get('Items', []))
                
                user_data['data_categories']['database_records'] = items
                user_data['record_count'] = len(items)
                
            except ClientError as e:
                # If the filter doesn't match schema, return empty results
                logger.warning(f"Scan filter not applicable: {e}")
                user_data['data_categories']['database_records'] = []
                user_data['record_count'] = 0
            
            # Search S3 for user-related files
            s3_objects = []
            try:
                paginator = self.s3_client.get_paginator('list_objects_v2')
                pages = paginator.paginate(Bucket=self.s3_bucket_name)
                
                for page in pages:
                    if 'Contents' not in page:
                        continue
                    
                    for obj in page['Contents']:
                        # Check if object key contains user identifier
                        if user_identifier in obj['Key']:
                            s3_objects.append({
                                'key': obj['Key'],
                                'size': obj['Size'],
                                'last_modified': obj['LastModified'].isoformat()
                            })
                
                user_data['data_categories']['s3_objects'] = s3_objects
                
            except ClientError as e:
                logger.error(f"Failed to list S3 objects: {e}")
                user_data['data_categories']['s3_objects'] = []
            
            logger.info(f"Exported {user_data['record_count']} records for user {user_identifier}")
            
            return user_data
            
        except Exception as e:
            error_msg = f"Failed to export user data: {str(e)}"
            logger.error(error_msg)
            raise GDPRComplianceError(error_msg) from e
    
    def delete_user_data(
        self,
        user_identifier: str,
        confirmation: bool = False
    ) -> Dict[str, Any]:
        """
        Delete all data related to a user (Right to be Forgotten).
        
        Args:
            user_identifier: User identifier (email, user_id, etc.)
            confirmation: Must be True to actually delete data
            
        Returns:
            Dictionary with deletion statistics
            
        Raises:
            GDPRComplianceError: If deletion fails
        """
        if not confirmation:
            raise GDPRComplianceError(
                "Deletion requires explicit confirmation. Set confirmation=True"
            )
        
        try:
            logger.info(f"Deleting data for user: {user_identifier}")
            
            deletion_stats = {
                'user_identifier': user_identifier,
                'deletion_date': datetime.utcnow().isoformat(),
                'dynamodb_records_deleted': 0,
                's3_objects_deleted': 0,
                'errors': []
            }
            
            # First, export data for audit trail
            try:
                export_data = self.export_user_data(user_identifier)
                
                # Store export in S3 for audit
                audit_key = f"gdpr-deletions/{user_identifier}/{datetime.utcnow().isoformat()}.json"
                self.s3_client.put_object(
                    Bucket=self.s3_bucket_name,
                    Key=audit_key,
                    Body=json.dumps(export_data),
                    ContentType='application/json'
                )
                deletion_stats['audit_trail'] = audit_key
                
            except Exception as e:
                logger.warning(f"Failed to create audit trail: {e}")
                deletion_stats['errors'].append(f"Audit trail creation failed: {str(e)}")
            
            # Delete DynamoDB records
            try:
                scan_kwargs = {
                    'FilterExpression': 'contains(#data, :user_id)',
                    'ExpressionAttributeNames': {
                        '#data': 'data'
                    },
                    'ExpressionAttributeValues': {
                        ':user_id': user_identifier
                    },
                    'ProjectionExpression': 'PK, SK'
                }
                
                response = self.table.scan(**scan_kwargs)
                items = response.get('Items', [])
                
                # Continue scanning if there are more items
                while 'LastEvaluatedKey' in response:
                    scan_kwargs['ExclusiveStartKey'] = response['LastEvaluatedKey']
                    response = self.table.scan(**scan_kwargs)
                    items.extend(response.get('Items', []))
                
                # Delete items in batches
                batch_size = 25
                for i in range(0, len(items), batch_size):
                    batch = items[i:i + batch_size]
                    
                    with self.table.batch_writer() as writer:
                        for item in batch:
                            writer.delete_item(Key={
                                'PK': item['PK'],
                                'SK': item['SK']
                            })
                            deletion_stats['dynamodb_records_deleted'] += 1
                
            except ClientError as e:
                error_msg = f"DynamoDB deletion failed: {str(e)}"
                logger.error(error_msg)
                deletion_stats['errors'].append(error_msg)
            
            # Delete S3 objects
            try:
                paginator = self.s3_client.get_paginator('list_objects_v2')
                pages = paginator.paginate(Bucket=self.s3_bucket_name)
                
                objects_to_delete = []
                for page in pages:
                    if 'Contents' not in page:
                        continue
                    
                    for obj in page['Contents']:
                        if user_identifier in obj['Key']:
                            objects_to_delete.append({'Key': obj['Key']})
                
                # Delete in batches
                batch_size = 1000
                for i in range(0, len(objects_to_delete), batch_size):
                    batch = objects_to_delete[i:i + batch_size]
                    
                    if batch:
                        response = self.s3_client.delete_objects(
                            Bucket=self.s3_bucket_name,
                            Delete={'Objects': batch}
                        )
                        
                        deleted = response.get('Deleted', [])
                        deletion_stats['s3_objects_deleted'] += len(deleted)
                        
                        # Log any errors
                        errors = response.get('Errors', [])
                        for error in errors:
                            deletion_stats['errors'].append(
                                f"S3 deletion error: {error['Key']} - {error['Message']}"
                            )
                
            except ClientError as e:
                error_msg = f"S3 deletion failed: {str(e)}"
                logger.error(error_msg)
                deletion_stats['errors'].append(error_msg)
            
            logger.info(
                f"Deleted {deletion_stats['dynamodb_records_deleted']} DynamoDB records "
                f"and {deletion_stats['s3_objects_deleted']} S3 objects for user {user_identifier}"
            )
            
            return deletion_stats
            
        except Exception as e:
            error_msg = f"Failed to delete user data: {str(e)}"
            logger.error(error_msg)
            raise GDPRComplianceError(error_msg) from e
    
    def record_consent(
        self,
        user_identifier: str,
        consent_type: str,
        granted: bool,
        metadata: Optional[Dict[str, Any]] = None
    ) -> str:
        """
        Record user consent for data processing.
        
        Args:
            user_identifier: User identifier
            consent_type: Type of consent (e.g., 'data_collection', 'marketing')
            granted: Whether consent was granted
            metadata: Additional metadata about the consent
            
        Returns:
            Consent record ID
            
        Raises:
            GDPRComplianceError: If recording fails
        """
        try:
            consent_record = {
                'PK': f'CONSENT#{user_identifier}',
                'SK': f'TYPE#{consent_type}#{datetime.utcnow().isoformat()}',
                'user_identifier': user_identifier,
                'consent_type': consent_type,
                'granted': granted,
                'timestamp': datetime.utcnow().isoformat(),
                'metadata': metadata or {}
            }
            
            self.table.put_item(Item=consent_record)
            
            logger.info(
                f"Recorded consent for user {user_identifier}: "
                f"{consent_type}={'granted' if granted else 'denied'}"
            )
            
            return consent_record['SK']
            
        except ClientError as e:
            error_msg = f"Failed to record consent: {e.response['Error']['Message']}"
            logger.error(error_msg)
            raise GDPRComplianceError(error_msg) from e
    
    def get_consent_history(
        self,
        user_identifier: str,
        consent_type: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """
        Get consent history for a user.
        
        Args:
            user_identifier: User identifier
            consent_type: Optional filter by consent type
            
        Returns:
            List of consent records
            
        Raises:
            GDPRComplianceError: If query fails
        """
        try:
            query_kwargs = {
                'KeyConditionExpression': 'PK = :pk',
                'ExpressionAttributeValues': {
                    ':pk': f'CONSENT#{user_identifier}'
                }
            }
            
            if consent_type:
                query_kwargs['KeyConditionExpression'] += ' AND begins_with(SK, :sk_prefix)'
                query_kwargs['ExpressionAttributeValues'][':sk_prefix'] = f'TYPE#{consent_type}#'
            
            response = self.table.query(**query_kwargs)
            items = response.get('Items', [])
            
            # Continue querying if there are more items
            while 'LastEvaluatedKey' in response:
                query_kwargs['ExclusiveStartKey'] = response['LastEvaluatedKey']
                response = self.table.query(**query_kwargs)
                items.extend(response.get('Items', []))
            
            logger.info(f"Retrieved {len(items)} consent records for user {user_identifier}")
            
            return items
            
        except ClientError as e:
            error_msg = f"Failed to get consent history: {e.response['Error']['Message']}"
            logger.error(error_msg)
            raise GDPRComplianceError(error_msg) from e
    
    def check_consent(
        self,
        user_identifier: str,
        consent_type: str
    ) -> bool:
        """
        Check if user has granted consent for a specific type.
        
        Args:
            user_identifier: User identifier
            consent_type: Type of consent to check
            
        Returns:
            True if consent is granted, False otherwise
        """
        try:
            history = self.get_consent_history(user_identifier, consent_type)
            
            if not history:
                return False
            
            # Get most recent consent record
            latest = max(history, key=lambda x: x['timestamp'])
            
            return latest.get('granted', False)
            
        except Exception as e:
            logger.error(f"Failed to check consent: {str(e)}")
            return False  # Default to no consent on error


# Global instance for easy import
_gdpr_instance = None


def get_gdpr_compliance(
    dynamodb_table_name: str,
    s3_bucket_name: str,
    region_name: str = 'eu-central-1'
) -> GDPRCompliance:
    """Get or create GDPR compliance instance"""
    global _gdpr_instance
    if _gdpr_instance is None:
        _gdpr_instance = GDPRCompliance(
            dynamodb_table_name,
            s3_bucket_name,
            region_name
        )
    return _gdpr_instance
