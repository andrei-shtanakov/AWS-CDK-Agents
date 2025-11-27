# AI Market Research Platform - Infrastructure

This directory contains the AWS CDK infrastructure code for the AI Market Research Platform.

## Architecture

The infrastructure is organized into the following stacks:

1. **DataStack** - DynamoDB tables and S3 buckets for data storage
2. **ComputeStack** - Lambda functions for AI agents
3. **OrchestrationStack** - Step Functions workflows and EventBridge schedules
4. **ApiStack** - API Gateway REST API for dashboard access
5. **MonitoringStack** - CloudWatch dashboards, alarms, and SNS alerts

## Prerequisites

- Python 3.11 or later
- AWS CLI configured with appropriate credentials
- AWS CDK CLI installed (`npm install -g aws-cdk`)
- An AWS account with permissions to create resources

## Setup

1. Install Python dependencies:
```bash
cd infrastructure
python3 -m venv .venv
source .venv/bin/activate  # On Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

2. Bootstrap CDK (first time only):
```bash
cdk bootstrap aws://ACCOUNT-ID/REGION
```

3. Configure context (optional):
Edit `cdk.json` to set:
- `region`: AWS region (default: eu-central-1)
- `stack_prefix`: Prefix for stack names (default: MarketIntel)

## Deployment

### Synthesize CloudFormation templates
```bash
cdk synth
```

### Deploy all stacks
```bash
cdk deploy --all
```

### Deploy specific stack
```bash
cdk deploy MarketIntel-DataStack
```

### Deploy with approval
```bash
cdk deploy --all --require-approval never
```

## Stack Dependencies

The stacks have the following dependencies:

```
DataStack (base)
    ↓
ComputeStack (depends on DataStack)
    ↓
OrchestrationStack (depends on ComputeStack)
    ↓
ApiStack (depends on DataStack, ComputeStack)
    ↓
MonitoringStack (depends on ComputeStack, OrchestrationStack, ApiStack)
```

## Resources Created

### DataStack
- S3 bucket for raw data with lifecycle policies
- DynamoDB tables:
  - Competitors (with GSI1: competitor_id+timestamp, GSI2: category+price)
  - Trends (with GSI1: category+date, GSI2: trend_type+growth_rate)
  - Insights (with GSI1: type+confidence_score, GSI2: status+generated_at)
  - Reports (with GSI1: report_type+generated_at)

### ComputeStack
- Lambda Layer with Python dependencies (requests, beautifulsoup4, pydantic, etc.)
- Lambda functions:
  - CompetitorMonitorAgent (15 min timeout, 1GB memory)
  - TrendAnalyzerAgent (15 min timeout, 2GB memory)
  - InsightGeneratorAgent (15 min timeout, 2GB memory)
  - ReportGeneratorAgent (10 min timeout, 1GB memory)
  - ApiHandler (30 sec timeout, 512MB memory)
  - DataRetentionAgent (15 min timeout, 1GB memory) - GDPR compliance
- IAM roles with permissions for:
  - DynamoDB read/write
  - S3 read/write
  - Bedrock model invocation
  - Comprehend NLP services
  - SES email sending
  - Secrets Manager access
  - X-Ray tracing

### OrchestrationStack
- Step Functions state machines:
  - DailyMonitoringWorkflow
  - WeeklyAnalysisWorkflow
  - MonthlyReportingWorkflow
- EventBridge rules:
  - Daily monitoring at 2 AM UTC
  - Weekly analysis on Mondays at 3 AM UTC
  - Monthly reporting on 1st of month at 4 AM UTC

### ApiStack
- API Gateway REST API with endpoints:
  - GET /api/competitors
  - GET /api/competitors/{id}
  - GET /api/competitors/{id}/history
  - GET /api/trends
  - GET /api/trends/{id}
  - GET /api/insights
  - GET /api/insights/{id}
  - GET /api/reports
  - POST /api/reports/generate
  - GET /api/metrics
- API Key authentication
- Usage plan with throttling and quotas
- CORS configuration

### MonitoringStack
- CloudWatch dashboard with metrics for all Lambda functions and API
- CloudWatch alarms:
  - Lambda failure alarms (3+ errors in 5 minutes)
  - API error rate alarm (10+ errors in 5 minutes)
  - Step Functions workflow failure alarm
- SNS topic for alert notifications

## Configuration

### Secrets Manager

Create secrets for API keys and credentials:

```bash
aws secretsmanager create-secret \
    --name market-intel/api-keys \
    --secret-string '{"twitter":"xxx","instagram":"xxx"}'
```

### SES Email Configuration

Configure SES sender identity:

```bash
aws ses verify-email-identity --email-address reports@buildlearn.com
```

### API Key

After deployment, retrieve the API key:

```bash
aws apigateway get-api-keys --include-values
```

## Monitoring

### View CloudWatch Dashboard
```bash
aws cloudwatch get-dashboard --dashboard-name MarketIntelligence-Operations
```

### View Logs
```bash
aws logs tail /aws/lambda/MarketIntel-CompetitorMonitorAgent --follow
```

### View X-Ray Traces
Navigate to AWS X-Ray console to view distributed traces.

## Cost Optimization

- DynamoDB uses on-demand billing mode
- S3 lifecycle policies move old data to Glacier after 90 days
- Lambda functions are right-sized for their workloads
- CloudWatch log retention set to 7 days
- API Gateway throttling prevents runaway costs

## Cleanup

### Quick cleanup (CDK only)
```bash
cdk destroy --all
```
Note: This leaves S3 buckets and DynamoDB tables (RETAIN policy).

### Full cleanup (all resources)
```bash
./cleanup.sh
```

This script will:
1. Destroy all CDK stacks
2. Empty and delete S3 buckets
3. Delete DynamoDB tables
4. Remove CloudWatch log groups

Options:
- `./cleanup.sh --force` - Skip confirmation prompts

## Troubleshooting

### CDK Bootstrap Issues
If you encounter bootstrap errors, ensure you have the latest CDK version:
```bash
npm install -g aws-cdk@latest
```

### Lambda Deployment Issues
Ensure Lambda function code exists in the correct directories:
- `../lambda/competitor_monitor/`
- `../lambda/trend_analyzer/`
- `../lambda/insight_generator/`
- `../lambda/report_generator/`
- `../lambda/api_handler/`
- `../lambda/data_retention/`

### Lambda Layer Issues
If Lambda functions fail with "No module" errors, rebuild the layer:
```bash
cd ../lambda
uv pip install -r requirements.txt --target layer/python --python-platform x86_64-manylinux2014 --python-version 3.11
cp -r shared layer/python/
cd ../infrastructure
cdk deploy MarketIntel-ComputeStack
```

### Permission Issues
Ensure your AWS credentials have sufficient permissions to create:
- IAM roles and policies
- Lambda functions
- DynamoDB tables
- S3 buckets
- API Gateway APIs
- Step Functions state machines
- CloudWatch resources

## Next Steps

After infrastructure deployment:

1. Implement Lambda function logic (see task 2+ in tasks.md)
2. Configure Secrets Manager with API credentials
3. Set up SES email identities
4. Test workflows manually via Step Functions console
5. Implement dashboard frontend
6. Set up CI/CD pipeline

## Support

For issues or questions, refer to:
- AWS CDK Documentation: https://docs.aws.amazon.com/cdk/
- Project requirements: `.kiro/specs/ai-market-research-platform/requirements.md`
- Project design: `.kiro/specs/ai-market-research-platform/design.md`
