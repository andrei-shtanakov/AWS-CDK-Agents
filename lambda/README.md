# Lambda Functions

This directory contains the Lambda function code for the AI Market Research Platform agents.

## Structure

```
lambda/
├── competitor_monitor/    # Monitors competitor websites
│   └── index.py
├── trend_analyzer/        # Analyzes market trends
│   └── index.py
├── insight_generator/     # Generates AI insights
│   └── index.py
├── report_generator/      # Creates and sends reports
│   └── index.py
├── api_handler/          # Handles API requests
│   └── index.py
├── data_retention/       # GDPR data lifecycle management
│   └── index.py
├── shared/               # Shared modules
│   ├── __init__.py
│   ├── models.py         # Pydantic data models
│   ├── storage.py        # DynamoDB/S3 operations
│   ├── scraper.py        # Web scraping utilities
│   ├── extractors.py     # Product data extraction
│   ├── forecasting.py    # Trend forecasting
│   ├── pii_anonymizer.py # PII detection and masking
│   ├── gdpr_compliance.py # GDPR compliance utilities
│   ├── metrics.py        # CloudWatch metrics
│   ├── tracing.py        # X-Ray tracing
│   └── ecommerce_processor.py
├── tests/                # Test suite (213 tests)
│   ├── test_storage.py
│   ├── test_scraper.py
│   ├── test_models.py
│   ├── test_extractors.py
│   ├── test_forecasting.py
│   ├── test_pii_anonymizer.py
│   ├── test_gdpr_compliance.py
│   ├── test_data_retention.py
│   └── ...
├── layer/                # Lambda Layer
│   └── python/           # Dependencies directory
├── requirements.txt      # Python dependencies
└── README.md            # This file
```

## Lambda Functions

### 1. Competitor Monitor Agent
- **Handler**: `competitor_monitor/index.handler`
- **Runtime**: Python 3.11
- **Timeout**: 15 minutes
- **Memory**: 1024 MB
- **Purpose**: Scrapes competitor websites and collects product data
- **Features**:
  - Rate-limited web scraping
  - Product data extraction
  - Price change detection
  - Raw HTML storage to S3
  - Structured data to DynamoDB

### 2. Trend Analyzer Agent
- **Handler**: `trend_analyzer/index.handler`
- **Runtime**: Python 3.11
- **Timeout**: 15 minutes
- **Memory**: 2048 MB
- **Purpose**: Analyzes trends using Amazon Comprehend
- **Features**:
  - Sentiment analysis
  - Key phrase extraction
  - Keyword frequency analysis
  - Trend identification
  - Social media processing

### 3. Insight Generator Agent
- **Handler**: `insight_generator/index.handler`
- **Runtime**: Python 3.11
- **Timeout**: 15 minutes
- **Memory**: 2048 MB
- **Purpose**: Generates insights using AWS Bedrock LLM
- **Features**:
  - Market overview analysis
  - Competitive intelligence
  - Trend predictions
  - Opportunity assessment
  - Actionable recommendations

### 4. Report Generator Agent
- **Handler**: `report_generator/index.handler`
- **Runtime**: Python 3.11
- **Timeout**: 10 minutes
- **Memory**: 1024 MB
- **Purpose**: Creates and distributes reports via SES
- **Features**:
  - HTML report generation
  - Chart creation with matplotlib
  - Email distribution
  - Report archival to S3

### 5. API Handler
- **Handler**: `api_handler/index.handler`
- **Runtime**: Python 3.11
- **Timeout**: 30 seconds
- **Memory**: 512 MB
- **Purpose**: Handles API Gateway requests
- **Features**:
  - RESTful endpoints
  - Query parameter handling
  - Error responses
  - CORS support

### 6. Data Retention Agent
- **Handler**: `data_retention/index.handler`
- **Runtime**: Python 3.11
- **Timeout**: 15 minutes
- **Memory**: 1024 MB
- **Purpose**: GDPR-compliant data lifecycle management
- **Features**:
  - Automatic data expiration
  - User data deletion
  - Audit logging
  - Compliance reporting

## Development

### Local Setup

1. Create virtual environment:
```bash
cd lambda
python3 -m venv .venv
source .venv/bin/activate
```

2. Install dependencies:
```bash
pip install -r requirements.txt
```

3. Configure environment variables:
```bash
cp .env.example .env
# Edit .env with your values
```

4. Run tests:
```bash
python -m pytest tests/ -v
```

### Lambda Layer Setup

The Lambda Layer provides shared dependencies to all functions:

