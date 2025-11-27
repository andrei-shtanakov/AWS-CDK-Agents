"""
API Handler Lambda
Handles API Gateway requests for dashboard
"""
import json
import os
import logging
from datetime import datetime
from decimal import Decimal
import boto3
from boto3.dynamodb.conditions import Key, Attr
from webhooks import WebhookManager

logger = logging.getLogger()
logger.setLevel(logging.INFO)

# Initialize AWS clients
dynamodb = boto3.resource('dynamodb')
s3_client = boto3.client('s3')
sfn_client = boto3.client('stepfunctions')
cloudwatch = boto3.client('cloudwatch')

# Initialize webhook manager
webhook_manager = WebhookManager()


class DecimalEncoder(json.JSONEncoder):
    """JSON encoder for Decimal types from DynamoDB"""
    def default(self, obj):
        if isinstance(obj, Decimal):
            return float(obj)
        return super(DecimalEncoder, self).default(obj)


def validate_authentication(event):
    """Validate API authentication (API Key or IAM)"""
    # Check for API Key
    headers = event.get('headers', {})
    api_key = headers.get('x-api-key') or headers.get('X-Api-Key')
    
    # Check for IAM authentication
    request_context = event.get('requestContext', {})
    identity = request_context.get('identity', {})
    
    # If using IAM, check for valid caller identity
    if identity.get('userArn') or identity.get('accountId'):
        return True
    
    # If using API Key, it's validated by API Gateway
    if api_key:
        return True
    
    return False


def check_rate_limit(event):
    """
    Check if request exceeds rate limits
    API Gateway handles primary rate limiting, but we can add custom logic here
    Returns: (is_allowed, retry_after_seconds)
    """
    # API Gateway handles rate limiting at 100 req/sec with burst of 200
    # This is a placeholder for custom rate limiting logic if needed
    # For now, we rely on API Gateway's built-in throttling
    
    # Could implement per-user or per-endpoint rate limiting here
    # using DynamoDB to track request counts
    
    return True, None


def get_rate_limit_headers(limit=100, remaining=None, reset_time=None):
    """Generate rate limit headers"""
    headers = {
        'X-RateLimit-Limit': str(limit)
    }
    
    if remaining is not None:
        headers['X-RateLimit-Remaining'] = str(remaining)
    
    if reset_time:
        headers['X-RateLimit-Reset'] = str(int(reset_time.timestamp()))
    
    return headers


def create_response(status_code, body, headers=None):
    """Create API Gateway response"""
    default_headers = {
        'Content-Type': 'application/json',
        'Access-Control-Allow-Origin': '*',
        'Access-Control-Allow-Headers': 'Content-Type,Authorization,X-Api-Key',
        'Access-Control-Allow-Methods': 'GET,POST,OPTIONS'
    }
    
    # Add rate limit headers
    rate_limit_headers = get_rate_limit_headers()
    default_headers.update(rate_limit_headers)
    
    if headers:
        default_headers.update(headers)
    
    return {
        'statusCode': status_code,
        'headers': default_headers,
        'body': json.dumps(body, cls=DecimalEncoder)
    }


def get_competitors(event):
    """GET /api/competitors - List all competitors"""
    competitors_table_name = os.environ.get('COMPETITORS_TABLE')
    competitors_table = dynamodb.Table(competitors_table_name)
    
    # Get query parameters
    query_params = event.get('queryStringParameters') or {}
    limit = int(query_params.get('limit', 50))
    
    # Scan table for latest snapshots
    response = competitors_table.scan(Limit=limit)
    
    # Group by competitor_id and get latest snapshot
    competitors_map = {}
    for item in response.get('Items', []):
        competitor_id = item.get('competitor_id')
        if competitor_id:
            if competitor_id not in competitors_map:
                competitors_map[competitor_id] = item
            else:
                # Keep the latest snapshot
                current_ts = competitors_map[competitor_id].get('snapshot_timestamp', '')
                new_ts = item.get('snapshot_timestamp', '')
                if new_ts > current_ts:
                    competitors_map[competitor_id] = item
    
    competitors = list(competitors_map.values())
    
    return create_response(200, {
        'status': 'success',
        'data': competitors,
        'metadata': {
            'timestamp': datetime.utcnow().isoformat() + 'Z',
            'count': len(competitors),
            'version': '1.0'
        }
    })


