"""
AWS X-Ray tracing utilities.

This module provides helpers for adding custom segments and subsegments
to Lambda function traces for detailed distributed tracing.
"""

import logging
from typing import Any, Callable, Dict, Optional
from functools import wraps
from contextlib import contextmanager
from aws_xray_sdk.core import xray_recorder
from aws_xray_sdk.core.context import Context

# Configure logging
logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)


class TracingHelper:
    """
    Helper class for AWS X-Ray tracing.
    
    Provides methods to add custom segments and annotations for
    detailed distributed tracing.
    """
    
    def __init__(self, service_name: str = "MarketIntelligence"):
        """
        Initialize tracing helper.
        
        Args:
            service_name: Name of the service for tracing
        """
        self.service_name = service_name
        self.recorder = xray_recorder
    
    @contextmanager
    def trace_subsegment(
        self,
        name: str,
        metadata: Optional[Dict[str, Any]] = None,
        annotations: Optional[Dict[str, Any]] = None
    ):
        """
        Context manager for creating a traced subsegment.
        
        Args:
            name: Name of the subsegment
            metadata: Optional metadata to attach
            annotations: Optional annotations (indexed for search)
            
        Yields:
            Subsegment object
        """
        try:
            subsegment = self.recorder.begin_subsegment(name)
            
            # Add annotations (indexed, searchable)
            if annotations:
                for key, value in annotations.items():
                    subsegment.put_annotation(key, value)
            
            # Add metadata (not indexed, for context)
            if metadata:
                for key, value in metadata.items():
                    subsegment.put_metadata(key, value)
            
            yield subsegment
            
        except Exception as e:
            logger.error(f"Error in subsegment {name}: {str(e)}")
            if subsegment:
                subsegment.put_annotation('error', True)
                subsegment.put_metadata('error_message', str(e))
            raise
        
        finally:
            try:
                self.recorder.end_subsegment()
            except Exception as e:
                logger.warning(f"Failed to end subsegment: {str(e)}")
    
    def trace_web_scraping(
        self,
        url: str,
        competitor_id: str
    ):
        """
        Create a traced subsegment for web scraping operations.
        
        Args:
            url: URL being scraped
            competitor_id: Competitor identifier
            
        Returns:
            Context manager for the subsegment
        """
        return self.trace_subsegment(
            name="WebScraping",
            annotations={
                'competitor_id': competitor_id,
                'operation': 'scrape'
            },
            metadata={
                'url': url
            }
        )
    
    def trace_llm_call(
        self,
        model_id: str,
        prompt_tokens: Optional[int] = None
    ):
        """
        Create a traced subsegment for LLM API calls.
        
        Args:
            model_id: LLM model identifier
            prompt_tokens: Number of prompt tokens
            
        Returns:
            Context manager for the subsegment
        """
        metadata = {'model_id': model_id}
        if prompt_tokens:
            metadata['prompt_tokens'] = prompt_tokens
        
        return self.trace_subsegment(
            name="LLMInference",
            annotations={
                'model': model_id,
                'operation': 'inference'
            },
            metadata=metadata
        )
    
    def trace_database_operation(
        self,
        operation: str,
        table_name: str,
        item_count: Optional[int] = None
    ):
        """
        Create a traced subsegment for database operations.
        
        Args:
            operation: Operation type (query, put, scan, etc.)
            table_name: DynamoDB table name
            item_count: Number of items affected
            
        Returns:
            Context manager for the subsegment
        """
        metadata = {
            'table_name': table_name,
            'operation': operation
        }
        if item_count:
            metadata['item_count'] = item_count
        
        return self.trace_subsegment(
            name="DynamoDB",
            annotations={
                'table': table_name,
                'operation': operation
            },
            metadata=metadata
        )
    
    def trace_s3_operation(
        self,
        operation: str,
        bucket: str,
        key: str
    ):
        """
        Create a traced subsegment for S3 operations.
        
        Args:
            operation: Operation type (get, put, delete)
            bucket: S3 bucket name
            key: S3 object key
            
        Returns:
            Context manager for the subsegment
        """
        return self.trace_subsegment(
            name="S3",
            annotations={
                'bucket': bucket,
                'operation': operation
            },
            metadata={
                'key': key
            }
        )
    
    def trace_external_api(
        self,
        service: str,
        endpoint: str
    ):
        """
        Create a traced subsegment for external API calls.
        
        Args:
            service: Service name (Comprehend, Bedrock, etc.)
            endpoint: API endpoint
            
        Returns:
            Context manager for the subsegment
        """
        return self.trace_subsegment(
            name=f"ExternalAPI-{service}",
            annotations={
                'service': service,
                'operation': 'api_call'
            },
            metadata={
                'endpoint': endpoint
            }
        )
    
    def add_annotation(self, key: str, value: Any):
        """
        Add annotation to current segment.
        
        Args:
            key: Annotation key
            value: Annotation value
        """
        try:
            segment = self.recorder.current_segment()
            if segment:
                segment.put_annotation(key, value)
        except Exception as e:
            logger.warning(f"Failed to add annotation: {str(e)}")
    
    def add_metadata(self, key: str, value: Any, namespace: str = "default"):
        """
        Add metadata to current segment.
        
        Args:
            key: Metadata key
            value: Metadata value
            namespace: Metadata namespace
        """
        try:
            segment = self.recorder.current_segment()
            if segment:
                segment.put_metadata(key, value, namespace)
        except Exception as e:
            logger.warning(f"Failed to add metadata: {str(e)}")
    
    def capture_exception(self, exception: Exception):
        """
        Capture exception in current segment.
        
        Args:
            exception: Exception to capture
        """
        try:
            segment = self.recorder.current_segment()
            if segment:
                segment.put_annotation('error', True)
                segment.put_metadata('exception', {
                    'type': type(exception).__name__,
                    'message': str(exception)
                })
        except Exception as e:
            logger.warning(f"Failed to capture exception: {str(e)}")