```bash
# Using uv for cross-platform compatibility
uv pip install -r requirements.txt \
  --target layer/python \
  --python-platform x86_64-manylinux2014 \
  --python-version 3.11

# Copy shared modules
cp -r shared layer/python/
```

### Testing Individual Functions

```python
# Test competitor monitor
python -c "
from competitor_monitor.index import handler
event = {
    'competitors': [{
        'competitor_id': 'test',
        'name': 'Test',
        'website': 'example.com',
        'urls': ['https://example.com']
    }]
}
print(handler(event, None))
"
```

## Environment Variables

All Lambda functions have access to:

| Variable | Description |
|----------|-------------|
| `AWS_REGION` | AWS region (eu-central-1) |
| `DATA_BUCKET` | S3 bucket name for raw data |
| `COMPETITORS_TABLE` | DynamoDB table for competitors |
| `TRENDS_TABLE` | DynamoDB table for trends |
| `INSIGHTS_TABLE` | DynamoDB table for insights |
| `REPORTS_TABLE` | DynamoDB table for reports |

## Shared Modules

### models.py
Pydantic models for data validation:
- `CompetitorData`, `Product`, `PriceChange`
- `TrendData`, `TrendIndicator`
- `InsightData`, `Recommendation`
- `ReportData`

### storage.py
Data persistence layer:
- DynamoDB operations (CRUD)
- S3 operations (read/write)
- Batch operations

### scraper.py
Web scraping utilities:
- Rate-limited requests
- Retry logic with backoff
- HTML parsing with BeautifulSoup
- Error handling

### extractors.py
Product data extraction:
- Generic extractor
- LEGO-specific extractor
- Amazon-specific extractor

### pii_anonymizer.py
PII detection and masking:
- Email detection
- Phone number detection
- Credit card detection
- Address detection

### forecasting.py
Trend forecasting:
- Time series analysis
- Growth rate calculation
- Trend prediction

## Testing

```bash
# Run all tests
python -m pytest tests/ -v

# Run with coverage
python -m pytest tests/ --cov=shared --cov-report=html

# Run specific test file
python -m pytest tests/test_storage.py -v

# Run specific test
python -m pytest tests/test_models.py::test_product_validation -v
```

### Test Categories
- **Unit Tests**: Individual function testing
- **Integration Tests**: AWS service integration
- **Property-Based Tests**: Hypothesis-based testing

## Deployment

Lambda functions are deployed via CDK:

```bash
cd ../infrastructure
cdk deploy MarketIntel-ComputeStack
```

To update a single function manually:

```bash
cd lambda/competitor_monitor
zip -r /tmp/function.zip index.py
aws lambda update-function-code \
  --function-name MarketIntel-ComputeStack-CompetitorMonitorAgent... \
  --zip-file fileb:///tmp/function.zip
```

## Monitoring

### CloudWatch Logs

```bash
# View logs
aws logs tail /aws/lambda/MarketIntel-ComputeStack-CompetitorMonitorAgent... --follow

# Filter errors
aws logs filter-log-events \
  --log-group-name /aws/lambda/MarketIntel-ComputeStack-TrendAnalyzerAgent... \
  --filter-pattern "ERROR"
```

### X-Ray Tracing

All functions have X-Ray tracing enabled. View traces in AWS X-Ray console.

### Custom Metrics

Functions emit CloudWatch metrics:
- `ProductsCollected`
- `TrendsIdentified`
- `InsightsGenerated`
- `ReportsSent`

## Error Handling

All functions follow a consistent pattern:

```python
try:
    result = process_data()
    return {
        'statusCode': 200,
        'body': json.dumps(result)
    }
except ValueError as e:
    logger.error(f"Invalid input: {e}")
    return {
        'statusCode': 400,
        'body': json.dumps({'error': str(e)})
    }
except Exception as e:
    logger.error(f"Error: {e}", exc_info=True)
    return {
        'statusCode': 500,
        'body': json.dumps({'error': str(e)})
    }
```

## Best Practices

1. **Logging**: Use structured logging with context
2. **Timeouts**: Set appropriate timeouts for external calls
3. **Retries**: Implement exponential backoff for transient errors
4. **Idempotency**: Make functions idempotent where possible
5. **Cold Starts**: Minimize by using Lambda Layer
6. **Memory**: Right-size memory allocation
7. **Secrets**: Use Secrets Manager, never hardcode credentials
8. **PII**: Use pii_anonymizer for user data

## License

Proprietary - BuildLearn Innovations