def get_competitor_details(event):
    """GET /api/competitors/{id} - Get competitor details"""
    competitors_table_name = os.environ.get('COMPETITORS_TABLE')
    competitors_table = dynamodb.Table(competitors_table_name)
    
    competitor_id = event.get('pathParameters', {}).get('id')
    if not competitor_id:
        return create_response(400, {'error': 'Missing competitor ID'})
    
    # Query for latest snapshot of this competitor
    response = competitors_table.query(
        KeyConditionExpression=Key('PK').eq(f'COMPETITOR#{competitor_id}'),
        ScanIndexForward=False,
        Limit=1
    )
    
    items = response.get('Items', [])
    if not items:
        return create_response(404, {'error': 'Competitor not found'})
    
    return create_response(200, {
        'status': 'success',
        'data': items[0],
        'metadata': {
            'timestamp': datetime.utcnow().isoformat() + 'Z',
            'version': '1.0'
        }
    })


def get_competitor_history(event):
    """GET /api/competitors/{id}/history - Get competitor historical data"""
    competitors_table_name = os.environ.get('COMPETITORS_TABLE')
    competitors_table = dynamodb.Table(competitors_table_name)
    
    competitor_id = event.get('pathParameters', {}).get('id')
    if not competitor_id:
        return create_response(400, {'error': 'Missing competitor ID'})
    
    # Get query parameters
    query_params = event.get('queryStringParameters') or {}
    limit = int(query_params.get('limit', 30))
    
    # Query for all snapshots of this competitor
    response = competitors_table.query(
        KeyConditionExpression=Key('PK').eq(f'COMPETITOR#{competitor_id}'),
        ScanIndexForward=False,
        Limit=limit
    )
    
    return create_response(200, {
        'status': 'success',
        'data': response.get('Items', []),
        'metadata': {
            'timestamp': datetime.utcnow().isoformat() + 'Z',
            'count': len(response.get('Items', [])),
            'version': '1.0'
        }
    })


def get_trends(event):
    """GET /api/trends - List trends"""
    trends_table_name = os.environ.get('TRENDS_TABLE')
    trends_table = dynamodb.Table(trends_table_name)
    
    # Get query parameters
    query_params = event.get('queryStringParameters') or {}
    limit = int(query_params.get('limit', 50))
    category = query_params.get('category')
    
    # Scan or query based on filters
    if category:
        # Use GSI1 if available
        response = trends_table.scan(
            FilterExpression=Attr('category').eq(category),
            Limit=limit
        )
    else:
        response = trends_table.scan(Limit=limit)
    
    return create_response(200, {
        'status': 'success',
        'data': response.get('Items', []),
        'metadata': {
            'timestamp': datetime.utcnow().isoformat() + 'Z',
            'count': len(response.get('Items', [])),
            'version': '1.0'
        }
    })


def get_trend_details(event):
    """GET /api/trends/{id} - Get trend details"""
    trends_table_name = os.environ.get('TRENDS_TABLE')
    trends_table = dynamodb.Table(trends_table_name)
    
    trend_id = event.get('pathParameters', {}).get('id')
    if not trend_id:
        return create_response(400, {'error': 'Missing trend ID'})
    
    # Query for this trend
    response = trends_table.query(
        KeyConditionExpression=Key('PK').eq(f'TREND#{trend_id}'),
        Limit=1
    )
    
    items = response.get('Items', [])
    if not items:
        return create_response(404, {'error': 'Trend not found'})
    
    return create_response(200, {
        'status': 'success',
        'data': items[0],
        'metadata': {
            'timestamp': datetime.utcnow().isoformat() + 'Z',
            'version': '1.0'
        }
    })


def get_insights(event):
    """GET /api/insights - List insights"""
    insights_table_name = os.environ.get('INSIGHTS_TABLE')
    insights_table = dynamodb.Table(insights_table_name)
    
    # Get query parameters
    query_params = event.get('queryStringParameters') or {}
    limit = int(query_params.get('limit', 50))
    insight_type = query_params.get('type')
    min_confidence = query_params.get('min_confidence')
    
    # Build filter expression
    filter_expr = None
    if insight_type:
        filter_expr = Attr('type').eq(insight_type)
    if min_confidence:
        confidence_filter = Attr('confidence_score').gte(int(min_confidence))
        filter_expr = confidence_filter if not filter_expr else filter_expr & confidence_filter
    
    # Scan with filters
    scan_kwargs = {'Limit': limit}
    if filter_expr:
        scan_kwargs['FilterExpression'] = filter_expr
    
    response = insights_table.scan(**scan_kwargs)
    
    return create_response(200, {
        'status': 'success',
        'data': response.get('Items', []),
        'metadata': {
            'timestamp': datetime.utcnow().isoformat() + 'Z',
            'count': len(response.get('Items', [])),
            'version': '1.0'
        }
    })


