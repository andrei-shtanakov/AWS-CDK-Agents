"""
Tests for data retention functionality.
"""

import sys
from pathlib import Path
from datetime import datetime, timedelta
from unittest.mock import Mock, patch, MagicMock
import pytest

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

# Patch boto3 before importing the module to avoid actual AWS calls during import
with patch('boto3.resource'), patch('boto3.client'):
    from data_retention.index import (
        calculate_cutoff_date,
        scan_old_dynamodb_records,
        delete_dynamodb_records,
        list_old_s3_objects,
        delete_s3_objects,
        lambda_handler
    )


class TestDataRetention:
    """Test data retention functionality"""
    
    def test_calculate_cutoff_date(self):
        """Test cutoff date calculation"""
        retention_days = 730  # 24 months
        cutoff = calculate_cutoff_date(retention_days)
        
        expected_cutoff = datetime.utcnow() - timedelta(days=retention_days)
        
        # Allow 1 second tolerance for test execution time
        assert abs((cutoff - expected_cutoff).total_seconds()) < 1
    
    def test_calculate_cutoff_date_custom_days(self):
        """Test cutoff date with custom retention period"""
        retention_days = 365  # 12 months
        cutoff = calculate_cutoff_date(retention_days)
        
        expected_cutoff = datetime.utcnow() - timedelta(days=retention_days)
        
        assert abs((cutoff - expected_cutoff).total_seconds()) < 1
    
    @patch('data_retention.index.dynamodb')
    def test_scan_old_dynamodb_records(self, mock_dynamodb):
        """Test scanning for old DynamoDB records"""
        # Mock table
        mock_table = Mock()
        mock_dynamodb.Table.return_value = mock_table
        
        # Mock scan response with old records
        old_timestamp = (datetime.utcnow() - timedelta(days=800)).isoformat()
        mock_table.scan.return_value = {
            'Items': [
                {
                    'PK': 'COMPETITOR#test1',
                    'SK': 'SNAPSHOT#2023-01-01',
                    'snapshot_timestamp': old_timestamp
                },
                {
                    'PK': 'TREND#test2',
                    'SK': 'DATE#2023-01-01',
                    'date': old_timestamp
                }
            ]
        }
        
        cutoff_date = datetime.utcnow() - timedelta(days=730)
        items = scan_old_dynamodb_records('test-table', cutoff_date)
        
        assert len(items) == 2
        assert items[0]['PK'] == 'COMPETITOR#test1'
        assert items[1]['PK'] == 'TREND#test2'
    
    @patch('data_retention.index.dynamodb')
    def test_scan_old_dynamodb_records_pagination(self, mock_dynamodb):
        """Test scanning with pagination"""
        mock_table = Mock()
        mock_dynamodb.Table.return_value = mock_table
        
        old_timestamp = (datetime.utcnow() - timedelta(days=800)).isoformat()
        
        # Mock paginated responses
        mock_table.scan.side_effect = [
            {
                'Items': [
                    {
                        'PK': 'COMPETITOR#test1',
                        'SK': 'SNAPSHOT#2023-01-01',
                        'snapshot_timestamp': old_timestamp
                    }
                ],
                'LastEvaluatedKey': {'PK': 'COMPETITOR#test1'}
            },
            {
                'Items': [
                    {
                        'PK': 'COMPETITOR#test2',
                        'SK': 'SNAPSHOT#2023-01-02',
                        'snapshot_timestamp': old_timestamp
                    }
                ]
            }
        ]
        
        cutoff_date = datetime.utcnow() - timedelta(days=730)
        items = scan_old_dynamodb_records('test-table', cutoff_date)
        
        assert len(items) == 2
        assert mock_table.scan.call_count == 2
    
    @patch('data_retention.index.dynamodb')
    def test_scan_filters_recent_records(self, mock_dynamodb):
        """Test that recent records are not included"""
        mock_table = Mock()
        mock_dynamodb.Table.return_value = mock_table
        
        old_timestamp = (datetime.utcnow() - timedelta(days=800)).isoformat()
        recent_timestamp = (datetime.utcnow() - timedelta(days=100)).isoformat()
        
        mock_table.scan.return_value = {
            'Items': [
                {
                    'PK': 'COMPETITOR#old',
                    'SK': 'SNAPSHOT#2023-01-01',
                    'snapshot_timestamp': old_timestamp
                },
                {
                    'PK': 'COMPETITOR#recent',
                    'SK': 'SNAPSHOT#2024-11-01',
                    'snapshot_timestamp': recent_timestamp
                }
            ]
        }
        
        cutoff_date = datetime.utcnow() - timedelta(days=730)
        items = scan_old_dynamodb_records('test-table', cutoff_date)
        
        # Only old record should be included
        assert len(items) == 1
        assert items[0]['PK'] == 'COMPETITOR#old'
    
    @patch('data_retention.index.dynamodb')
    def test_delete_dynamodb_records(self, mock_dynamodb):
        """Test deleting DynamoDB records"""
        mock_table = MagicMock()
        mock_writer = MagicMock()
        mock_table.batch_writer.return_value.__enter__.return_value = mock_writer
        mock_table.batch_writer.return_value.__exit__.return_value = None
        mock_dynamodb.Table.return_value = mock_table
        
        items_to_delete = [
            {'PK': 'COMPETITOR#test1', 'SK': 'SNAPSHOT#2023-01-01'},
            {'PK': 'COMPETITOR#test2', 'SK': 'SNAPSHOT#2023-01-02'}
        ]
        
        deleted_count = delete_dynamodb_records('test-table', items_to_delete, dry_run=False)
        
        assert deleted_count == 2
    
    @patch('data_retention.index.dynamodb')
    def test_delete_dynamodb_records_dry_run(self, mock_dynamodb):
        """Test dry run mode doesn't delete"""
        mock_table = Mock()
        mock_dynamodb.Table.return_value = mock_table
        
        items_to_delete = [
            {'PK': 'COMPETITOR#test1', 'SK': 'SNAPSHOT#2023-01-01'}
        ]
        
        deleted_count = delete_dynamodb_records('test-table', items_to_delete, dry_run=True)
        
        assert deleted_count == 1
        # Verify no actual deletion occurred
        mock_table.batch_writer.assert_not_called()
    
    @patch('data_retention.index.dynamodb')
    def test_delete_dynamodb_records_batching(self, mock_dynamodb):
        """Test batch deletion with multiple batches"""
        mock_table = MagicMock()
        mock_writer = MagicMock()
        mock_table.batch_writer.return_value.__enter__.return_value = mock_writer
        mock_table.batch_writer.return_value.__exit__.return_value = None
        mock_dynamodb.Table.return_value = mock_table
        
        # Create 30 items (should require 2 batches of 25)
        items_to_delete = [
            {'PK': f'COMPETITOR#test{i}', 'SK': f'SNAPSHOT#{i}'}
            for i in range(30)
        ]
        
        deleted_count = delete_dynamodb_records('test-table', items_to_delete, dry_run=False)
        
        assert deleted_count == 30
    
    @patch('data_retention.index.s3_client')
    def test_list_old_s3_objects(self, mock_s3):
        """Test listing old S3 objects"""
        old_date = datetime.utcnow() - timedelta(days=800)
        recent_date = datetime.utcnow() - timedelta(days=100)
        
        # Mock paginator
        mock_paginator = Mock()
        mock_s3.get_paginator.return_value = mock_paginator
        
        mock_paginator.paginate.return_value = [
            {
                'Contents': [
                    {
                        'Key': 'old-file.json',
                        'LastModified': old_date
                    },
                    {
                        'Key': 'recent-file.json',
                        'LastModified': recent_date
                    }
                ]
            }
        ]
        
        cutoff_date = datetime.utcnow() - timedelta(days=730)
        objects = list_old_s3_objects('test-bucket', cutoff_date)
        
        # Only old file should be included
        assert len(objects) == 1
        assert objects[0] == 'old-file.json'
    
    @patch('data_retention.index.s3_client')
    def test_list_old_s3_objects_empty_bucket(self, mock_s3):
        """Test listing objects from empty bucket"""
        mock_paginator = Mock()
        mock_s3.get_paginator.return_value = mock_paginator
        
        mock_paginator.paginate.return_value = [{}]  # No Contents key
        
        cutoff_date = datetime.utcnow() - timedelta(days=730)
        objects = list_old_s3_objects('test-bucket', cutoff_date)
        
        assert len(objects) == 0
    
    @patch('data_retention.index.s3_client')
    def test_delete_s3_objects(self, mock_s3):
        """Test deleting S3 objects"""
        objects_to_delete = ['file1.json', 'file2.json']
        
        mock_s3.delete_objects.return_value = {
            'Deleted': [
                {'Key': 'file1.json'},
                {'Key': 'file2.json'}
            ]
        }
        
        deleted_count = delete_s3_objects('test-bucket', objects_to_delete, dry_run=False)
        
        assert deleted_count == 2
        mock_s3.delete_objects.assert_called_once()
    
    @patch('data_retention.index.s3_client')
    def test_delete_s3_objects_dry_run(self, mock_s3):
        """Test dry run mode for S3 deletion"""
        objects_to_delete = ['file1.json']
        
        deleted_count = delete_s3_objects('test-bucket', objects_to_delete, dry_run=True)
        
        assert deleted_count == 1
        mock_s3.delete_objects.assert_not_called()
    
    @patch('data_retention.index.s3_client')
    def test_delete_s3_objects_batching(self, mock_s3):
        """Test batch deletion for large number of objects"""
        # Create 1500 objects (should require 2 batches)
        objects_to_delete = [f'file{i}.json' for i in range(1500)]
        
        mock_s3.delete_objects.return_value = {
            'Deleted': [{'Key': key} for key in objects_to_delete[:1000]]
        }
        
        deleted_count = delete_s3_objects('test-bucket', objects_to_delete, dry_run=False)
        
        assert deleted_count >= 1000
        assert mock_s3.delete_objects.call_count == 2
    
    @patch('data_retention.index.delete_s3_objects')
    @patch('data_retention.index.list_old_s3_objects')
    @patch('data_retention.index.delete_dynamodb_records')
    @patch('data_retention.index.scan_old_dynamodb_records')
    @patch('data_retention.index.calculate_cutoff_date')
    def test_lambda_handler_success(
        self,
        mock_cutoff,
        mock_scan,
        mock_delete_db,
        mock_list_s3,
        mock_delete_s3
    ):
        """Test successful Lambda handler execution"""
        cutoff = datetime.utcnow() - timedelta(days=730)
        mock_cutoff.return_value = cutoff
        
        mock_scan.return_value = [
            {'PK': 'COMPETITOR#test1', 'SK': 'SNAPSHOT#2023-01-01'}
        ]
        mock_delete_db.return_value = 1
        
        mock_list_s3.return_value = ['old-file.json']
        mock_delete_s3.return_value = 1
        
        result = lambda_handler({}, {})
        
        assert result['statusCode'] == 200
        assert result['body']['dynamodb']['records_deleted'] == 1
        assert result['body']['s3']['objects_deleted'] == 1
    
    @patch('data_retention.index.calculate_cutoff_date')
    def test_lambda_handler_error(self, mock_cutoff):
        """Test Lambda handler error handling"""
        mock_cutoff.side_effect = Exception("Test error")
        
        result = lambda_handler({}, {})
        
        assert result['statusCode'] == 500
        assert 'error' in result['body']
