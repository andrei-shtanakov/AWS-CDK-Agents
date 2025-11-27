# AI Market Research Platform - Project Setup

This document provides an overview of the project structure and setup instructions.

## Project Structure

```
.
├── .kiro/
│   └── specs/
│       └── ai-market-research-platform/
│           ├── requirements.md    # Feature requirements
│           ├── design.md          # System design
│           ├── tasks.md           # Implementation tasks
│           └── cost-estimate.md   # Cost analysis
├── infrastructure/               # AWS CDK infrastructure code
│   ├── stacks/
│   │   ├── data_stack.py        # DynamoDB & S3
│   │   ├── compute_stack.py     # Lambda functions & Layer
│   │   ├── orchestration_stack.py # Step Functions
│   │   ├── api_stack.py         # API Gateway
│   │   └── monitoring_stack.py  # CloudWatch & alarms
│   ├── app.py                   # CDK app entry point
│   ├── cdk.json                 # CDK configuration
│   ├── requirements.txt         # Python dependencies
│   └── README.md                # Infrastructure docs
├── lambda/                      # Lambda function code
│   ├── competitor_monitor/      # Web scraping agent
│   │   └── index.py
│   ├── trend_analyzer/          # Trend analysis agent
│   │   └── index.py
│   ├── insight_generator/       # AI insights agent
│   │   └── index.py
│   ├── report_generator/        # Report creation agent
│   │   └── index.py
│   ├── api_handler/             # API Gateway handler
│   │   └── index.py
│   ├── data_retention/          # Data lifecycle management
│   │   └── index.py
│   ├── shared/                  # Shared modules
│   │   ├── models.py            # Pydantic data models
│   │   ├── storage.py           # DynamoDB/S3 operations
│   │   ├── scraper.py           # Web scraping utilities
│   │   ├── extractors.py        # Data extraction
│   │   ├── forecasting.py       # Trend forecasting
│   │   ├── pii_anonymizer.py    # GDPR compliance
│   │   ├── gdpr_compliance.py   # Data privacy
│   │   └── metrics.py           # CloudWatch metrics
│   ├── tests/                   # Test suite
│   │   ├── test_storage.py
│   │   ├── test_scraper.py
│   │   ├── test_models.py
│   │   └── ... (213 tests total)
│   ├── layer/                   # Lambda Layer
│   │   └── python/              # Dependencies for Lambda
│   ├── requirements.txt         # Python dependencies
│   └── README.md                # Lambda docs
├── dashboard/                   # React frontend
│   ├── src/
│   │   ├── pages/              # Dashboard pages
│   │   │   ├── Overview.tsx
│   │   │   ├── Competitors.tsx
│   │   │   ├── Trends.tsx
│   │   │   ├── Insights.tsx
│   │   │   ├── Reports.tsx
│   │   │   ├── Settings.tsx
│   │   │   └── SystemHealth.tsx
│   │   ├── components/         # Reusable components
│   │   ├── services/           # API client
│   │   └── App.tsx
│   ├── package.json
│   └── README.md
└── README.md                    # Main project README
```

## Quick Start

### 1. Infrastructure Setup

```bash
cd infrastructure
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 2. Configure AWS

```bash
# Configure AWS credentials
aws configure

# Bootstrap CDK (first time only)
cdk bootstrap aws://ACCOUNT-ID/eu-central-1
```

### 3. Deploy Infrastructure

```bash
# Synthesize CloudFormation templates
cdk synth

# Deploy all stacks
cdk deploy --all
```

### 4. Install Lambda Layer Dependencies

```bash
cd ../lambda

# Using uv (recommended for cross-platform compatibility)
uv pip install -r requirements.txt --target layer/python --python-platform x86_64-manylinux2014 --python-version 3.11

# Copy shared modules to layer
cp -r shared layer/python/
```

### 5. Configure Secrets (optional)

```bash
# Copy template and add your credentials
cp secrets-template.json secrets.json
# Edit secrets.json with your API keys

# Create secrets in AWS
aws secretsmanager create-secret \
    --name market-intel/api-keys \
    --secret-string file://secrets.json