def get_insight_details(event):
    """GET /api/insights/{id} - Get insight details"""
    insights_table_name = os.environ.get('INSIGHTS_TABLE')
    insights_table = dynamodb.Table(insights_table_name)
    
    insight_id = event.get('pathParameters', {}).get('id')
    if not insight_id:
        return create_response(400, {'error': 'Missing insight ID'})
    
    # Query for this insight
    response = insights_table.query(
        KeyConditionExpression=Key('PK').eq(f'INSIGHT#{insight_id}'),
        Limit=1
    )
    
    items = response.get('Items', [])
    if not items:
        return create_response(404, {'error': 'Insight not found'})
    
    return create_response(200, {
        'status': 'success',
        'data': items[0],
        'metadata': {
            'timestamp': datetime.utcnow().isoformat() + 'Z',
            'version': '1.0'
        }
    })


def generate_report(event):
    """POST /api/reports/generate - Trigger custom report generation"""
    try:
        body = json.loads(event.get('body', '{}'))
        
        report_type = body.get('report_type', 'custom')
        date_range = body.get('date_range', {})
        filters = body.get('filters', {})
        
        # Validate required fields
        if not date_range.get('start') or not date_range.get('end'):
            return create_response(400, {'error': 'Missing date_range (start and end required)'})
        
        # Trigger Step Functions workflow for report generation
        sfn_arn = os.environ.get('REPORT_WORKFLOW_ARN')
        if sfn_arn:
            execution_input = {
                'report_type': report_type,
                'date_range': date_range,
                'filters': filters,
                'triggered_by': 'api',
                'timestamp': datetime.utcnow().isoformat() + 'Z'
            }
            
            response = sfn_client.start_execution(
                stateMachineArn=sfn_arn,
                input=json.dumps(execution_input)
            )
            
            return create_response(202, {
                'status': 'accepted',
                'message': 'Report generation started',
                'execution_arn': response['executionArn'],
                'metadata': {
                    'timestamp': datetime.utcnow().isoformat() + 'Z',
                    'version': '1.0'
                }
            })
        else:
            # Fallback: return success without triggering workflow
            return create_response(202, {
                'status': 'accepted',
                'message': 'Report generation queued',
                'metadata': {
                    'timestamp': datetime.utcnow().isoformat() + 'Z',
                    'version': '1.0'
                }
            })
            
    except json.JSONDecodeError:
        return create_response(400, {'error': 'Invalid JSON in request body'})
    except Exception as e:
        logger.error(f"Error generating report: {str(e)}", exc_info=True)
        return create_response(500, {'error': str(e)})


def get_metrics(event):
    """GET /api/metrics - Get system metrics"""
    try:
        # Get query parameters
        query_params = event.get('queryStringParameters') or {}
        period = int(query_params.get('period', 3600))  # Default 1 hour
        
        # Fetch CloudWatch metrics
        end_time = datetime.utcnow()
        start_time = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
        
        metrics = {
            'agent_executions': {},
            'api_requests': {},
            'data_freshness': {},
            'error_rates': {}
        }
        
        # Get agent execution metrics
        namespace = os.environ.get('METRICS_NAMESPACE', 'MarketIntelligence')
        
        try:
            # Agent success rates
            for agent in ['CompetitorMonitor', 'TrendAnalyzer', 'InsightGenerator', 'ReportGenerator']:
                response = cloudwatch.get_metric_statistics(
                    Namespace=namespace,
                    MetricName='AgentSuccess',
                    Dimensions=[{'Name': 'Agent', 'Value': agent}],
                    StartTime=start_time,
                    EndTime=end_time,
                    Period=period,
                    Statistics=['Average', 'Sum']
                )
                metrics['agent_executions'][agent] = response.get('Datapoints', [])
        except Exception as e:
            logger.warning(f"Could not fetch CloudWatch metrics: {str(e)}")
        
        # Get data freshness from DynamoDB
        competitors_table_name = os.environ.get('COMPETITORS_TABLE')
        competitors_table = dynamodb.Table(competitors_table_name)
        
        try:
            response = competitors_table.scan(Limit=1, ScanIndexForward=False)
            if response.get('Items'):
                latest_timestamp = response['Items'][0].get('snapshot_timestamp', '')
                metrics['data_freshness']['competitors'] = latest_timestamp
        except Exception as e:
            logger.warning(f"Could not fetch data freshness: {str(e)}")
        
        return create_response(200, {
            'status': 'success',
            'data': metrics,
            'metadata': {
                'timestamp': datetime.utcnow().isoformat() + 'Z',
                'period': period,
                'version': '1.0'
            }
        })
        
    except Exception as e:
        logger.error(f"Error fetching metrics: {str(e)}", exc_info=True)
        return create_response(500, {'error': str(e)})


