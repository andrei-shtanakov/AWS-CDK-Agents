# Workflow Orchestration Documentation

## Overview

The AI Market Research Platform uses AWS Step Functions to orchestrate multi-agent workflows. This document describes the three main workflows and their scheduling.

## Workflows

### 1. Daily Competitor Monitoring Workflow

**Purpose**: Monitors competitor websites daily to collect product information, pricing, and announcements.

**Schedule**: Daily at 2:00 AM UTC

**Steps**:
1. Invoke Competitor Monitor Lambda function
2. On success: Complete workflow
3. On failure: Retry up to 3 times with exponential backoff (2s, 4s, 8s)
4. If all retries fail: Mark workflow as failed

**Timeout**: 30 minutes

**Error Handling**:
- Transient errors (TaskFailed, Timeout): Automatic retry with exponential backoff
- Permanent errors: Workflow fails and logs error details
- All errors are logged to CloudWatch with full execution context

**Input Payload**:
```json
{
  "workflow_type": "daily_monitoring",
  "execution_id": "<Step Functions execution ID>",
  "timestamp": "<Workflow start time>"
}
```

### 2. Weekly Trend Analysis Workflow

**Purpose**: Analyzes market trends from social media and e-commerce data, then generates AI-powered insights.

**Schedule**: Weekly on Mondays at 3:00 AM UTC

**Steps**:
1. Invoke Trend Analyzer Lambda function
   - Retry up to 3 times on failure (2s, 4s, 8s backoff)
2. Invoke Insight Generator Lambda function with trend data
   - Retry up to 3 times on failure (5s, 10s, 20s backoff)
3. Check if insights were generated successfully
4. On success: Complete workflow
5. On failure: Mark workflow as failed

**Timeout**: 45 minutes

**Error Handling**:
- Each step has independent retry logic
- Trend analysis failures are caught and logged separately
- Insight generation failures are caught and logged separately
- Workflow validates that insights were actually generated before succeeding

**Input Payload**:
```json
{
  "workflow_type": "weekly_analysis",
  "execution_id": "<Step Functions execution ID>",
  "timestamp": "<Workflow start time>"
}
```

### 3. Monthly Reporting Workflow

**Purpose**: Generates comprehensive monthly reports and distributes them via email.

**Schedule**: Monthly on the 1st at 4:00 AM UTC

**Steps**:
1. Invoke Report Generator Lambda function
   - Retry up to 3 times on failure (3s, 6s, 12s backoff)
2. Check if report was generated successfully (status == "success")
3. On success: Complete workflow
4. On failure: Mark workflow as failed

**Timeout**: 20 minutes

**Error Handling**:
- Automatic retry with exponential backoff for transient errors
- Validates report generation status before completing
- All errors are logged to CloudWatch with full execution context

**Input Payload**:
```json
{
  "workflow_type": "monthly_reporting",
  "report_type": "monthly",
  "execution_id": "<Step Functions execution ID>",
  "timestamp": "<Workflow start time>"
}
```

## Retry Configuration

All workflows use exponential backoff for retries:

| Workflow | Max Attempts | Initial Interval | Backoff Rate | Max Interval |
|----------|--------------|------------------|--------------|--------------|
| Daily Monitoring | 3 | 2 seconds | 2.0x | 8 seconds |
| Weekly Analysis (Trends) | 3 | 2 seconds | 2.0x | 8 seconds |
| Weekly Analysis (Insights) | 3 | 5 seconds | 2.0x | 20 seconds |
| Monthly Reporting | 3 | 3 seconds | 2.0x | 12 seconds |

## Logging and Monitoring

### CloudWatch Logs

All workflow executions are logged to CloudWatch Log Group: `/aws/stepfunctions/market-intelligence`

**Log Level**: ALL (includes execution data, state transitions, and errors)

**Retention**: 7 days

### AWS X-Ray Tracing

All workflows have X-Ray tracing enabled for distributed tracing and performance analysis.

### Metrics

Step Functions automatically emits the following CloudWatch metrics:
- `ExecutionTime`: Duration of workflow execution
- `ExecutionsFailed`: Number of failed executions
- `ExecutionsSucceeded`: Number of successful executions
- `ExecutionsTimedOut`: Number of timed-out executions

## EventBridge Schedules

