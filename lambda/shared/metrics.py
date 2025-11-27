"""
CloudWatch metrics and logging utilities.

This module provides helpers for emitting custom metrics and structured logging
for all Lambda functions.
"""

import logging
import json
import time
from typing import Dict, Any, Optional, List
from datetime import datetime
from functools import wraps
import boto3
from botocore.exceptions import ClientError

# Configure logging
logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)


class MetricsEmitter:
    """
    Helper class for emitting custom CloudWatch metrics.
    
    Provides methods to emit metrics for agent success rates, execution times,
    and custom business metrics.
    """
    
    def __init__(self, namespace: str = "MarketIntelligence"):
        """
        Initialize metrics emitter.
        
        Args:
            namespace: CloudWatch metrics namespace
        """
        self.namespace = namespace
        self.cloudwatch = boto3.client('cloudwatch')
        self._metric_buffer: List[Dict[str, Any]] = []
        self._buffer_size = 20  # Batch size for metric publishing
    
    def emit_metric(
        self,
        metric_name: str,
        value: float,
        unit: str = 'None',
        dimensions: Optional[Dict[str, str]] = None,
        timestamp: Optional[datetime] = None
    ):
        """
        Emit a single metric to CloudWatch.
        
        Args:
            metric_name: Name of the metric
            value: Metric value
            unit: Metric unit (Count, Seconds, Percent, etc.)
            dimensions: Optional dimensions for the metric
            timestamp: Optional timestamp (defaults to now)
        """
        metric_data = {
            'MetricName': metric_name,
            'Value': value,
            'Unit': unit,
            'Timestamp': timestamp or datetime.now()
        }
        
        if dimensions:
            metric_data['Dimensions'] = [
                {'Name': k, 'Value': v} for k, v in dimensions.items()
            ]
        
        self._metric_buffer.append(metric_data)
        
        # Flush buffer if it reaches the batch size
        if len(self._metric_buffer) >= self._buffer_size:
            self.flush()
    
    def emit_success(
        self,
        agent_name: str,
        execution_time: Optional[float] = None
    ):
        """
        Emit success metric for an agent.
        
        Args:
            agent_name: Name of the agent
            execution_time: Optional execution time in seconds
        """
        dimensions = {'AgentName': agent_name}
        
        self.emit_metric(
            metric_name='AgentSuccess',
            value=1,
            unit='Count',
            dimensions=dimensions
        )
        
        if execution_time is not None:
            self.emit_metric(
                metric_name='AgentExecutionTime',
                value=execution_time,
                unit='Seconds',
                dimensions=dimensions
            )
    
    def emit_failure(
        self,
        agent_name: str,
        error_type: str,
        execution_time: Optional[float] = None
    ):
        """
        Emit failure metric for an agent.
        
        Args:
            agent_name: Name of the agent
            error_type: Type of error that occurred
            execution_time: Optional execution time in seconds
        """
        dimensions = {
            'AgentName': agent_name,
            'ErrorType': error_type
        }
        
        self.emit_metric(
            metric_name='AgentFailure',
            value=1,
            unit='Count',
            dimensions=dimensions
        )
        
        if execution_time is not None:
            self.emit_metric(
                metric_name='AgentExecutionTime',
                value=execution_time,
                unit='Seconds',
                dimensions={'AgentName': agent_name}
            )
    
    def emit_data_freshness(
        self,
        data_type: str,
        age_hours: float
    ):
        """
        Emit data freshness metric.
        
        Args:
            data_type: Type of data (competitors, trends, insights)
            age_hours: Age of data in hours
        """
        self.emit_metric(
            metric_name='DataFreshness',
            value=age_hours,
            unit='None',
            dimensions={'DataType': data_type}
        )
    
    def emit_api_latency(
        self,
        endpoint: str,
        latency_ms: float,
        status_code: int
    ):
        """
        Emit API latency metric.
        
        Args:
            endpoint: API endpoint path
            latency_ms: Latency in milliseconds
            status_code: HTTP status code
        """
        dimensions = {
            'Endpoint': endpoint,
            'StatusCode': str(status_code)
        }
        
        self.emit_metric(
            metric_name='ApiLatency',
            value=latency_ms,
            unit='Milliseconds',
            dimensions=dimensions
        )
    
    def emit_custom_metric(
        self,
        metric_name: str,
        value: float,
        dimensions: Optional[Dict[str, str]] = None
    ):
        """
        Emit a custom business metric.
        
        Args:
            metric_name: Name of the metric
            value: Metric value
            dimensions: Optional dimensions
        """
        self.emit_metric(
            metric_name=metric_name,
            value=value,
            unit='Count',
            dimensions=dimensions
        )
    
    def flush(self):
        """Flush buffered metrics to CloudWatch"""
        if not self._metric_buffer:
            return
        
        try:
            self.cloudwatch.put_metric_data(
                Namespace=self.namespace,
                MetricData=self._metric_buffer
            )
            
            logger.info(f"Flushed {len(self._metric_buffer)} metrics to CloudWatch")
            self._metric_buffer = []
            
        except ClientError as e:
            logger.error(f"Failed to emit metrics: {e.response['Error']['Message']}")
    
    def __del__(self):
        """Ensure metrics are flushed on cleanup"""
        self.flush()


