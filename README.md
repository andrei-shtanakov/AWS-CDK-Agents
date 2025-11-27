# AI-Powered Market Intelligence Platform

Serverless AWS platform for automated competitor monitoring, trend analysis, and AI-powered market insights generation.

## Overview

This platform helps product managers stay informed about market changes by:
- Monitoring competitor websites and collecting product data
- Analyzing market trends using AWS Comprehend
- Generating AI-powered insights using AWS Bedrock
- Creating automated reports distributed via email
- Providing a real-time dashboard for data visualization

## Architecture

```
EventBridge Schedules
        |
Step Functions Workflows
        |
Lambda Functions (6 AI Agents)
        |
DynamoDB + S3 (Data Storage)
        |
API Gateway (REST API)
        |
React Dashboard
```

## Tech Stack

**Backend:**
- AWS Lambda (Python 3.11)
- AWS DynamoDB (NoSQL database)
- AWS S3 (Raw data storage)
- AWS Step Functions (Workflow orchestration)
- AWS Bedrock (LLM for insights)
- AWS Comprehend (NLP for trends)
- AWS SES (Email delivery)

**Frontend:**
- React 18 with TypeScript
- Material-UI
- Recharts for visualization
- Vite

**Infrastructure:**
- AWS CDK (Python)
- 5 CloudFormation stacks

## Quick Start

### Prerequisites

- Python 3.11+
- Node.js 18+
- AWS CLI configured
- AWS CDK CLI (`npm install -g aws-cdk`)

### 1. Deploy Infrastructure

```bash
cd infrastructure
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

cdk bootstrap
cdk deploy --all
```

### 2. Install Lambda Dependencies

```bash
cd lambda
uv pip install -r requirements.txt --target layer/python --python-platform x86_64-manylinux2014 --python-version 3.11
cp -r shared layer/python/
```

### 3. Run Dashboard (optional)

```bash
cd dashboard
npm install
npm run dev
```

## Project Structure

```
.
├── infrastructure/          # AWS CDK infrastructure
│   └── stacks/             # 5 CDK stacks
├── lambda/                 # Lambda functions
│   ├── competitor_monitor/ # Web scraping agent
│   ├── trend_analyzer/     # Trend analysis agent
│   ├── insight_generator/  # AI insights agent
│   ├── report_generator/   # Report creation agent
│   ├── api_handler/        # API Gateway handler
│   ├── data_retention/     # Data lifecycle management
│   ├── shared/             # Shared modules
│   ├── tests/              # Test suite (213 tests)
│   └── layer/              # Lambda Layer dependencies
├── dashboard/              # React frontend
│   └── src/
│       ├── pages/          # 7 dashboard pages
│       ├── components/     # Reusable components
│       └── services/       # API client
└── docs/                   # Architecture diagrams
```

## API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | /api/competitors | List all competitors |
| GET | /api/competitors/{id} | Get competitor details |
| GET | /api/trends | List market trends |
| GET | /api/insights | List AI insights |
| POST | /api/reports/generate | Generate custom report |
| GET | /api/metrics | System metrics |

API uses API Key authentication.

## Usage Examples

### Monitor Competitors

```bash
aws lambda invoke \
  --function-name MarketIntel-ComputeStack-CompetitorMonitorAgent \
  --payload '{
    "competitors": [{
      "competitor_id": "example",
      "name": "Example Corp",
      "website": "example.com",
      "urls": ["https://example.com/products"]
    }]
  }' response.json
```

### Analyze Trends

```bash
aws lambda invoke \
  --function-name MarketIntel-ComputeStack-TrendAnalyzerAgent \
  --payload '{
    "data_sources": [{"type": "ecommerce", "s3_key": "path/to/data.json"}],
    "keywords": ["keyword1", "keyword2"],
    "market_segment": "segment_name"
  }' response.json
```

## Testing

```bash
cd lambda
source ../.venv/bin/activate
python -m pytest tests/ -v
```

All 213 tests should pass.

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

## Documentation

- [Architecture Diagram](docs/ARCHITECTURE.md) - AWS services and data flows
- [Getting Started](GETTING_STARTED.md) - Quick start guide
- [Project Setup](PROJECT_SETUP.md) - Detailed setup instructions
- [Infrastructure](infrastructure/README.md) - CDK stacks documentation
- [Lambda Functions](lambda/README.md) - Agent implementation details
- [Dashboard](dashboard/README.md) - Frontend documentation
- [Secrets Setup](infrastructure/SECRETS_SETUP.md) - API keys configuration

## Cost Estimate

~200-400 EUR/month for production workload (serverless pay-per-use pricing).

## License

MIT
