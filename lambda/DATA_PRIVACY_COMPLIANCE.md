# Data Privacy and Compliance Implementation

This document describes the data privacy and compliance features implemented for the AI Market Research Platform.

## Overview

The platform implements comprehensive data privacy and compliance features to meet GDPR requirements and protect user data:

1. **PII Detection and Anonymization** - Automatically detects and anonymizes personally identifiable information
2. **Data Retention Policies** - Automatically deletes data older than 24 months
3. **GDPR Compliance Features** - Supports data export, right to deletion, and consent management

## 1. PII Detection and Anonymization

### Module: `lambda/shared/pii_anonymizer.py`

The PII anonymizer automatically detects and anonymizes the following types of personally identifiable information:

- **Email addresses** - e.g., `john.doe@example.com` → `[EMAIL_REDACTED]`
- **Phone numbers** - Various formats including international, US, and EU formats
- **Credit card numbers** - e.g., `1234-5678-9012-3456` → `[CARD_REDACTED]`
- **Social Security Numbers** - US format (XXX-XX-XXXX)
- **IP addresses** - IPv4 addresses
- **Street addresses** - Common address patterns
- **ZIP codes** - US postal codes
- **Names with titles** - e.g., `Dr. John Smith` → `[NAME_REDACTED]`

### Integration

The PII anonymizer is integrated into the `DataStorage` class and automatically anonymizes data before storing it in DynamoDB or S3:

```python
from shared.storage import DataStorage

# PII anonymization is enabled by default
storage = DataStorage(
    dynamodb_table_name='market-intelligence',
    s3_bucket_name='buildlearn-market-intelligence',
    enable_pii_anonymization=True  # Default
)

# All save operations automatically anonymize PII
storage.save_competitor_data(competitor_data)
storage.save_trend(trend_data)
storage.save_insight(insight_data)
```

### Usage Examples

```python
from shared.pii_anonymizer import get_anonymizer

anonymizer = get_anonymizer()

# Anonymize text
text = "Contact me at john.doe@example.com or (555) 123-4567"
anonymized, replacements = anonymizer.anonymize_text(text)
# Result: "Contact me at [EMAIL_REDACTED] or [PHONE_REDACTED]"

# Anonymize dictionary
data = {
    'name': 'Dr. John Smith',
    'email': 'john@example.com',
    'description': 'Product feedback'
}
sanitized = anonymizer.sanitize_for_storage(data)
# Result: name and email are anonymized, description unchanged
```

## 2. Data Retention Policies

### Module: `lambda/data_retention/index.py`

The data retention Lambda function enforces a 24-month retention policy by automatically deleting old data from both DynamoDB and S3.

### Features

- **Automatic Deletion** - Runs daily at 1 AM UTC via EventBridge schedule
- **Cutoff Date** - Deletes data older than 730 days (24 months)
- **Audit Trail** - Creates audit logs before deletion
- **Dry Run Mode** - Supports testing without actual deletion
- **Batch Processing** - Efficiently handles large datasets

### Configuration

Environment variables:
- `DYNAMODB_TABLE_NAME` - DynamoDB table to clean up
- `S3_BUCKET_NAME` - S3 bucket to clean up
- `RETENTION_DAYS` - Number of days to retain data (default: 730)
- `DRY_RUN` - Set to 'true' for testing without deletion

### Execution

The function is scheduled to run daily via EventBridge:

```python
# infrastructure/stacks/orchestration_stack.py
data_retention_schedule = events.Rule(
    self,
    "DataRetentionSchedule",
    schedule=events.Schedule.cron(
        minute="0",
        hour="1",  # 1 AM UTC
        month="*",
        week_day="*",
        year="*"
    ),
    description="Triggers daily data retention enforcement",
    enabled=True
)
```

### Manual Execution

For testing or manual cleanup:

```bash
# Set environment variables
export DYNAMODB_TABLE_NAME=market-intelligence
export S3_BUCKET_NAME=buildlearn-market-intelligence
export RETENTION_DAYS=730
export DRY_RUN=true  # Test without deleting

# Run locally
python lambda/data_retention/index.py
```

## 3. GDPR Compliance Features

### Module: `lambda/shared/gdpr_compliance.py`

Implements GDPR compliance features including:

1. **Right to Access** - Export all user data
2. **Right to be Forgotten** - Delete all user data
3. **Consent Management** - Record and track user consent