class StructuredLogger:
    """
    Structured logging helper for Lambda functions.
    
    Provides methods for logging with consistent structure and context.
    """
    
    def __init__(self, agent_name: str, request_id: Optional[str] = None):
        """
        Initialize structured logger.
        
        Args:
            agent_name: Name of the agent
            request_id: Optional AWS request ID
        """
        self.agent_name = agent_name
        self.request_id = request_id
        self.logger = logging.getLogger(agent_name)
        self.logger.setLevel(logging.INFO)
    
    def _log(
        self,
        level: str,
        message: str,
        extra: Optional[Dict[str, Any]] = None
    ):
        """
        Internal logging method with structured context.
        
        Args:
            level: Log level (INFO, WARNING, ERROR)
            message: Log message
            extra: Additional context
        """
        log_data = {
            'agent': self.agent_name,
            'timestamp': datetime.now().isoformat(),
            'message': message
        }
        
        if self.request_id:
            log_data['request_id'] = self.request_id
        
        if extra:
            log_data.update(extra)
        
        log_message = json.dumps(log_data)
        
        if level == 'INFO':
            self.logger.info(log_message)
        elif level == 'WARNING':
            self.logger.warning(log_message)
        elif level == 'ERROR':
            self.logger.error(log_message)
    
    def info(self, message: str, **kwargs):
        """Log info message"""
        self._log('INFO', message, kwargs)
    
    def warning(self, message: str, **kwargs):
        """Log warning message"""
        self._log('WARNING', message, kwargs)
    
    def error(self, message: str, **kwargs):
        """Log error message"""
        self._log('ERROR', message, kwargs)
    
    def log_execution_start(self, event: Dict[str, Any]):
        """Log execution start"""
        self.info(
            "Agent execution started",
            event_type=event.get('type', 'unknown'),
            event_size=len(str(event))
        )
    
    def log_execution_end(
        self,
        status: str,
        duration: float,
        result_summary: Optional[Dict[str, Any]] = None
    ):
        """
        Log execution end.
        
        Args:
            status: Execution status (success, failure, partial)
            duration: Execution duration in seconds
            result_summary: Optional summary of results
        """
        log_data = {
            'status': status,
            'duration_seconds': duration
        }
        
        if result_summary:
            log_data['result'] = result_summary
        
        self.info("Agent execution completed", **log_data)
    
    def log_error(
        self,
        error: Exception,
        context: Optional[Dict[str, Any]] = None
    ):
        """
        Log error with context.
        
        Args:
            error: Exception that occurred
            context: Additional context
        """
        error_data = {
            'error_type': type(error).__name__,
            'error_message': str(error)
        }
        
        if context:
            error_data['context'] = context
        
        self.error("Agent execution failed", **error_data)


