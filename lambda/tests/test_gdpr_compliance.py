"""
Tests for GDPR compliance functionality.
"""

import sys
from pathlib import Path
from datetime import datetime
from unittest.mock import Mock, patch, MagicMock
import pytest

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

from shared.gdpr_compliance import GDPRCompliance, GDPRComplianceError


@pytest.fixture
def mock_boto3_services():
    """Fixture that provides mocked boto3 services"""
    mock_dynamodb = MagicMock()
    mock_s3 = MagicMock()
    mock_table = MagicMock()
    mock_dynamodb.Table.return_value = mock_table

    return {
        'dynamodb': mock_dynamodb,
        's3': mock_s3,
        'table': mock_table
    }


@pytest.fixture
def gdpr_client(mock_boto3_services):
    """Fixture that creates GDPRCompliance with mocked boto3"""
    with patch('shared.gdpr_compliance.boto3') as mock_boto3:
        mock_boto3.resource.return_value = mock_boto3_services['dynamodb']
        mock_boto3.client.return_value = mock_boto3_services['s3']

        gdpr = GDPRCompliance('test-table', 'test-bucket')
        # Attach mocks for test assertions
        gdpr._mock_table = mock_boto3_services['table']
        gdpr._mock_s3 = mock_boto3_services['s3']
        yield gdpr


