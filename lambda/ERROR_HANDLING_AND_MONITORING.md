# Error Handling and Monitoring Guide

This guide explains how to use the centralized error handling, metrics, and tracing features in the Market Intelligence Platform.

## Overview

The platform provides three integrated monitoring components:

1. **Error Handler** - Centralized error handling with retry logic, circuit breaker, and DLQ
2. **Metrics Emitter** - Custom CloudWatch metrics for agent performance
3. **X-Ray Tracer** - Distributed tracing for detailed performance analysis

## Quick Start

### Basic Lambda Handler with Monitoring

```python
from shared.monitoring_integration import MonitoredLambdaHandler
import os

# Initialize monitored handler
monitor = MonitoredLambdaHandler(
    agent_name='CompetitorMonitor',
    dlq_url=os.environ.get('DLQ_URL'),
    alert_topic_arn=os.environ.get('ALERT_TOPIC_ARN')
)

@monitor
def handler(event, context, monitor_instance):
    """
    Lambda handler with integrated monitoring.
    
    The monitor_instance provides:
    - error_handler: For retry logic and error classification
    - metrics: For emitting custom metrics
    - tracer: For X-Ray tracing
    """
    tracer = monitor_instance.tracer
    metrics = monitor_instance.metrics
    
    # Your handler logic here
    with tracer.trace_subsegment('ProcessData'):
        result = process_data(event)
    
    metrics.emit_custom_metric('ItemsProcessed', len(result))
    
    return result
```

## Error Handling

### Error Classification

Errors are automatically classified into three categories:

1. **Transient Errors** - Retried with exponential backoff
   - Network timeouts
   - Rate limiting (429)
   - Service unavailable (503)
   - DynamoDB throttling

2. **Permanent Errors** - Logged and alerted, no retry
   - Authentication failures (401, 403)
   - Not found (404)
   - Validation errors

3. **Partial Failures** - Continue with available data
   - Some competitors unreachable
   - Incomplete data extraction

### Retry Logic

Use the `@with_retry` decorator for automatic retries:

```python
from shared.error_handler import with_retry

@with_retry(max_retries=3, service_name='external_api')
def scrape_competitor(url):
    # This function will be retried up to 3 times
    # with exponential backoff if it fails
    return scrape_data(url)
```

### Circuit Breaker

Protect external services with circuit breaker:

```python
from shared.error_handler import CircuitBreaker

# Create circuit breaker
breaker = CircuitBreaker(
    failure_threshold=5,      # Open after 5 failures
    timeout_seconds=60,       # Wait 60s before retry
    success_threshold=2       # Close after 2 successes
)

# Use circuit breaker
try:
    result = breaker.call(external_api_call, arg1, arg2)
except CircuitBreakerOpen:
    # Handle circuit open scenario
    return fallback_response()
```

### Custom Error Types

Define custom errors for your use case:

```python
from shared.error_handler import TransientError, PermanentError, PartialFailure

# Transient error - will be retried
raise TransientError("Rate limit exceeded, retry later")

# Permanent error - will not be retried
raise PermanentError("Invalid API key")

# Partial failure - returns partial data
raise PartialFailure(
    "Some competitors failed",
    partial_data={'successful': ['lego'], 'failed': ['playmobil']}
)
```

## Metrics

### Emitting Custom Metrics

```python
from shared.metrics import MetricsEmitter

metrics = MetricsEmitter(namespace='MarketIntelligence')

# Emit success metric
metrics.emit_success(
    agent_name='CompetitorMonitor',
    execution_time=12.5  # seconds
)

# Emit failure metric
metrics.emit_failure(
    agent_name='CompetitorMonitor',
    error_type='NetworkTimeout',
    execution_time=30.0
)

# Emit custom business metric
metrics.emit_custom_metric(
    metric_name='ProductsScraped',
    value=150,
    dimensions={'competitor_id': 'lego'}
)

# Emit data freshness metric
metrics.emit_data_freshness(
    data_type='competitors',
    age_hours=2.5
)

# Emit API latency metric
metrics.emit_api_latency(
    endpoint='/api/competitors',
    latency_ms=125.5,
    status_code=200
)

# Always flush at the end
metrics.flush()
```

### Using the Metrics Decorator

```python
from shared.metrics import with_metrics

@with_metrics(agent_name='TrendAnalyzer')
def handler(event, context):
    # Metrics are automatically emitted for:
    # - Execution time
    # - Success/failure
    # - Error types
    return process_trends(event)
```

### Structured Logging

```python
from shared.metrics import StructuredLogger

logger = StructuredLogger(
    agent_name='InsightGenerator',
    request_id=context.aws_request_id
)

# Log with structured context
logger.info("Processing started", competitor_count=10, trend_count=25)

logger.warning("Slow response detected", latency_ms=5000)

logger.error("Failed to generate insight", error_type='LLMTimeout')

# Log execution lifecycle
logger.log_execution_start(event)
logger.log_execution_end(
    status='success',
    duration=15.2,
    result_summary={'insights_generated': 5}
)
```

## X-Ray Tracing

### Adding Custom Subsegments