### Daily Monitoring Schedule
- **Cron Expression**: `cron(0 2 * * ? *)`
- **Description**: Triggers daily competitor monitoring workflow
- **Status**: Enabled

### Weekly Analysis Schedule
- **Cron Expression**: `cron(0 3 ? * MON *)`
- **Description**: Triggers weekly trend analysis and insight generation workflow
- **Status**: Enabled

### Monthly Reporting Schedule
- **Cron Expression**: `cron(0 4 1 * ? *)`
- **Description**: Triggers monthly report generation and distribution workflow
- **Status**: Enabled

## Manual Execution

Workflows can be manually triggered via:

1. **AWS Console**: Navigate to Step Functions → Select workflow → Start execution
2. **AWS CLI**:
   ```bash
   aws stepfunctions start-execution \
     --state-machine-arn <workflow-arn> \
     --input '{"manual_trigger": true}'
   ```
3. **AWS SDK**: Use the `start_execution` API

## Error Recovery

### Automatic Recovery
- Transient errors are automatically retried with exponential backoff
- Each workflow has appropriate timeout values to prevent indefinite execution

### Manual Recovery
If a workflow fails after all retries:
1. Check CloudWatch Logs for error details
2. Investigate the root cause (Lambda errors, data issues, etc.)
3. Fix the underlying issue
4. Manually re-run the workflow if needed

## Best Practices

1. **Monitor Execution Metrics**: Set up CloudWatch alarms for failed executions
2. **Review Logs Regularly**: Check CloudWatch Logs for patterns in errors
3. **Test Changes**: Always test workflow changes in a non-production environment
4. **Update Timeouts**: Adjust timeout values if workflows consistently approach limits
5. **Optimize Retry Logic**: Fine-tune retry intervals based on actual failure patterns

## Architecture Diagram

```
┌─────────────────────────────────────────────────────────────────┐
│                    EventBridge Schedules                         │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐         │
│  │    Daily     │  │   Weekly     │  │   Monthly    │         │
│  │   2:00 AM    │  │  Mon 3:00 AM │  │  1st 4:00 AM │         │
│  └──────┬───────┘  └──────┬───────┘  └──────┬───────┘         │
└─────────┼──────────────────┼──────────────────┼─────────────────┘
          │                  │                  │
          ▼                  ▼                  ▼
┌─────────────────────────────────────────────────────────────────┐
│                   Step Functions Workflows                       │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐         │
│  │  Monitoring  │  │   Analysis   │  │  Reporting   │         │
│  │   Workflow   │  │   Workflow   │  │   Workflow   │         │
│  └──────┬───────┘  └──────┬───────┘  └──────┬───────┘         │
└─────────┼──────────────────┼──────────────────┼─────────────────┘
          │                  │                  │
          ▼                  ▼                  ▼
┌─────────────────────────────────────────────────────────────────┐
│                      Lambda Functions                            │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐         │
│  │ Competitor   │  │    Trend     │  │   Report     │         │
│  │   Monitor    │  │   Analyzer   │  │  Generator   │         │
│  └──────────────┘  │  + Insight   │  └──────────────┘         │
│                    │  Generator   │                            │
│                    └──────────────┘                            │
└─────────────────────────────────────────────────────────────────┘
          │                  │                  │
          ▼                  ▼                  ▼
┌─────────────────────────────────────────────────────────────────┐
│                      Data Storage                                │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐         │
│  │  DynamoDB    │  │      S3      │  │  CloudWatch  │         │
│  └──────────────┘  └──────────────┘  └──────────────┘         │
└─────────────────────────────────────────────────────────────────┘
```

## Requirements Validation

This implementation satisfies the following requirements:

- **Requirement 6.2**: Multi-step research workflows are coordinated using AWS Step Functions
- **Requirement 6.4**: Research tasks are scheduled using Amazon EventBridge with daily, weekly, and monthly cycles
- **Requirement 6.5**: System errors are logged to CloudWatch with proper error handling and retry logic

## Future Enhancements

1. **Parallel Execution**: Process multiple competitors in parallel within the daily workflow
2. **Dynamic Scheduling**: Adjust schedules based on data freshness requirements
3. **Circuit Breaker**: Implement circuit breaker pattern for external service calls
4. **Workflow Versioning**: Support multiple versions of workflows for A/B testing
5. **Cost Optimization**: Add logic to skip workflows if no new data is available