class TestGDPRCompliance:
    """Test GDPR compliance functionality"""

    def test_export_user_data_success(self, gdpr_client):
        """Test successful user data export"""
        user_id = 'user@example.com'

        # Mock DynamoDB scan
        gdpr_client._mock_table.scan.return_value = {
            'Items': [
                {'PK': 'COMPETITOR#test', 'SK': 'SNAPSHOT#2024-01-01', 'data': user_id}
            ]
        }

        # Mock S3 list
        mock_paginator = Mock()
        gdpr_client._mock_s3.get_paginator.return_value = mock_paginator
        mock_paginator.paginate.return_value = [
            {
                'Contents': [
                    {
                        'Key': f'data/{user_id}/file.json',
                        'Size': 1024,
                        'LastModified': datetime.utcnow()
                    }
                ]
            }
        ]

        result = gdpr_client.export_user_data(user_id)

        assert result['user_identifier'] == user_id
        assert result['record_count'] == 1
        assert 'database_records' in result['data_categories']
        assert 's3_objects' in result['data_categories']

    def test_export_user_data_no_records(self, gdpr_client):
        """Test export when no user data exists"""
        user_id = 'nonexistent@example.com'

        # Mock empty results
        gdpr_client._mock_table.scan.return_value = {'Items': []}

        mock_paginator = Mock()
        gdpr_client._mock_s3.get_paginator.return_value = mock_paginator
        mock_paginator.paginate.return_value = [{}]

        result = gdpr_client.export_user_data(user_id)

        assert result['user_identifier'] == user_id
        assert result['record_count'] == 0
        assert len(result['data_categories']['database_records']) == 0

    def test_delete_user_data_requires_confirmation(self, gdpr_client):
        """Test that deletion requires confirmation"""
        user_id = 'user@example.com'

        with pytest.raises(GDPRComplianceError) as exc_info:
            gdpr_client.delete_user_data(user_id, confirmation=False)

        assert 'confirmation' in str(exc_info.value).lower()

    def test_delete_user_data_success(self, gdpr_client):
        """Test successful user data deletion"""
        user_id = 'user@example.com'

        # Mock export for audit trail
        gdpr_client._mock_table.scan.return_value = {
            'Items': [
                {'PK': 'COMPETITOR#test', 'SK': 'SNAPSHOT#2024-01-01', 'data': user_id}
            ]
        }

        mock_paginator = Mock()
        gdpr_client._mock_s3.get_paginator.return_value = mock_paginator
        mock_paginator.paginate.return_value = [
            {
                'Contents': [
                    {
                        'Key': f'data/{user_id}/file.json',
                        'Size': 1024,
                        'LastModified': datetime.utcnow()
                    }
                ]
            }
        ]

        # Mock S3 delete
        gdpr_client._mock_s3.delete_objects.return_value = {
            'Deleted': [{'Key': f'data/{user_id}/file.json'}]
        }

        result = gdpr_client.delete_user_data(user_id, confirmation=True)

        assert result['user_identifier'] == user_id
        assert result['dynamodb_records_deleted'] == 1
        assert result['s3_objects_deleted'] == 1
        assert 'audit_trail' in result

    def test_delete_user_data_with_errors(self, gdpr_client):
        """Test deletion with partial failures"""
        user_id = 'user@example.com'

        # Mock export
        gdpr_client._mock_table.scan.return_value = {'Items': []}

        mock_paginator = Mock()
        gdpr_client._mock_s3.get_paginator.return_value = mock_paginator
        mock_paginator.paginate.return_value = [
            {
                'Contents': [
                    {
                        'Key': f'data/{user_id}/file.json',
                        'Size': 1024,
                        'LastModified': datetime.utcnow()
                    }
                ]
            }
        ]

        # Mock S3 delete with errors
        gdpr_client._mock_s3.delete_objects.return_value = {
            'Deleted': [],
            'Errors': [
                {'Key': 'file.json', 'Message': 'Access denied'}
            ]
        }

        result = gdpr_client.delete_user_data(user_id, confirmation=True)

        assert result['user_identifier'] == user_id
        assert len(result['errors']) > 0

    def test_record_consent_success(self, gdpr_client):
        """Test recording user consent"""
        user_id = 'user@example.com'
        consent_type = 'data_collection'

        consent_id = gdpr_client.record_consent(user_id, consent_type, True)

        assert consent_id is not None
        assert consent_type in consent_id
        gdpr_client._mock_table.put_item.assert_called_once()

    def test_record_consent_with_metadata(self, gdpr_client):
        """Test recording consent with metadata"""
        user_id = 'user@example.com'
        consent_type = 'marketing'
        metadata = {'source': 'web', 'ip': '192.168.1.1'}

        consent_id = gdpr_client.record_consent(
            user_id,
            consent_type,
            False,
            metadata
        )

        assert consent_id is not None
        gdpr_client._mock_table.put_item.assert_called_once()

        # Verify metadata was included
        call_args = gdpr_client._mock_table.put_item.call_args
        item = call_args[1]['Item']
        assert item['metadata'] == metadata

    def test_get_consent_history_success(self, gdpr_client):
        """Test retrieving consent history"""
        user_id = 'user@example.com'

        gdpr_client._mock_table.query.return_value = {
            'Items': [
                {
                    'PK': f'CONSENT#{user_id}',
                    'SK': 'TYPE#data_collection#2024-01-01',
                    'granted': True,
                    'timestamp': '2024-01-01T00:00:00'
                },
                {
                    'PK': f'CONSENT#{user_id}',
                    'SK': 'TYPE#data_collection#2024-01-02',
                    'granted': False,
                    'timestamp': '2024-01-02T00:00:00'
                }
            ]
        }

        history = gdpr_client.get_consent_history(user_id)

        assert len(history) == 2
        assert history[0]['granted'] == True
        assert history[1]['granted'] == False

    def test_get_consent_history_filtered(self, gdpr_client):
        """Test retrieving consent history filtered by type"""
        user_id = 'user@example.com'
        consent_type = 'marketing'

        gdpr_client._mock_table.query.return_value = {
            'Items': [
                {
                    'PK': f'CONSENT#{user_id}',
                    'SK': f'TYPE#{consent_type}#2024-01-01',
                    'granted': True,
                    'timestamp': '2024-01-01T00:00:00'
                }
            ]
        }

        history = gdpr_client.get_consent_history(user_id, consent_type)

        assert len(history) == 1
        # Verify query was called with consent type filter
        call_args = gdpr_client._mock_table.query.call_args
        assert ':sk_prefix' in call_args[1]['ExpressionAttributeValues']

    def test_get_consent_history_empty(self, gdpr_client):
        """Test retrieving consent history when none exists"""
        user_id = 'newuser@example.com'

        gdpr_client._mock_table.query.return_value = {'Items': []}

        history = gdpr_client.get_consent_history(user_id)

        assert len(history) == 0

    def test_check_consent_granted(self, gdpr_client):
        """Test checking if consent is granted"""
        user_id = 'user@example.com'
        consent_type = 'data_collection'

        gdpr_client._mock_table.query.return_value = {
            'Items': [
                {
                    'PK': f'CONSENT#{user_id}',
                    'SK': f'TYPE#{consent_type}#2024-01-01',
                    'granted': True,
                    'timestamp': '2024-01-01T00:00:00'
                }
            ]
        }

        is_granted = gdpr_client.check_consent(user_id, consent_type)

        assert is_granted == True

    def test_check_consent_denied(self, gdpr_client):
        """Test checking if consent is denied"""
        user_id = 'user@example.com'
        consent_type = 'marketing'

        gdpr_client._mock_table.query.return_value = {
            'Items': [
                {
                    'PK': f'CONSENT#{user_id}',
                    'SK': f'TYPE#{consent_type}#2024-01-01',
                    'granted': False,
                    'timestamp': '2024-01-01T00:00:00'
                }
            ]
        }

        is_granted = gdpr_client.check_consent(user_id, consent_type)

        assert is_granted == False

    def test_check_consent_no_history(self, gdpr_client):
        """Test checking consent when no history exists"""
        user_id = 'newuser@example.com'
        consent_type = 'data_collection'

        gdpr_client._mock_table.query.return_value = {'Items': []}

        is_granted = gdpr_client.check_consent(user_id, consent_type)

        assert is_granted == False

    def test_check_consent_uses_latest(self, gdpr_client):
        """Test that check_consent uses the most recent consent record"""
        user_id = 'user@example.com'
        consent_type = 'data_collection'

        # Multiple consent records, latest is False
        gdpr_client._mock_table.query.return_value = {
            'Items': [
                {
                    'PK': f'CONSENT#{user_id}',
                    'SK': f'TYPE#{consent_type}#2024-01-01',
                    'granted': True,
                    'timestamp': '2024-01-01T00:00:00'
                },
                {
                    'PK': f'CONSENT#{user_id}',
                    'SK': f'TYPE#{consent_type}#2024-01-02',
                    'granted': False,
                    'timestamp': '2024-01-02T00:00:00'
                }
            ]
        }

        is_granted = gdpr_client.check_consent(user_id, consent_type)

        # Should use the latest (2024-01-02) which is False
        assert is_granted == False
