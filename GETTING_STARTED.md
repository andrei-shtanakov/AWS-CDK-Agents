# Getting Started - AI Market Research Platform

## Project Overview

The AI Market Research Platform is a fully implemented serverless AWS application for automated market intelligence gathering and analysis.

## What's Implemented

### Infrastructure (5 CDK Stacks)
- **DataStack**: DynamoDB tables (5) + S3 bucket
- **ComputeStack**: Lambda functions (6) + Lambda Layer
- **OrchestrationStack**: Step Functions workflows (3) + EventBridge schedules
- **ApiStack**: REST API with 10 endpoints + API Key auth
- **MonitoringStack**: CloudWatch dashboard + alarms + SNS alerts

### Lambda Functions (6 Agents)
- **CompetitorMonitorAgent**: Web scraping and product data collection
- **TrendAnalyzerAgent**: Market trend analysis with AWS Comprehend
- **InsightGeneratorAgent**: AI insights with AWS Bedrock
- **ReportGeneratorAgent**: Report creation and email distribution
- **ApiHandler**: REST API request handling
- **DataRetentionAgent**: GDPR-compliant data lifecycle management

### Shared Modules
- Data models (Pydantic)
- Storage layer (DynamoDB/S3)
- Web scraping utilities
- PII anonymization
- Metrics and monitoring

### Dashboard (React)
- Overview with key metrics
- Competitor analysis
- Trend exploration
- AI insights viewer
- Report management
- System health monitoring
- Settings configuration

### Testing
- 213 tests (unit, integration, property-based)
- All tests passing

## Quick Start

### 1. Deploy Infrastructure

```bash
cd infrastructure
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

cdk bootstrap
cdk deploy --all
```

### 2. Prepare Lambda Layer

```bash
cd lambda

# Install dependencies for Linux Lambda runtime
uv pip install -r requirements.txt \
  --target layer/python \
  --python-platform x86_64-manylinux2014 \
  --python-version 3.11

# Copy shared modules
cp -r shared layer/python/
```

### 3. Get API Access

```bash
# Get API URL
aws cloudformation describe-stacks \
  --stack-name MarketIntel-ApiStack \
  --query 'Stacks[0].Outputs[?OutputKey==`ApiUrl`].OutputValue' \
  --output text

# Get API Key
aws apigateway get-api-keys --include-values \
  --query 'items[?name==`MarketIntel-ApiKey`].value' \
  --output text
```

### 4. Test API

```bash
API_URL="https://xxx.execute-api.eu-central-1.amazonaws.com/prod"
API_KEY="your-api-key"

curl -H "x-api-key: $API_KEY" "$API_URL/api/competitors"
```

### 5. Run Dashboard (Optional)

```bash
cd dashboard
npm install

# Update .env with your API URL
echo "VITE_API_BASE_URL=$API_URL/api" > .env

npm run dev
```

## Using the Agents

### Monitor Competitors

```bash
aws lambda invoke \
  --function-name MarketIntel-ComputeStack-CompetitorMonitorAgent... \
  --cli-binary-format raw-in-base64-out \
  --payload '{
    "competitors": [{
      "competitor_id": "example_store",
      "name": "Example Store",
      "website": "example.com",
      "urls": ["https://example.com/products"]
    }]
  }' /tmp/response.json

cat /tmp/response.json
```

### Analyze Trends

```bash
aws lambda invoke \
  --function-name MarketIntel-ComputeStack-TrendAnalyzerAgent... \
  --cli-binary-format raw-in-base64-out \
  --payload '{
    "data_sources": [{"type": "ecommerce", "s3_key": "path/to/data.json"}],
    "keywords": ["keyword1", "keyword2"],
    "market_segment": "your_segment"
  }' /tmp/response.json

cat /tmp/response.json
```

### Generate Insights

```bash
aws lambda invoke \
  --function-name MarketIntel-ComputeStack-InsightGeneratorAgent... \
  --cli-binary-format raw-in-base64-out \
  --payload '{
    "analysis_type": "market_overview",
    "market_segment": "your_segment",
    "time_range_days": 30
  }' /tmp/response.json

cat /tmp/response.json
```

## Monitoring

### CloudWatch Logs

```bash
# View Lambda logs
aws logs tail /aws/lambda/MarketIntel-ComputeStack-CompetitorMonitorAgent... --follow

# View recent errors
aws logs filter-log-events \
  --log-group-name /aws/lambda/MarketIntel-ComputeStack-TrendAnalyzerAgent... \
  --filter-pattern "ERROR"
```

### View Metrics

Access the CloudWatch dashboard in AWS Console:
- Lambda invocations and errors
- API Gateway requests
- Step Functions executions

## Run Tests

```bash
cd lambda
source ../.venv/bin/activate

# All tests
python -m pytest tests/ -v

# Specific module
python -m pytest tests/test_storage.py -v
```

## Cleanup

### Quick (CDK only)
```bash
cd infrastructure
cdk destroy --all
```
Note: Leaves S3 and DynamoDB (RETAIN policy).

### Full cleanup (all resources)
```bash
cd infrastructure
./cleanup.sh
```

This removes:
- All CDK stacks
- S3 buckets (emptied first)
- DynamoDB tables
- CloudWatch log groups

## Documentation

| Document | Description |
|----------|-------------|
| [README.md](README.md) | Project overview |
| [PROJECT_SETUP.md](PROJECT_SETUP.md) | Detailed setup |
| [infrastructure/README.md](infrastructure/README.md) | CDK stacks |
| [lambda/README.md](lambda/README.md) | Lambda functions |
| [dashboard/README.md](dashboard/README.md) | React frontend |
| [infrastructure/SECRETS_SETUP.md](infrastructure/SECRETS_SETUP.md) | API keys |

## Troubleshooting

### Lambda "No module" Error

Ensure Lambda Layer has all dependencies:
```bash
cd lambda
uv pip install -r requirements.txt --target layer/python --python-platform x86_64-manylinux2014 --python-version 3.11
cp -r shared layer/python/
```

Then redeploy:
```bash
cd ../infrastructure
cdk deploy MarketIntel-ComputeStack
```

### API "Missing Authentication Token"

Include API key in request headers:
```bash
curl -H "x-api-key: YOUR_API_KEY" https://api-url/api/endpoint
```

### CDK Bootstrap Error

Update CDK CLI:
```bash
npm install -g aws-cdk@latest
cdk bootstrap
```

## Cost

~200-400 EUR/month for production workload (serverless pay-per-use).

## License

Proprietary - BuildLearn Innovations