def export_to_csv(data, data_type):
    """Convert data to CSV format"""
    import csv
    from io import StringIO
    
    output = StringIO()
    
    if not data:
        return ""
    
    # Get field names from first item
    fieldnames = list(data[0].keys())
    
    writer = csv.DictWriter(output, fieldnames=fieldnames)
    writer.writeheader()
    
    for item in data:
        # Convert nested objects to JSON strings
        row = {}
        for key, value in item.items():
            if isinstance(value, (dict, list)):
                row[key] = json.dumps(value)
            else:
                row[key] = value
        writer.writerow(row)
    
    return output.getvalue()


def export_to_json(data, data_type):
    """Convert data to JSON format"""
    return json.dumps(data, cls=DecimalEncoder, indent=2)


def export_to_parquet(data, data_type):
    """Convert data to Parquet format"""
    try:
        import pyarrow as pa
        import pyarrow.parquet as pq
        from io import BytesIO
        
        # Convert to pandas DataFrame first
        import pandas as pd
        df = pd.DataFrame(data)
        
        # Convert to PyArrow table
        table = pa.Table.from_pandas(df)
        
        # Write to bytes
        output = BytesIO()
        pq.write_table(table, output)
        
        return output.getvalue()
    except ImportError:
        logger.error("PyArrow not available for Parquet export")
        raise Exception("Parquet export not available - missing dependencies")


def export_data(event):
    """POST /api/export/{format} - Export data in specified format"""
    try:
        body = json.loads(event.get('body', '{}'))
        path = event.get('path', '')
        
        # Determine export format from path
        export_format = None
        if '/csv' in path:
            export_format = 'csv'
        elif '/json' in path:
            export_format = 'json'
        elif '/parquet' in path:
            export_format = 'parquet'
        else:
            return create_response(400, {'error': 'Invalid export format'})
        
        # Get data type and filters
        data_type = body.get('data_type')  # 'competitors', 'trends', 'insights'
        filters = body.get('filters', {})
        
        if not data_type:
            return create_response(400, {'error': 'Missing data_type in request body'})
        
        # Fetch data based on type
        data = []
        if data_type == 'competitors':
            competitors_table_name = os.environ.get('COMPETITORS_TABLE')
            competitors_table = dynamodb.Table(competitors_table_name)
            response = competitors_table.scan()
            data = response.get('Items', [])
        elif data_type == 'trends':
            trends_table_name = os.environ.get('TRENDS_TABLE')
            trends_table = dynamodb.Table(trends_table_name)
            response = trends_table.scan()
            data = response.get('Items', [])
        elif data_type == 'insights':
            insights_table_name = os.environ.get('INSIGHTS_TABLE')
            insights_table = dynamodb.Table(insights_table_name)
            response = insights_table.scan()
            data = response.get('Items', [])
        else:
            return create_response(400, {'error': f'Invalid data_type: {data_type}'})
        
        # Apply filters if provided
        if filters:
            # Simple filtering implementation
            filtered_data = []
            for item in data:
                matches = True
                for key, value in filters.items():
                    if key in item and item[key] != value:
                        matches = False
                        break
                if matches:
                    filtered_data.append(item)
            data = filtered_data
        
        # Export data in requested format
        if export_format == 'csv':
            exported_data = export_to_csv(data, data_type)
            content_type = 'text/csv'
        elif export_format == 'json':
            exported_data = export_to_json(data, data_type)
            content_type = 'application/json'
        elif export_format == 'parquet':
            exported_data = export_to_parquet(data, data_type)
            content_type = 'application/octet-stream'
        
        # For binary data (Parquet), we need to base64 encode
        if export_format == 'parquet':
            import base64
            exported_data = base64.b64encode(exported_data).decode('utf-8')
            is_base64_encoded = True
        else:
            is_base64_encoded = False
        
        return {
            'statusCode': 200,
            'headers': {
                'Content-Type': content_type,
                'Content-Disposition': f'attachment; filename="{data_type}_export.{export_format}"',
                'Access-Control-Allow-Origin': '*'
            },
            'body': exported_data,
            'isBase64Encoded': is_base64_encoded
        }
        
    except json.JSONDecodeError:
        return create_response(400, {'error': 'Invalid JSON in request body'})
    except Exception as e:
        logger.error(f"Error exporting data: {str(e)}", exc_info=True)
        return create_response(500, {'error': str(e)})