### API Endpoints

#### Export User Data (Right to Access)

```http
POST /api/gdpr/export
Content-Type: application/json

{
  "user_identifier": "user@example.com"
}
```

Response:
```json
{
  "message": "Data export completed",
  "user_identifier": "user@example.com",
  "record_count": 42,
  "download_url": "https://s3.amazonaws.com/...",
  "expires_in": 3600
}
```

#### Delete User Data (Right to be Forgotten)

```http
POST /api/gdpr/delete
Content-Type: application/json

{
  "user_identifier": "user@example.com",
  "confirmation": true
}
```

Response:
```json
{
  "message": "Data deletion completed",
  "user_identifier": "user@example.com",
  "dynamodb_records_deleted": 42,
  "s3_objects_deleted": 15,
  "audit_trail": "gdpr-deletions/user@example.com/2025-11-26T12:00:00.json",
  "errors": []
}
```

#### Record Consent

```http
POST /api/gdpr/consent
Content-Type: application/json

{
  "user_identifier": "user@example.com",
  "consent_type": "data_collection",
  "granted": true,
  "metadata": {
    "source": "web",
    "ip": "192.168.1.1"
  }
}
```

#### Get Consent History

```http
GET /api/gdpr/consent?user_identifier=user@example.com&consent_type=data_collection
```

Response:
```json
{
  "user_identifier": "user@example.com",
  "consent_type": "data_collection",
  "current_consent": true,
  "history": [
    {
      "PK": "CONSENT#user@example.com",
      "SK": "TYPE#data_collection#2025-11-26T12:00:00",
      "granted": true,
      "timestamp": "2025-11-26T12:00:00",
      "metadata": {}
    }
  ],
  "record_count": 1
}
```

### Usage Examples

```python
from shared.gdpr_compliance import GDPRCompliance

gdpr = GDPRCompliance('market-intelligence', 'buildlearn-market-intelligence')

# Export user data
export_data = gdpr.export_user_data('user@example.com')

# Delete user data (requires confirmation)
deletion_stats = gdpr.delete_user_data('user@example.com', confirmation=True)

# Record consent
consent_id = gdpr.record_consent(
    'user@example.com',
    'data_collection',
    granted=True,
    metadata={'source': 'web'}
)

# Check consent
is_granted = gdpr.check_consent('user@example.com', 'data_collection')
```

## Testing

All features are thoroughly tested with unit tests:

- **PII Anonymizer**: 26 tests covering all PII types and edge cases
- **Data Retention**: 15 tests covering deletion logic and error handling
- **GDPR Compliance**: 14 tests covering all GDPR operations

Run tests:
```bash
cd lambda
python -m pytest tests/test_pii_anonymizer.py -v
python -m pytest tests/test_data_retention.py -v
python -m pytest tests/test_gdpr_compliance.py -v
```

## Compliance Notes

### GDPR Compliance

The implementation addresses key GDPR requirements:

- **Article 15 (Right to Access)** - Users can export all their data
- **Article 17 (Right to be Forgotten)** - Users can request deletion of their data
- **Article 7 (Consent)** - System records and tracks user consent
- **Article 5 (Storage Limitation)** - Data is automatically deleted after 24 months
- **Article 32 (Security)** - PII is automatically anonymized before storage

### Data Residency

The system is deployed in the EU region (eu-central-1) to comply with GDPR data residency requirements.

### Audit Trail

All GDPR operations create audit trails:
- Data exports are logged
- Data deletions create audit records before deletion
- Consent changes are tracked with timestamps

## Security Considerations

1. **Authentication Required** - All GDPR endpoints require API authentication
2. **Confirmation Required** - Data deletion requires explicit confirmation
3. **Audit Logging** - All operations are logged to CloudWatch
4. **Encryption** - Data is encrypted at rest (S3, DynamoDB) and in transit (TLS)
5. **Access Control** - IAM roles restrict access to sensitive operations

## Monitoring

CloudWatch metrics and alarms monitor:
- Data retention execution status
- GDPR operation success/failure rates
- PII anonymization errors
- Audit trail completeness

## Future Enhancements

Potential improvements:
1. Add support for more PII patterns (passport numbers, driver's licenses)
2. Implement data portability in additional formats (XML, CSV)
3. Add automated GDPR compliance reporting
4. Implement data minimization recommendations
5. Add support for CCPA and other privacy regulations
