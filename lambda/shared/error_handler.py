"""
Centralized error handling for all Lambda functions.

This module provides error classification, retry logic with exponential backoff,
circuit breaker pattern, and Dead Letter Queue integration.
"""

import time
import logging
import random
from typing import Any, Callable, Dict, Optional, Type
from enum import Enum
from datetime import datetime, timedelta
from functools import wraps
import boto3
from botocore.exceptions import ClientError

# Configure logging
logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)


class ErrorCategory(Enum):
    """Error categories for classification"""
    TRANSIENT = "transient"  # Retry with backoff
    PERMANENT = "permanent"  # Log and alert, no retry
    PARTIAL = "partial"      # Continue with available data


class TransientError(Exception):
    """Errors that should be retried (network, throttling, etc.)"""
    pass


class PermanentError(Exception):
    """Errors that should not be retried (auth, validation, etc.)"""
    pass


class PartialFailure(Exception):
    """Partial failures where some data is available"""
    def __init__(self, message: str, partial_data: Any = None):
        super().__init__(message)
        self.partial_data = partial_data


class CircuitBreakerOpen(Exception):
    """Circuit breaker is open, rejecting requests"""
    pass


class ErrorResponse:
    """Standardized error response"""
    def __init__(
        self,
        status: str,
        error: Optional[str] = None,
        data: Any = None,
        retry_after: Optional[int] = None
    ):
        self.status = status
        self.error = error
        self.data = data
        self.retry_after = retry_after
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary"""
        result = {"status": self.status}
        if self.error:
            result["error"] = self.error
        if self.data is not None:
            result["data"] = self.data
        if self.retry_after:
            result["retry_after"] = self.retry_after
        return result


class CircuitBreaker:
    """
    Circuit breaker pattern implementation for external service calls.
    
    States:
    - CLOSED: Normal operation, requests pass through
    - OPEN: Too many failures, reject requests immediately
    - HALF_OPEN: Testing if service recovered, allow one request
    """
    
    def __init__(
        self,
        failure_threshold: int = 5,
        timeout_seconds: int = 60,
        success_threshold: int = 2
    ):
        """
        Initialize circuit breaker.
        
        Args:
            failure_threshold: Number of failures before opening circuit
            timeout_seconds: Seconds to wait before attempting recovery
            success_threshold: Successes needed in half-open to close circuit
        """
        self.failure_threshold = failure_threshold
        self.timeout_seconds = timeout_seconds
        self.success_threshold = success_threshold
        
        self.failure_count = 0
        self.success_count = 0
        self.last_failure_time: Optional[datetime] = None
        self.state = "CLOSED"
    
    def call(self, func: Callable, *args, **kwargs) -> Any:
        """
        Execute function with circuit breaker protection.
        
        Args:
            func: Function to call
            *args: Positional arguments
            **kwargs: Keyword arguments
            
        Returns:
            Function result
            
        Raises:
            CircuitBreakerOpen: If circuit is open
        """
        if self.state == "OPEN":
            if self._should_attempt_reset():
                self.state = "HALF_OPEN"
                logger.info("Circuit breaker entering HALF_OPEN state")
            else:
                raise CircuitBreakerOpen(
                    f"Circuit breaker is OPEN. Retry after {self.timeout_seconds}s"
                )
        
        try:
            result = func(*args, **kwargs)
            self._on_success()
            return result
        except Exception as e:
            self._on_failure()
            raise
    
    def _should_attempt_reset(self) -> bool:
        """Check if enough time has passed to attempt reset"""
        if self.last_failure_time is None:
            return True
        
        elapsed = (datetime.now() - self.last_failure_time).total_seconds()
        return elapsed >= self.timeout_seconds
    
    def _on_success(self):
        """Handle successful call"""
        if self.state == "HALF_OPEN":
            self.success_count += 1
            if self.success_count >= self.success_threshold:
                self._close_circuit()
        else:
            self.failure_count = 0
    
    def _on_failure(self):
        """Handle failed call"""
        self.failure_count += 1
        self.last_failure_time = datetime.now()
        self.success_count = 0
        
        if self.failure_count >= self.failure_threshold:
            self._open_circuit()
    
    def _open_circuit(self):
        """Open the circuit"""
        self.state = "OPEN"
        logger.warning(
            f"Circuit breaker OPENED after {self.failure_count} failures"
        )
    
    def _close_circuit(self):
        """Close the circuit"""
        self.state = "CLOSED"
        self.failure_count = 0
        self.success_count = 0
        logger.info("Circuit breaker CLOSED - service recovered")


class RetryConfig:
    """Configuration for retry logic"""
    def __init__(
        self,
        max_retries: int = 3,
        initial_backoff: float = 1.0,
        backoff_multiplier: float = 2.0,
        max_backoff: float = 60.0,
        jitter: float = 0.2
    ):
        self.max_retries = max_retries
        self.initial_backoff = initial_backoff
        self.backoff_multiplier = backoff_multiplier
        self.max_backoff = max_backoff
        self.jitter = jitter


class AgentErrorHandler:
    """
    Centralized error handling for all agents.
    
    Provides error classification, retry logic, circuit breaker integration,
    and Dead Letter Queue support.
    """
    
    def __init__(
        self,
        dlq_url: Optional[str] = None,
        retry_config: Optional[RetryConfig] = None,
        circuit_breakers: Optional[Dict[str, CircuitBreaker]] = None
    ):
        """
        Initialize error handler.
        
        Args:
            dlq_url: SQS Dead Letter Queue URL
            retry_config: Retry configuration
            circuit_breakers: Dict of service name to CircuitBreaker
        """
        self.dlq_url = dlq_url
        self.retry_config = retry_config or RetryConfig()
        self.circuit_breakers = circuit_breakers or {}
        
        if dlq_url:
            self.sqs_client = boto3.client('sqs')
        else:
            self.sqs_client = None
        
        self.sns_client = boto3.client('sns')
    
    def classify_error(self, error: Exception) -> ErrorCategory:
        """
        Classify error into category.
        
        Args:
            error: Exception to classify
            
        Returns:
            ErrorCategory
        """
        # Transient errors
        if isinstance(error, TransientError):
            return ErrorCategory.TRANSIENT
        
        # Check for AWS throttling
        if isinstance(error, ClientError):
            error_code = error.response.get('Error', {}).get('Code', '')
            if error_code in [
                'ThrottlingException',
                'ProvisionedThroughputExceededException',
                'RequestLimitExceeded',
                'TooManyRequestsException',
                'ServiceUnavailable'
            ]:
                return ErrorCategory.TRANSIENT
            
            # 5xx errors are transient
            status_code = error.response.get('ResponseMetadata', {}).get('HTTPStatusCode', 0)
            if 500 <= status_code < 600:
                return ErrorCategory.TRANSIENT
            
            # 4xx errors (except 429) are permanent
            if 400 <= status_code < 500 and status_code != 429:
                return ErrorCategory.PERMANENT
        
        # Network-related errors
        if any(keyword in str(error).lower() for keyword in [
            'timeout', 'connection', 'network', 'unreachable'
        ]):
            return ErrorCategory.TRANSIENT
        
        # Partial failures
        if isinstance(error, PartialFailure):
            return ErrorCategory.PARTIAL
        
        # Permanent errors
        if isinstance(error, (PermanentError, ValueError, TypeError, KeyError)):
            return ErrorCategory.PERMANENT
        
        # Default to permanent for unknown errors
        return ErrorCategory.PERMANENT
    
    def handle_error(
        self,
        error: Exception,
        context: Dict[str, Any]
    ) -> ErrorResponse:
        """
        Handle error based on classification.
        
        Args:
            error: Exception that occurred
            context: Context information (agent name, input data, etc.)
            
        Returns:
            ErrorResponse
        """
        category = self.classify_error(error)
        
        logger.error(
            f"Error in {context.get('agent_name', 'unknown')}: {str(error)}",
            extra={
                'error_category': category.value,
                'context': context
            }
        )
        
        if category == ErrorCategory.TRANSIENT:
            # Transient errors will be retried by the retry decorator
            return ErrorResponse(
                status="failed",
                error=f"Transient error: {str(error)}",
                retry_after=self.retry_config.initial_backoff
            )
        
        elif category == ErrorCategory.PERMANENT:
            # Log and alert for permanent errors
            self._log_permanent_error(error, context)
            self._send_alert(error, context)
            
            # Send to DLQ if configured
            if self.dlq_url:
                self._send_to_dlq(error, context)
            
            return ErrorResponse(
                status="failed",
                error=str(error)
            )
        
        elif category == ErrorCategory.PARTIAL:
            # Log warning and return partial data
            self._log_warning(error, context)
            
            partial_data = getattr(error, 'partial_data', None)
            return ErrorResponse(
                status="partial_success",
                data=partial_data,
                error=f"Partial failure: {str(error)}"
            )
        
        return ErrorResponse(status="failed", error="Unknown error")
    
    def retry_with_backoff(
        self,
        func: Callable,
        *args,
        service_name: Optional[str] = None,
        **kwargs
    ) -> Any:
        """
        Execute function with exponential backoff retry logic.
        
        Args:
            func: Function to execute
            *args: Positional arguments
            service_name: Optional service name for circuit breaker
            **kwargs: Keyword arguments
            
        Returns:
            Function result
            
        Raises:
            Exception: If all retries exhausted
        """
        last_exception = None
        backoff = self.retry_config.initial_backoff
        
        # Get circuit breaker if service name provided
        circuit_breaker = None
        if service_name and service_name in self.circuit_breakers:
            circuit_breaker = self.circuit_breakers[service_name]
        
        for attempt in range(self.retry_config.max_retries + 1):
            try:
                # Use circuit breaker if available
                if circuit_breaker:
                    return circuit_breaker.call(func, *args, **kwargs)
                else:
                    return func(*args, **kwargs)
                
            except CircuitBreakerOpen as e:
                logger.warning(f"Circuit breaker open for {service_name}")
                raise
            
            except Exception as e:
                last_exception = e
                category = self.classify_error(e)
                
                # Don't retry permanent errors
                if category == ErrorCategory.PERMANENT:
                    raise
                
                # Don't retry on last attempt
                if attempt >= self.retry_config.max_retries:
                    break
                
                # Calculate backoff with jitter
                jitter_range = backoff * self.retry_config.jitter
                jitter = random.uniform(-jitter_range, jitter_range)
                sleep_time = min(backoff + jitter, self.retry_config.max_backoff)
                
                logger.info(
                    f"Retry attempt {attempt + 1}/{self.retry_config.max_retries} "
                    f"after {sleep_time:.2f}s for {func.__name__}"
                )
                
                time.sleep(sleep_time)
                backoff *= self.retry_config.backoff_multiplier
        
        # All retries exhausted
        logger.error(f"All retries exhausted for {func.__name__}")
        raise last_exception
    
    def _log_permanent_error(self, error: Exception, context: Dict[str, Any]):
        """Log permanent error with full context"""
        logger.error(
            f"PERMANENT ERROR in {context.get('agent_name', 'unknown')}",
            extra={
                'error_type': type(error).__name__,
                'error_message': str(error),
                'context': context,
                'timestamp': datetime.now().isoformat()
            },
            exc_info=True
        )
    
    def _log_warning(self, error: Exception, context: Dict[str, Any]):
        """Log warning for partial failures"""
        logger.warning(
            f"PARTIAL FAILURE in {context.get('agent_name', 'unknown')}: {str(error)}",
            extra={'context': context}
        )
    
    def _send_alert(self, error: Exception, context: Dict[str, Any]):
        """Send alert via SNS"""
        try:
            # Get SNS topic ARN from environment or context
            topic_arn = context.get('alert_topic_arn')
            if not topic_arn:
                logger.warning("No alert topic ARN configured")
                return
            
            message = {
                'agent': context.get('agent_name', 'unknown'),
                'error_type': type(error).__name__,
                'error_message': str(error),
                'timestamp': datetime.now().isoformat(),
                'context': context
            }
            
            self.sns_client.publish(
                TopicArn=topic_arn,
                Subject=f"Market Intelligence Alert: {context.get('agent_name')} Error",
                Message=str(message)
            )
            
            logger.info(f"Alert sent to SNS topic: {topic_arn}")
            
        except Exception as e:
            logger.error(f"Failed to send alert: {str(e)}")
    
    def _send_to_dlq(self, error: Exception, context: Dict[str, Any]):
        """Send failed message to Dead Letter Queue"""
        if not self.sqs_client or not self.dlq_url:
            return
        
        try:
            message_body = {
                'error_type': type(error).__name__,
                'error_message': str(error),
                'context': context,
                'timestamp': datetime.now().isoformat()
            }
            
            self.sqs_client.send_message(
                QueueUrl=self.dlq_url,
                MessageBody=str(message_body)
            )
            
            logger.info(f"Message sent to DLQ: {self.dlq_url}")
            
        except Exception as e:
            logger.error(f"Failed to send to DLQ: {str(e)}")


def with_error_handling(
    agent_name: str,
    error_handler: Optional[AgentErrorHandler] = None
):
    """
    Decorator for Lambda handlers to add error handling.
    
    Args:
        agent_name: Name of the agent for logging
        error_handler: Optional custom error handler
        
    Returns:
        Decorated function
    """
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        def wrapper(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
            handler = error_handler or AgentErrorHandler()
            
            try:
                result = func(event, context)
                return {
                    'statusCode': 200,
                    'body': result
                }
            
            except Exception as e:
                error_context = {
                    'agent_name': agent_name,
                    'event': event,
                    'request_id': getattr(context, 'aws_request_id', None)
                }
                
                error_response = handler.handle_error(e, error_context)
                
                return {
                    'statusCode': 500 if error_response.status == 'failed' else 206,
                    'body': error_response.to_dict()
                }
        
        return wrapper
    return decorator


def with_retry(
    max_retries: int = 3,
    service_name: Optional[str] = None,
    error_handler: Optional[AgentErrorHandler] = None
):
    """
    Decorator to add retry logic to functions.
    
    Args:
        max_retries: Maximum number of retries
        service_name: Service name for circuit breaker
        error_handler: Optional custom error handler
        
    Returns:
        Decorated function
    """
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        def wrapper(*args, **kwargs) -> Any:
            handler = error_handler or AgentErrorHandler(
                retry_config=RetryConfig(max_retries=max_retries)
            )
            
            return handler.retry_with_backoff(
                func,
                *args,
                service_name=service_name,
                **kwargs
            )
        
        return wrapper
    return decorator