def list_webhooks(event):
    """GET /api/webhooks - List all webhooks"""
    try:
        query_params = event.get('queryStringParameters') or {}
        status = query_params.get('status')
        
        webhooks = webhook_manager.list_webhooks(status=status)
        
        return create_response(200, {
            'status': 'success',
            'data': webhooks,
            'metadata': {
                'timestamp': datetime.utcnow().isoformat() + 'Z',
                'count': len(webhooks),
                'version': '1.0'
            }
        })
    except Exception as e:
        logger.error(f"Error listing webhooks: {str(e)}", exc_info=True)
        return create_response(500, {'error': str(e)})


def register_webhook(event):
    """POST /api/webhooks - Register a new webhook"""
    try:
        body = json.loads(event.get('body', '{}'))
        
        url = body.get('url')
        events = body.get('events', [])
        description = body.get('description')
        secret = body.get('secret')
        
        if not url:
            return create_response(400, {'error': 'Missing required field: url'})
        
        if not events:
            return create_response(400, {'error': 'Missing required field: events'})
        
        webhook_id = webhook_manager.register_webhook(
            url=url,
            events=events,
            description=description,
            secret=secret
        )
        
        return create_response(201, {
            'status': 'success',
            'data': {
                'webhook_id': webhook_id,
                'url': url,
                'events': events
            },
            'metadata': {
                'timestamp': datetime.utcnow().isoformat() + 'Z',
                'version': '1.0'
            }
        })
        
    except json.JSONDecodeError:
        return create_response(400, {'error': 'Invalid JSON in request body'})
    except Exception as e:
        logger.error(f"Error registering webhook: {str(e)}", exc_info=True)
        return create_response(500, {'error': str(e)})


def get_webhook(event):
    """GET /api/webhooks/{id} - Get webhook details"""
    try:
        webhook_id = event.get('pathParameters', {}).get('id')
        if not webhook_id:
            return create_response(400, {'error': 'Missing webhook ID'})
        
        webhook = webhook_manager.get_webhook(webhook_id)
        
        if not webhook:
            return create_response(404, {'error': 'Webhook not found'})
        
        return create_response(200, {
            'status': 'success',
            'data': webhook,
            'metadata': {
                'timestamp': datetime.utcnow().isoformat() + 'Z',
                'version': '1.0'
            }
        })
        
    except Exception as e:
        logger.error(f"Error getting webhook: {str(e)}", exc_info=True)
        return create_response(500, {'error': str(e)})


def delete_webhook(event):
    """DELETE /api/webhooks/{id} - Delete a webhook"""
    try:
        webhook_id = event.get('pathParameters', {}).get('id')
        if not webhook_id:
            return create_response(400, {'error': 'Missing webhook ID'})
        
        webhook_manager.delete_webhook(webhook_id)
        
        return create_response(200, {
            'status': 'success',
            'message': f'Webhook {webhook_id} deleted',
            'metadata': {
                'timestamp': datetime.utcnow().isoformat() + 'Z',
                'version': '1.0'
            }
        })
        
    except Exception as e:
        logger.error(f"Error deleting webhook: {str(e)}", exc_info=True)
        return create_response(500, {'error': str(e)})


