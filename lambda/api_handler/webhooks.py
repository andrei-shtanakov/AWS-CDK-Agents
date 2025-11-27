"""
Webhook management module
Handles webhook registration, triggering, and retry logic
"""
import json
import logging
import os
import uuid
from datetime import datetime
import boto3
import requests
from boto3.dynamodb.conditions import Key

logger = logging.getLogger()
logger.setLevel(logging.INFO)

dynamodb = boto3.resource('dynamodb')
sqs_client = boto3.client('sqs')


class WebhookManager:
    """Manages webhook registrations and notifications"""
    
    def __init__(self):
        self.webhooks_table_name = os.environ.get('WEBHOOKS_TABLE', 'webhooks')
        self.webhooks_table = dynamodb.Table(self.webhooks_table_name)
        self.webhook_queue_url = os.environ.get('WEBHOOK_QUEUE_URL')
    
    def register_webhook(self, url, events, description=None, secret=None):
        """
        Register a new webhook
        
        Args:
            url: Webhook URL to call
            events: List of event types to trigger on
            description: Optional description
            secret: Optional secret for signature verification
            
        Returns:
            Webhook ID
        """
        webhook_id = str(uuid.uuid4())
        
        webhook = {
            'PK': f'WEBHOOK#{webhook_id}',
            'SK': 'METADATA',
            'webhook_id': webhook_id,
            'url': url,
            'events': events,
            'description': description or '',
            'secret': secret or '',
            'status': 'active',
            'created_at': datetime.utcnow().isoformat() + 'Z',
            'last_triggered': None,
            'success_count': 0,
            'failure_count': 0
        }
        
        self.webhooks_table.put_item(Item=webhook)
        
        logger.info(f"Registered webhook {webhook_id} for URL {url}")
        return webhook_id
    
    def get_webhook(self, webhook_id):
        """Get webhook by ID"""
        response = self.webhooks_table.get_item(
            Key={
                'PK': f'WEBHOOK#{webhook_id}',
                'SK': 'METADATA'
            }
        )
        return response.get('Item')
    
    def list_webhooks(self, status=None):
        """List all webhooks, optionally filtered by status"""
        response = self.webhooks_table.scan()
        webhooks = response.get('Items', [])
        
        if status:
            webhooks = [w for w in webhooks if w.get('status') == status]
        
        return webhooks
    
    def delete_webhook(self, webhook_id):
        """Delete a webhook"""
        self.webhooks_table.delete_item(
            Key={
                'PK': f'WEBHOOK#{webhook_id}',
                'SK': 'METADATA'
            }
        )
        logger.info(f"Deleted webhook {webhook_id}")
    
    def trigger_webhooks(self, event_type, data):
        """
        Trigger all webhooks registered for an event type
        
        Args:
            event_type: Type of event (e.g., 'competitor.updated', 'insight.created')
            data: Event data to send
        """
        # Get all active webhooks for this event type
        webhooks = self.list_webhooks(status='active')
        
        triggered_count = 0
        for webhook in webhooks:
            if event_type in webhook.get('events', []):
                self._queue_webhook_delivery(webhook, event_type, data)
                triggered_count += 1
        
        logger.info(f"Triggered {triggered_count} webhooks for event {event_type}")
        return triggered_count
    
    def _queue_webhook_delivery(self, webhook, event_type, data):
        """Queue webhook delivery for async processing"""
        if not self.webhook_queue_url:
            # Fallback to synchronous delivery if no queue configured
            self._deliver_webhook(webhook, event_type, data)
            return
        
        message = {
            'webhook_id': webhook['webhook_id'],
            'url': webhook['url'],
            'event_type': event_type,
            'data': data,
            'secret': webhook.get('secret', ''),
            'attempt': 1,
            'max_attempts': 3
        }
        
        sqs_client.send_message(
            QueueUrl=self.webhook_queue_url,
            MessageBody=json.dumps(message)
        )
    
    def _deliver_webhook(self, webhook, event_type, data, attempt=1, max_attempts=3):
        """
        Deliver webhook notification with retry logic
        
        Args:
            webhook: Webhook configuration
            event_type: Event type
            data: Event data
            attempt: Current attempt number
            max_attempts: Maximum retry attempts
        """
        webhook_id = webhook['webhook_id']
        url = webhook['url']
        secret = webhook.get('secret', '')
        
        payload = {
            'event_type': event_type,
            'data': data,
            'timestamp': datetime.utcnow().isoformat() + 'Z',
            'webhook_id': webhook_id
        }
        
        headers = {
            'Content-Type': 'application/json',
            'User-Agent': 'MarketIntelligence-Webhook/1.0'
        }
        
        # Add signature if secret is configured
        if secret:
            import hmac
            import hashlib
            signature = hmac.new(
                secret.encode(),
                json.dumps(payload).encode(),
                hashlib.sha256
            ).hexdigest()
            headers['X-Webhook-Signature'] = signature
        
        try:
            response = requests.post(
                url,
                json=payload,
                headers=headers,
                timeout=10
            )
            
            if response.status_code >= 200 and response.status_code < 300:
                # Success
                self._update_webhook_stats(webhook_id, success=True)
                logger.info(f"Webhook {webhook_id} delivered successfully to {url}")
                return True
            else:
                # HTTP error
                logger.warning(f"Webhook {webhook_id} failed with status {response.status_code}")
                if attempt < max_attempts:
                    # Retry
                    return self._deliver_webhook(webhook, event_type, data, attempt + 1, max_attempts)
                else:
                    self._update_webhook_stats(webhook_id, success=False)
                    return False
                    
        except requests.exceptions.RequestException as e:
            logger.error(f"Webhook {webhook_id} delivery error: {str(e)}")
            if attempt < max_attempts:
                # Retry
                return self._deliver_webhook(webhook, event_type, data, attempt + 1, max_attempts)
            else:
                self._update_webhook_stats(webhook_id, success=False)
                return False
    
    def _update_webhook_stats(self, webhook_id, success):
        """Update webhook statistics"""
        try:
            if success:
                self.webhooks_table.update_item(
                    Key={
                        'PK': f'WEBHOOK#{webhook_id}',
                        'SK': 'METADATA'
                    },
                    UpdateExpression='SET success_count = success_count + :inc, last_triggered = :now',
                    ExpressionAttributeValues={
                        ':inc': 1,
                        ':now': datetime.utcnow().isoformat() + 'Z'
                    }
                )
            else:
                self.webhooks_table.update_item(
                    Key={
                        'PK': f'WEBHOOK#{webhook_id}',
                        'SK': 'METADATA'
                    },
                    UpdateExpression='SET failure_count = failure_count + :inc, last_triggered = :now',
                    ExpressionAttributeValues={
                        ':inc': 1,
                        ':now': datetime.utcnow().isoformat() + 'Z'
                    }
                )
        except Exception as e:
            logger.error(f"Error updating webhook stats: {str(e)}")
