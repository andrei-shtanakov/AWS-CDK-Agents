"""
Email Distribution via Amazon SES
"""
import logging
from typing import List, Dict, Any, Optional
from datetime import datetime
import base64

logger = logging.getLogger()
logger.setLevel(logging.INFO)


class EmailDistributor:
    """
    Handles email distribution via Amazon SES.
    """
    
    def __init__(self, ses_client, sender_email: str, region_name: str = 'eu-central-1'):
        """
        Initialize email distributor.
        
        Args:
            ses_client: Boto3 SES client
            sender_email: Verified sender email address
            region_name: AWS region name
        """
        self.ses = ses_client
        self.sender_email = sender_email
        self.region_name = region_name
    
    def send_report_email(
        self,
        recipients: List[str],
        subject: str,
        html_body: str,
        text_body: Optional[str] = None,
        attachments: Optional[List[Dict[str, Any]]] = None
    ) -> Dict[str, Any]:
        """
        Send report email via SES.
        
        Args:
            recipients: List of recipient email addresses
            subject: Email subject
            html_body: HTML email body
            text_body: Optional plain text body
            attachments: Optional list of attachments
                [{'filename': 'report.pdf', 'content': bytes, 'content_type': 'application/pdf'}]
            
        Returns:
            Dictionary with send results
            
        Raises:
            Exception: If email send fails
        """
        logger.info(f"Sending report email to {len(recipients)} recipients")
        
        if not recipients:
            logger.warning("No recipients specified, skipping email send")
            return {'status': 'skipped', 'reason': 'no_recipients'}
        
        try:
            # If we have attachments, use raw email
            if attachments:
                return self._send_raw_email(
                    recipients, subject, html_body, text_body, attachments
                )
            else:
                return self._send_simple_email(
                    recipients, subject, html_body, text_body
                )
                
        except Exception as e:
            logger.error(f"Failed to send email: {e}", exc_info=True)
            raise
    
    def _send_simple_email(
        self,
        recipients: List[str],
        subject: str,
        html_body: str,
        text_body: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Send simple email without attachments.
        
        Args:
            recipients: List of recipient email addresses
            subject: Email subject
            html_body: HTML email body
            text_body: Optional plain text body
            
        Returns:
            Dictionary with send results
        """
        message = {
            'Subject': {
                'Data': subject,
                'Charset': 'UTF-8'
            },
            'Body': {
                'Html': {
                    'Data': html_body,
                    'Charset': 'UTF-8'
                }
            }
        }
        
        if text_body:
            message['Body']['Text'] = {
                'Data': text_body,
                'Charset': 'UTF-8'
            }
        
        response = self.ses.send_email(
            Source=self.sender_email,
            Destination={
                'ToAddresses': recipients
            },
            Message=message
        )
        
        message_id = response.get('MessageId')
        logger.info(f"Email sent successfully: {message_id}")
        
        return {
            'status': 'sent',
            'message_id': message_id,
            'recipients': recipients,
            'timestamp': datetime.utcnow().isoformat()
        }
    
    def _send_raw_email(
        self,
        recipients: List[str],
        subject: str,
        html_body: str,
        text_body: Optional[str],
        attachments: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """
        Send email with attachments using raw email format.
        
        Args:
            recipients: List of recipient email addresses
            subject: Email subject
            html_body: HTML email body
            text_body: Optional plain text body
            attachments: List of attachments
            
        Returns:
            Dictionary with send results
        """
        from email.mime.multipart import MIMEMultipart
        from email.mime.text import MIMEText
        from email.mime.application import MIMEApplication
        
        # Create message container
        msg = MIMEMultipart('mixed')
        msg['Subject'] = subject
        msg['From'] = self.sender_email
        msg['To'] = ', '.join(recipients)
        
        # Create message body
        msg_body = MIMEMultipart('alternative')
        
        # Add text version if provided
        if text_body:
            text_part = MIMEText(text_body, 'plain', 'utf-8')
            msg_body.attach(text_part)
        
        # Add HTML version
        html_part = MIMEText(html_body, 'html', 'utf-8')
        msg_body.attach(html_part)
        
        msg.attach(msg_body)
        
        # Add attachments
        for attachment in attachments:
            filename = attachment.get('filename', 'attachment')
            content = attachment.get('content', b'')
            content_type = attachment.get('content_type', 'application/octet-stream')
            
            att = MIMEApplication(content)
            att.add_header('Content-Disposition', 'attachment', filename=filename)
            att.add_header('Content-Type', content_type)
            msg.attach(att)
        
        # Send raw email
        response = self.ses.send_raw_email(
            Source=self.sender_email,
            Destinations=recipients,
            RawMessage={
                'Data': msg.as_string()
            }
        )
        
        message_id = response.get('MessageId')
        logger.info(f"Email with attachments sent successfully: {message_id}")
        
        return {
            'status': 'sent',
            'message_id': message_id,
            'recipients': recipients,
            'attachments_count': len(attachments),
            'timestamp': datetime.utcnow().isoformat()
        }
    
    def send_alert_email(
        self,
        recipients: List[str],
        alert_title: str,
        alert_message: str,
        alert_data: Optional[Dict[str, Any]] = None,
        priority: str = 'medium'
    ) -> Dict[str, Any]:
        """
        Send alert email for significant market changes.
        
        Args:
            recipients: List of recipient email addresses
            alert_title: Alert title
            alert_message: Alert message
            alert_data: Optional additional alert data
            priority: Alert priority (low, medium, high)
            
        Returns:
            Dictionary with send results
        """
        from .report_templates import ReportTemplates
        from jinja2 import Template
        
        logger.info(f"Sending {priority} priority alert to {len(recipients)} recipients")
        
        # Determine priority styling
        priority_colors = {
            'low': '#28a745',
            'medium': '#ffc107',
            'high': '#dc3545'
        }
        priority_color = priority_colors.get(priority, '#ffc107')
        
        # Build alert HTML
        alert_html = f"""
        <div style="background: {priority_color}; color: white; padding: 15px; border-radius: 5px; margin: 20px 0;">
            <h2 style="margin: 0 0 10px 0;">⚠️ {alert_title}</h2>
            <p style="margin: 0; font-size: 1.1em;">{alert_message}</p>
        </div>
        """
        
        # Add alert data if provided
        if alert_data:
            alert_html += '<div style="background: #f9f9f9; padding: 15px; border-radius: 5px; margin: 20px 0;">'
            alert_html += '<h3>Alert Details:</h3><ul>'
            for key, value in alert_data.items():
                alert_html += f'<li><strong>{key}:</strong> {value}</li>'
            alert_html += '</ul></div>'
        
        # Get email template
        template_str = ReportTemplates.get_email_template()
        template = Template(template_str)
        
        # Render email
        html_body = template.render(
            title=f"Market Intelligence Alert: {alert_title}",
            content=alert_html
        )
        
        # Send email
        return self.send_report_email(
            recipients=recipients,
            subject=f"[{priority.upper()}] Market Intelligence Alert: {alert_title}",
            html_body=html_body
        )
    
    def manage_recipient_list(
        self,
        action: str,
        email: Optional[str] = None,
        recipient_list: Optional[List[str]] = None
    ) -> List[str]:
        """
        Manage recipient list (add, remove, list).
        
        Note: This is a simple in-memory implementation.
        In production, this should be backed by DynamoDB or similar.
        
        Args:
            action: Action to perform (add, remove, list)
            email: Email address for add/remove actions
            recipient_list: Current recipient list
            
        Returns:
            Updated recipient list
        """
        if recipient_list is None:
            recipient_list = []
        
        if action == 'add' and email:
            if email not in recipient_list:
                recipient_list.append(email)
                logger.info(f"Added recipient: {email}")
        
        elif action == 'remove' and email:
            if email in recipient_list:
                recipient_list.remove(email)
                logger.info(f"Removed recipient: {email}")
        
        elif action == 'list':
            logger.info(f"Current recipients: {len(recipient_list)}")
        
        return recipient_list
    
    def verify_sender_email(self) -> bool:
        """
        Check if sender email is verified in SES.
        
        Returns:
            True if verified, False otherwise
        """
        try:
            response = self.ses.get_identity_verification_attributes(
                Identities=[self.sender_email]
            )
            
            attributes = response.get('VerificationAttributes', {})
            status = attributes.get(self.sender_email, {}).get('VerificationStatus')
            
            is_verified = status == 'Success'
            logger.info(f"Sender email {self.sender_email} verification status: {status}")
            
            return is_verified
            
        except Exception as e:
            logger.error(f"Failed to check sender verification: {e}")
            return False
    
    def get_send_statistics(self) -> Dict[str, Any]:
        """
        Get SES send statistics.
        
        Returns:
            Dictionary with send statistics
        """
        try:
            response = self.ses.get_send_statistics()
            
            data_points = response.get('SendDataPoints', [])
            
            # Calculate totals
            total_sent = sum(dp.get('DeliveryAttempts', 0) for dp in data_points)
            total_bounces = sum(dp.get('Bounces', 0) for dp in data_points)
            total_complaints = sum(dp.get('Complaints', 0) for dp in data_points)
            total_rejects = sum(dp.get('Rejects', 0) for dp in data_points)
            
            stats = {
                'total_sent': total_sent,
                'total_bounces': total_bounces,
                'total_complaints': total_complaints,
                'total_rejects': total_rejects,
                'data_points_count': len(data_points)
            }
            
            logger.info(f"SES statistics: {stats}")
            return stats
            
        except Exception as e:
            logger.error(f"Failed to get send statistics: {e}")
            return {}
