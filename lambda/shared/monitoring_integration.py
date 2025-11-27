"""
Integration example for error handling, metrics, and tracing.

This module demonstrates how to integrate all monitoring components
into Lambda functions.
"""

import os
import time
from typing import Any, Dict, Callable, Optional
from functools import wraps

from .error_handler import (
    AgentErrorHandler,
    RetryConfig,
    CircuitBreaker,
    with_error_handling,
    with_retry
)
from .metrics import MetricsEmitter, StructuredLogger, with_metrics
from .tracing import TracingHelper, trace_function


class MonitoredLambdaHandler:
    """
    Wrapper class that integrates error handling, metrics, and tracing
    for Lambda functions.
    """
    
    def __init__(
        self,
        agent_name: str,
        dlq_url: Optional[str] = None,
        alert_topic_arn: Optional[str] = None
    ):
        """
        Initialize monitored handler.
        
        Args:
            agent_name: Name of the agent
            dlq_url: Dead Letter Queue URL
            alert_topic_arn: SNS topic ARN for alerts
        """
        self.agent_name = agent_name
        self.alert_topic_arn = alert_topic_arn
        
        # Initialize components
        self.error_handler = AgentErrorHandler(
            dlq_url=dlq_url,
            retry_config=RetryConfig(
                max_retries=3,
                initial_backoff=1.0,
                backoff_multiplier=2.0,
                max_backoff=60.0,
                jitter=0.2
            ),
            circuit_breakers={
                'external_api': CircuitBreaker(
                    failure_threshold=5,
                    timeout_seconds=60,
                    success_threshold=2
                )
            }
        )
        
        self.metrics = MetricsEmitter()
        self.tracer = TracingHelper()
    
    def __call__(self, func: Callable) -> Callable:
        """
        Decorator to wrap Lambda handler with monitoring.
        
        Args:
            func: Lambda handler function
            
        Returns:
            Wrapped function
        """
        @wraps(func)
        def wrapper(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
            # Initialize logger with request ID
            logger = StructuredLogger(
                agent_name=self.agent_name,
                request_id=getattr(context, 'aws_request_id', None)
            )
            
            # Add tracing annotations
            self.tracer.add_annotation('agent_name', self.agent_name)
            self.tracer.add_annotation('event_type', event.get('type', 'unknown'))
            
            # Log execution start
            logger.log_execution_start(event)
            start_time = time.time()
            
            try:
                # Execute the handler
                result = func(event, context, self)
                
                # Calculate execution time
                execution_time = time.time() - start_time
                
                # Emit success metrics
                self.metrics.emit_success(self.agent_name, execution_time)
                
                # Log completion
                logger.log_execution_end(
                    status='success',
                    duration=execution_time,
                    result_summary=result if isinstance(result, dict) else None
                )
                
                # Flush metrics
                self.metrics.flush()
                
                return {
                    'statusCode': 200,
                    'body': result
                }
            
            except Exception as e:
                # Calculate execution time
                execution_time = time.time() - start_time
                
                # Handle error
                error_context = {
                    'agent_name': self.agent_name,
                    'event': event,
                    'request_id': getattr(context, 'aws_request_id', None),
                    'alert_topic_arn': self.alert_topic_arn
                }
                
                error_response = self.error_handler.handle_error(e, error_context)
                
                # Emit failure metrics
                self.metrics.emit_failure(
                    agent_name=self.agent_name,
                    error_type=type(e).__name__,
                    execution_time=execution_time
                )
                
                # Capture exception in trace
                self.tracer.capture_exception(e)
                
                # Log error
                logger.log_error(e, error_context)
                
                # Flush metrics
                self.metrics.flush()
                
                return {
                    'statusCode': 500 if error_response.status == 'failed' else 206,
                    'body': error_response.to_dict()
                }
        
        return wrapper


# Example usage in Lambda handler:
"""
from shared.monitoring_integration import MonitoredLambdaHandler
from shared.tracing import TracingHelper
from shared.error_handler import with_retry

# Initialize monitored handler
monitor = MonitoredLambdaHandler(
    agent_name='CompetitorMonitor',
    dlq_url=os.environ.get('DLQ_URL'),
    alert_topic_arn=os.environ.get('ALERT_TOPIC_ARN')
)

@monitor
def handler(event, context, monitor_instance):
    '''
    Lambda handler with integrated monitoring.
    
    Args:
        event: Lambda event
        context: Lambda context
        monitor_instance: MonitoredLambdaHandler instance with error_handler, metrics, tracer
    '''
    tracer = monitor_instance.tracer
    error_handler = monitor_instance.error_handler
    metrics = monitor_instance.metrics
    
    # Trace web scraping
    with tracer.trace_web_scraping(url='https://example.com', competitor_id='lego'):
        # Scraping code with retry
        @with_retry(max_retries=3, service_name='external_api')
        def scrape_competitor():
            # Actual scraping logic
            return scrape_data()
        
        data = scrape_competitor()
    
    # Trace database operation
    with tracer.trace_database_operation('put', 'competitors-table', item_count=1):
        # Save to DynamoDB
        storage.save_competitor_data(data)
    
    # Emit custom metric
    metrics.emit_custom_metric(
        metric_name='ProductsScraped',
        value=len(data.products),
        dimensions={'competitor_id': 'lego'}
    )
    
    return {
        'competitor_id': 'lego',
        'products_count': len(data.products),
        'status': 'success'
    }
"""


def create_monitored_handler(
    agent_name: str,
    handler_func: Callable
) -> Callable:
    """
    Factory function to create a monitored Lambda handler.
    
    Args:
        agent_name: Name of the agent
        handler_func: Handler function to wrap
        
    Returns:
        Monitored handler function
    """
    dlq_url = os.environ.get('DLQ_URL')
    alert_topic_arn = os.environ.get('ALERT_TOPIC_ARN')
    
    monitor = MonitoredLambdaHandler(
        agent_name=agent_name,
        dlq_url=dlq_url,
        alert_topic_arn=alert_topic_arn
    )
    
    return monitor(handler_func)