```

### 6. Run Dashboard (optional)

```bash
cd dashboard
npm install
npm run dev
```

## Implementation Status

### Completed

- **Infrastructure**: All 5 CDK stacks deployed
- **Data Models**: Pydantic models for all entities
- **Storage Layer**: DynamoDB and S3 operations
- **Web Scraping**: Scraper with rate limiting and error handling
- **Competitor Monitor Agent**: Full implementation
- **Trend Analyzer Agent**: Full implementation with Comprehend
- **Insight Generator Agent**: Full implementation with Bedrock
- **Report Generator Agent**: Full implementation with SES
- **API Handler**: REST API endpoints
- **Data Retention**: GDPR-compliant data lifecycle management
- **Dashboard**: React frontend with all pages
- **Testing**: 213 tests (unit, integration, property-based)

## Key Resources

### DynamoDB Tables
- **Competitors**: Stores competitor product data with time-series tracking
- **Trends**: Stores identified market trends with categorization
- **Insights**: Stores AI-generated insights and recommendations
- **Reports**: Stores generated report metadata
- **Webhooks**: Stores webhook configurations

### Lambda Functions
- **CompetitorMonitorAgent**: Scrapes competitor websites
- **TrendAnalyzerAgent**: Analyzes trends with Comprehend
- **InsightGeneratorAgent**: Generates insights with Bedrock LLM
- **ReportGeneratorAgent**: Creates and distributes reports
- **ApiHandler**: Handles dashboard API requests
- **DataRetentionAgent**: Manages data lifecycle and GDPR compliance

### Step Functions Workflows
- **DailyMonitoringWorkflow**: Runs competitor monitoring daily at 2 AM UTC
- **WeeklyAnalysisWorkflow**: Runs trend analysis weekly on Mondays at 3 AM UTC
- **MonthlyReportingWorkflow**: Generates monthly reports on 1st at 4 AM UTC

### API Endpoints
- `GET /api/competitors` - List competitors
- `GET /api/competitors/{id}` - Get competitor details
- `GET /api/competitors/{id}/history` - Get competitor history
- `GET /api/trends` - List trends
- `GET /api/trends/{id}` - Get trend details
- `GET /api/insights` - List insights
- `GET /api/insights/{id}` - Get insight details
- `GET /api/reports` - List reports
- `POST /api/reports/generate` - Generate custom report
- `GET /api/metrics` - Get system metrics

## Development Workflow

1. **Infrastructure Changes**: Modify CDK stacks in `infrastructure/stacks/`
2. **Lambda Code**: Implement agent logic in `lambda/*/index.py`
3. **Shared Modules**: Add common code to `lambda/shared/`
4. **Testing**: Run tests with `pytest tests/ -v`
5. **Deployment**: Use `cdk deploy` to update infrastructure
6. **Monitoring**: Check CloudWatch dashboard and logs

## Testing

```bash
cd lambda
source ../.venv/bin/activate

# Run all tests
python -m pytest tests/ -v

# Run specific test file
python -m pytest tests/test_storage.py -v

# Run with coverage
python -m pytest tests/ --cov=shared --cov-report=html
```

## Cost Considerations

The infrastructure uses serverless services with pay-per-use pricing:
- **Lambda**: Charged per invocation and duration
- **DynamoDB**: On-demand billing mode
- **S3**: Storage and request charges
- **API Gateway**: Per request pricing
- **Step Functions**: Per state transition

Estimated monthly cost: 200-400 EUR (see cost-estimate.md for details)

## Security

- All data encrypted at rest (S3 SSE, DynamoDB AWS-managed encryption)
- All data encrypted in transit (TLS 1.2+)
- IAM roles with least-privilege permissions
- API authentication via API keys
- Secrets stored in AWS Secrets Manager
- GDPR-compliant PII handling with anonymization
- CloudTrail logging enabled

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

This script removes:
1. All CDK stacks
2. S3 buckets (emptied first)
3. DynamoDB tables
4. CloudWatch log groups

Options:
- `./cleanup.sh --force` - Skip confirmation prompts

## Support & Documentation

- **Requirements**: `.kiro/specs/ai-market-research-platform/requirements.md`
- **Design**: `.kiro/specs/ai-market-research-platform/design.md`
- **Infrastructure**: `infrastructure/README.md`
- **Lambda Functions**: `lambda/README.md`
- **Dashboard**: `dashboard/README.md`
- **AWS CDK Docs**: https://docs.aws.amazon.com/cdk/
- **AWS Lambda Docs**: https://docs.aws.amazon.com/lambda/

## License

Proprietary - BuildLearn Innovations