def handler(event, context):
    """
    Lambda handler for API Gateway requests
    
    Args:
        event: API Gateway event
        context: Lambda context
        
    Returns:
        API Gateway response
    """
    logger.info(f"API request: {event.get('path')} {event.get('httpMethod')}")
    
    # Validate authentication
    if not validate_authentication(event):
        return create_response(401, {
            'error': 'Unauthorized',
            'message': 'Valid authentication required (API Key or IAM)'
        })
    
    # Check rate limits
    is_allowed, retry_after = check_rate_limit(event)
    if not is_allowed:
        retry_headers = {'Retry-After': str(retry_after)} if retry_after else {}
        return create_response(429, {
            'error': 'Too Many Requests',
            'message': 'Rate limit exceeded. Please try again later.'
        }, headers=retry_headers)
    
    try:
        path = event.get('path', '')
        method = event.get('httpMethod', '')
        
        # Route requests to appropriate handlers
        if method == 'GET' and path == '/api/competitors':
            return get_competitors(event)
        elif method == 'GET' and '/api/competitors/' in path and '/history' in path:
            return get_competitor_history(event)
        elif method == 'GET' and '/api/competitors/' in path:
            return get_competitor_details(event)
        elif method == 'GET' and path == '/api/trends':
            return get_trends(event)
        elif method == 'GET' and '/api/trends/' in path:
            return get_trend_details(event)
        elif method == 'GET' and path == '/api/insights':
            return get_insights(event)
        elif method == 'GET' and '/api/insights/' in path:
            return get_insight_details(event)
        elif method == 'POST' and path == '/api/reports/generate':
            return generate_report(event)
        elif method == 'GET' and path == '/api/metrics':
            return get_metrics(event)
        elif method == 'POST' and '/api/export/' in path:
            return export_data(event)
        elif method == 'GET' and path == '/api/webhooks':
            return list_webhooks(event)
        elif method == 'POST' and path == '/api/webhooks':
            return register_webhook(event)
        elif method == 'GET' and '/api/webhooks/' in path:
            return get_webhook(event)
        elif method == 'DELETE' and '/api/webhooks/' in path:
            return delete_webhook(event)
        elif method == 'POST' and path == '/api/gdpr/export':
            return gdpr_export_data(event)
        elif method == 'POST' and path == '/api/gdpr/delete':
            return gdpr_delete_data(event)
        elif method == 'POST' and path == '/api/gdpr/consent':
            return gdpr_record_consent(event)
        elif method == 'GET' and path == '/api/gdpr/consent':
            return gdpr_get_consent(event)
        else:
            return create_response(404, {
                'error': 'Not found',
                'path': path,
                'method': method
            })
        
    except Exception as e:
        logger.error(f"Error handling API request: {str(e)}", exc_info=True)
        return create_response(500, {'error': str(e)})


# ===== GDPR Compliance Endpoints =====

def gdpr_export_data(event):
    """
    Export all user data (GDPR Right to Access)
    POST /api/gdpr/export
    Body: {"user_identifier": "user@example.com"}
    """
    try:
        from shared.gdpr_compliance import get_gdpr_compliance
        
        body = json.loads(event.get('body', '{}'))
        user_identifier = body.get('user_identifier')
        
        if not user_identifier:
            return create_response(400, {
                'error': 'Bad Request',
                'message': 'user_identifier is required'
            })
        
        # Get environment variables
        table_name = os.environ.get('COMPETITORS_TABLE', 'market-intelligence')
        bucket_name = os.environ.get('DATA_BUCKET', 'buildlearn-market-intelligence')
        
        # Initialize GDPR compliance handler
        gdpr = get_gdpr_compliance(table_name, bucket_name)
        
        # Export user data
        export_data = gdpr.export_user_data(user_identifier)
        
        # Store export in S3 for download
        export_key = f"gdpr-exports/{user_identifier}/{datetime.utcnow().isoformat()}.json"
        s3_client.put_object(
            Bucket=bucket_name,
            Key=export_key,
            Body=json.dumps(export_data, cls=DecimalEncoder),
            ContentType='application/json'
        )
        
        # Generate presigned URL for download (valid for 1 hour)
        download_url = s3_client.generate_presigned_url(
            'get_object',
            Params={'Bucket': bucket_name, 'Key': export_key},
            ExpiresIn=3600
        )
        
        return create_response(200, {
            'message': 'Data export completed',
            'user_identifier': user_identifier,
            'record_count': export_data.get('record_count', 0),
            'download_url': download_url,
            'expires_in': 3600
        })
        
    except Exception as e:
        logger.error(f"GDPR export failed: {str(e)}", exc_info=True)
        return create_response(500, {'error': str(e)})