def with_metrics(agent_name: str):
    """
    Decorator to automatically emit metrics for Lambda handlers.
    
    Args:
        agent_name: Name of the agent
        
    Returns:
        Decorated function
    """
    def decorator(func):
        @wraps(func)
        def wrapper(event: Dict[str, Any], context: Any) -> Any:
            metrics = MetricsEmitter()
            logger = StructuredLogger(
                agent_name=agent_name,
                request_id=getattr(context, 'aws_request_id', None)
            )
            
            start_time = time.time()
            logger.log_execution_start(event)
            
            try:
                result = func(event, context)
                execution_time = time.time() - start_time
                
                # Emit success metrics
                metrics.emit_success(agent_name, execution_time)
                
                # Log completion
                logger.log_execution_end(
                    status='success',
                    duration=execution_time,
                    result_summary=result if isinstance(result, dict) else None
                )
                
                # Flush metrics
                metrics.flush()
                
                return result
                
            except Exception as e:
                execution_time = time.time() - start_time
                
                # Emit failure metrics
                metrics.emit_failure(
                    agent_name=agent_name,
                    error_type=type(e).__name__,
                    execution_time=execution_time
                )
                
                # Log error
                logger.log_error(e, {'event': event})
                
                # Flush metrics
                metrics.flush()
                
                raise
        
        return wrapper
    return decorator


def log_agent_execution(
    agent_name: str,
    status: str,
    duration: float,
    result_summary: Optional[Dict[str, Any]] = None,
    error: Optional[Exception] = None
):
    """
    Log agent execution with structured format.
    
    Args:
        agent_name: Name of the agent
        status: Execution status
        duration: Execution duration in seconds
        result_summary: Optional result summary
        error: Optional error if failed
    """
    log_data = {
        'agent': agent_name,
        'status': status,
        'duration_seconds': duration,
        'timestamp': datetime.now().isoformat()
    }
    
    if result_summary:
        log_data['result'] = result_summary
    
    if error:
        log_data['error'] = {
            'type': type(error).__name__,
            'message': str(error)
        }
    
    logger.info(json.dumps(log_data))


def calculate_success_rate(
    agent_name: str,
    time_window_minutes: int = 60
) -> float:
    """
    Calculate agent success rate from CloudWatch metrics.
    
    Args:
        agent_name: Name of the agent
        time_window_minutes: Time window for calculation
        
    Returns:
        Success rate as percentage (0-100)
    """
    try:
        cloudwatch = boto3.client('cloudwatch')
        end_time = datetime.now()
        start_time = end_time - timedelta(minutes=time_window_minutes)
        
        # Get success count
        success_response = cloudwatch.get_metric_statistics(
            Namespace='MarketIntelligence',
            MetricName='AgentSuccess',
            Dimensions=[{'Name': 'AgentName', 'Value': agent_name}],
            StartTime=start_time,
            EndTime=end_time,
            Period=time_window_minutes * 60,
            Statistics=['Sum']
        )
        
        # Get failure count
        failure_response = cloudwatch.get_metric_statistics(
            Namespace='MarketIntelligence',
            MetricName='AgentFailure',
            Dimensions=[{'Name': 'AgentName', 'Value': agent_name}],
            StartTime=start_time,
            EndTime=end_time,
            Period=time_window_minutes * 60,
            Statistics=['Sum']
        )
        
        success_count = 0
        if success_response['Datapoints']:
            success_count = success_response['Datapoints'][0]['Sum']
        
        failure_count = 0
        if failure_response['Datapoints']:
            failure_count = failure_response['Datapoints'][0]['Sum']
        
        total = success_count + failure_count
        if total == 0:
            return 100.0  # No executions, assume healthy
        
        return (success_count / total) * 100
        
    except Exception as e:
        logger.error(f"Failed to calculate success rate: {str(e)}")
        return 0.0