def trace_function(name: Optional[str] = None):
    """
    Decorator to trace a function with X-Ray.
    
    Args:
        name: Optional custom name for the subsegment
        
    Returns:
        Decorated function
    """
    def decorator(func: Callable) -> Callable:
        subsegment_name = name or func.__name__
        
        @wraps(func)
        def wrapper(*args, **kwargs) -> Any:
            tracer = TracingHelper()
            
            with tracer.trace_subsegment(subsegment_name):
                return func(*args, **kwargs)
        
        return wrapper
    return decorator


def configure_xray_sampling():
    """
    Configure X-Ray sampling rules.
    
    This sets up sampling rules to control the percentage of requests
    that are traced to manage costs.
    """
    # Sampling rules are typically configured via X-Ray console or API
    # This function documents the recommended configuration
    
    sampling_rules = {
        "version": 2,
        "default": {
            "fixed_target": 1,  # Always trace 1 request per second
            "rate": 0.05  # Then trace 5% of additional requests
        },
        "rules": [
            {
                "description": "High priority - trace all errors",
                "service_name": "*",
                "http_method": "*",
                "url_path": "*",
                "fixed_target": 1,
                "rate": 1.0,
                "attributes": {
                    "error": "true"
                }
            },
            {
                "description": "Competitor monitoring - sample 10%",
                "service_name": "CompetitorMonitor",
                "http_method": "*",
                "url_path": "*",
                "fixed_target": 1,
                "rate": 0.1
            },
            {
                "description": "LLM calls - trace all for cost tracking",
                "service_name": "InsightGenerator",
                "http_method": "*",
                "url_path": "*",
                "fixed_target": 1,
                "rate": 1.0
            }
        ]
    }
    
    logger.info("X-Ray sampling configuration:")
    logger.info(f"Default: {sampling_rules['default']}")
    logger.info(f"Custom rules: {len(sampling_rules['rules'])}")
    
    return sampling_rules


# Initialize X-Ray recorder for Lambda
# This patches boto3 and other libraries to automatically trace AWS SDK calls
try:
    from aws_xray_sdk.core import patch_all
    patch_all()
    logger.info("X-Ray SDK patched for automatic tracing")
except Exception as e:
    logger.warning(f"Failed to patch X-Ray SDK: {str(e)}")


# Example usage in Lambda handlers:
"""
from shared.tracing import TracingHelper, trace_function

def handler(event, context):
    tracer = TracingHelper()
    
    # Add annotations to main segment
    tracer.add_annotation('agent_name', 'CompetitorMonitor')
    tracer.add_annotation('event_type', event.get('type'))
    
    # Trace web scraping
    with tracer.trace_web_scraping(url='https://example.com', competitor_id='lego'):
        # Scraping code here
        pass
    
    # Trace database operations
    with tracer.trace_database_operation('put', 'competitors-table', item_count=1):
        # DynamoDB put operation
        pass
    
    return {'statusCode': 200}

# Or use decorator for functions
@trace_function(name='ProcessCompetitorData')
def process_data(data):
    # Function code here
    pass
"""