```python
from shared.tracing import TracingHelper

tracer = TracingHelper()

# Trace web scraping
with tracer.trace_web_scraping(
    url='https://lego.com/products',
    competitor_id='lego'
):
    html = scrape_page(url)
    products = extract_products(html)

# Trace LLM calls
with tracer.trace_llm_call(
    model_id='anthropic.claude-3-sonnet',
    prompt_tokens=1500
):
    response = bedrock_client.invoke_model(...)

# Trace database operations
with tracer.trace_database_operation(
    operation='put',
    table_name='competitors-table',
    item_count=1
):
    storage.save_competitor_data(data)

# Trace S3 operations
with tracer.trace_s3_operation(
    operation='put',
    bucket='market-intel-data',
    key='competitors/lego/2025-11-26.json'
):
    s3_client.put_object(...)

# Trace external API calls
with tracer.trace_external_api(
    service='Comprehend',
    endpoint='DetectSentiment'
):
    sentiment = comprehend.detect_sentiment(...)
```

### Adding Annotations and Metadata

```python
# Annotations are indexed and searchable
tracer.add_annotation('competitor_id', 'lego')
tracer.add_annotation('product_count', 150)

# Metadata is not indexed but provides context
tracer.add_metadata('scraping_config', {
    'timeout': 30,
    'retry_count': 3
})
```

### Function Tracing Decorator

```python
from shared.tracing import trace_function

@trace_function(name='ExtractProducts')
def extract_products(html):
    # This function will be traced as a subsegment
    return parse_html(html)
```

## CloudWatch Alarms

The following alarms are automatically configured:

### Lambda Function Alarms
- **Agent Failure Rate**: Triggers when 3+ failures occur in 5 minutes
- **High Failure Rate**: Triggers when 5+ failures occur in 10 minutes

### API Alarms
- **API Error Rate**: Triggers when 10+ server errors in 5 minutes
- **API Latency**: Triggers when p95 latency > 500ms

### Data Freshness Alarms
- **Stale Data**: Triggers when data is older than 36 hours

### Infrastructure Alarms
- **DLQ Messages**: Triggers when 10+ messages in DLQ
- **Workflow Failures**: Triggers on Step Functions failures

### Cost Alarms
- **Budget Alert**: Triggers at 80% of monthly budget ($500)
- **Budget Forecast**: Triggers if forecasted to exceed budget

## Dead Letter Queue

Failed Lambda executions are automatically sent to the DLQ:

- **Retention**: 14 days
- **Alert Threshold**: 10 messages
- **Review Process**: Daily manual check

Access DLQ messages:
```bash
aws sqs receive-message \
  --queue-url <DLQ_URL> \
  --max-number-of-messages 10
```

## Best Practices

### 1. Always Flush Metrics
```python
metrics = MetricsEmitter()
try:
    # Your code
    metrics.emit_success(...)
finally:
    metrics.flush()  # Ensure metrics are sent
```

### 2. Use Appropriate Error Types
```python
# Network issues - use TransientError
if response.status_code == 503:
    raise TransientError("Service unavailable")

# Validation issues - use PermanentError
if not validate_input(data):
    raise PermanentError("Invalid input data")
```

### 3. Add Context to Traces
```python
with tracer.trace_subsegment('ProcessCompetitor') as subsegment:
    subsegment.put_annotation('competitor_id', competitor_id)
    subsegment.put_metadata('config', scraping_config)
    # Processing code
```

### 4. Emit Business Metrics
```python
# Track important business events
metrics.emit_custom_metric(
    'NewCompetitorDetected',
    value=1,
    dimensions={'competitor_id': 'new_competitor'}
)
```

### 5. Use Structured Logging
```python
# Instead of: logger.info(f"Processed {count} items")
# Use:
logger.info("Items processed", item_count=count, duration_ms=duration)
```

## Monitoring Dashboard

Access the CloudWatch dashboard:
1. Go to CloudWatch Console
2. Select "Dashboards"
3. Open "MarketIntelligence-Operations"

The dashboard shows:
- Lambda invocations and errors
- Agent success rates
- Execution times
- API metrics
- DLQ message count

## X-Ray Console

View distributed traces:
1. Go to X-Ray Console
2. Select "Service Map" to see service dependencies
3. Select "Traces" to view individual requests
4. Filter by annotations (e.g., `agent_name = "CompetitorMonitor"`)

## Troubleshooting

### High Error Rate
1. Check CloudWatch Logs for error details
2. Review X-Ray traces for failed requests
3. Check DLQ for failed messages
4. Verify external service availability

### High Latency
1. Review X-Ray traces to identify slow subsegments
2. Check for database throttling
3. Review external API response times
4. Consider increasing Lambda memory

### Missing Metrics
1. Verify metrics are being flushed
2. Check CloudWatch Logs for metric emission errors
3. Verify IAM permissions for CloudWatch PutMetricData

### Circuit Breaker Open
1. Check external service health
2. Review error logs for failure patterns
3. Wait for timeout period before retry
4. Consider adjusting failure threshold

## Configuration

### Environment Variables

All Lambda functions should have:
```
DLQ_URL=<SQS Queue URL>
ALERT_TOPIC_ARN=<SNS Topic ARN>
```

### X-Ray Sampling Rules

Configure sampling in X-Ray console:
- Default: 5% of requests
- Errors: 100% of requests
- LLM calls: 100% for cost tracking

### Retry Configuration

Adjust retry settings:
```python
retry_config = RetryConfig(
    max_retries=3,           # Maximum retry attempts
    initial_backoff=1.0,     # Initial backoff in seconds
    backoff_multiplier=2.0,  # Backoff multiplier
    max_backoff=60.0,        # Maximum backoff in seconds
    jitter=0.2               # Jitter percentage (±20%)
)
```

## Support

For issues or questions:
1. Check CloudWatch Logs
2. Review X-Ray traces
3. Check DLQ messages
4. Contact operations team