def gdpr_delete_data(event):
    """
    Delete all user data (GDPR Right to be Forgotten)
    POST /api/gdpr/delete
    Body: {"user_identifier": "user@example.com", "confirmation": true}
    """
    try:
        from shared.gdpr_compliance import get_gdpr_compliance
        
        body = json.loads(event.get('body', '{}'))
        user_identifier = body.get('user_identifier')
        confirmation = body.get('confirmation', False)
        
        if not user_identifier:
            return create_response(400, {
                'error': 'Bad Request',
                'message': 'user_identifier is required'
            })
        
        if not confirmation:
            return create_response(400, {
                'error': 'Bad Request',
                'message': 'confirmation must be true to delete data'
            })
        
        # Get environment variables
        table_name = os.environ.get('COMPETITORS_TABLE', 'market-intelligence')
        bucket_name = os.environ.get('DATA_BUCKET', 'buildlearn-market-intelligence')
        
        # Initialize GDPR compliance handler
        gdpr = get_gdpr_compliance(table_name, bucket_name)
        
        # Delete user data
        deletion_stats = gdpr.delete_user_data(user_identifier, confirmation=True)
        
        return create_response(200, {
            'message': 'Data deletion completed',
            'user_identifier': user_identifier,
            'dynamodb_records_deleted': deletion_stats['dynamodb_records_deleted'],
            's3_objects_deleted': deletion_stats['s3_objects_deleted'],
            'audit_trail': deletion_stats.get('audit_trail'),
            'errors': deletion_stats.get('errors', [])
        })
        
    except Exception as e:
        logger.error(f"GDPR deletion failed: {str(e)}", exc_info=True)
        return create_response(500, {'error': str(e)})


def gdpr_record_consent(event):
    """
    Record user consent
    POST /api/gdpr/consent
    Body: {
        "user_identifier": "user@example.com",
        "consent_type": "data_collection",
        "granted": true,
        "metadata": {}
    }
    """
    try:
        from shared.gdpr_compliance import get_gdpr_compliance
        
        body = json.loads(event.get('body', '{}'))
        user_identifier = body.get('user_identifier')
        consent_type = body.get('consent_type')
        granted = body.get('granted')
        metadata = body.get('metadata', {})
        
        if not user_identifier or not consent_type or granted is None:
            return create_response(400, {
                'error': 'Bad Request',
                'message': 'user_identifier, consent_type, and granted are required'
            })
        
        # Get environment variables
        table_name = os.environ.get('COMPETITORS_TABLE', 'market-intelligence')
        bucket_name = os.environ.get('DATA_BUCKET', 'buildlearn-market-intelligence')
        
        # Initialize GDPR compliance handler
        gdpr = get_gdpr_compliance(table_name, bucket_name)
        
        # Record consent
        consent_id = gdpr.record_consent(
            user_identifier,
            consent_type,
            granted,
            metadata
        )
        
        return create_response(200, {
            'message': 'Consent recorded',
            'consent_id': consent_id,
            'user_identifier': user_identifier,
            'consent_type': consent_type,
            'granted': granted
        })
        
    except Exception as e:
        logger.error(f"GDPR consent recording failed: {str(e)}", exc_info=True)
        return create_response(500, {'error': str(e)})


def gdpr_get_consent(event):
    """
    Get user consent history
    GET /api/gdpr/consent?user_identifier=user@example.com&consent_type=data_collection
    """
    try:
        from shared.gdpr_compliance import get_gdpr_compliance
        
        params = event.get('queryStringParameters', {}) or {}
        user_identifier = params.get('user_identifier')
        consent_type = params.get('consent_type')
        
        if not user_identifier:
            return create_response(400, {
                'error': 'Bad Request',
                'message': 'user_identifier query parameter is required'
            })
        
        # Get environment variables
        table_name = os.environ.get('COMPETITORS_TABLE', 'market-intelligence')
        bucket_name = os.environ.get('DATA_BUCKET', 'buildlearn-market-intelligence')
        
        # Initialize GDPR compliance handler
        gdpr = get_gdpr_compliance(table_name, bucket_name)
        
        # Get consent history
        consent_history = gdpr.get_consent_history(user_identifier, consent_type)
        
        # Check current consent status
        current_consent = None
        if consent_type:
            current_consent = gdpr.check_consent(user_identifier, consent_type)
        
        return create_response(200, {
            'user_identifier': user_identifier,
            'consent_type': consent_type,
            'current_consent': current_consent,
            'history': consent_history,
            'record_count': len(consent_history)
        })
        
    except Exception as e:
        logger.error(f"GDPR consent retrieval failed: {str(e)}", exc_info=True)
        return create_response(500, {'error': str(e)})
