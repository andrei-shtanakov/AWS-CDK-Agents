"""
Report Generator Agent Lambda Handler
Generates and distributes market intelligence reports
"""
import json
import os
import sys
import logging
from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional
import io

# Add parent directory to path for shared imports
parent_path = os.path.join(os.path.dirname(__file__), '..')
if parent_path not in sys.path:
    sys.path.insert(0, parent_path)

from shared.storage import DataStorage, StorageError
from shared.models import (
    Report, ReportSection, ReportSummary, DateRange,
    CompetitorData, Trend, Insight
)

logger = logging.getLogger()
logger.setLevel(logging.INFO)



class ReportGeneratorAgent:
    """
    Report generator agent that compiles market intelligence data
    into formatted reports and distributes them.
    """
    
    def __init__(
        self,
        storage: DataStorage,
        s3_client=None,
        ses_client=None
    ):
        """
        Initialize report generator agent.
        
        Args:
            storage: DataStorage instance for loading data
            s3_client: Optional boto3 S3 client
            ses_client: Optional boto3 SES client
        """
        self.storage = storage
        
        # Initialize AWS clients
        import boto3
        self.s3 = s3_client or boto3.client('s3', region_name=storage.region_name)
        self.ses = ses_client or boto3.client('ses', region_name=storage.region_name)
    
    def query_report_data(
        self,
        start_date: datetime,
        end_date: datetime,
        filters: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        Query all data needed for report generation.
        
        Args:
            start_date: Report start date
            end_date: Report end date
            filters: Optional filters (competitor, topic, etc.)
            
        Returns:
            Dictionary with competitors, trends, and insights
        """
        logger.info(f"Querying report data from {start_date} to {end_date}")
        
        # Query competitors
        competitors = self.storage.query_competitors(
            start_date=start_date,
            end_date=end_date,
            limit=100
        )
        
        # Query trends
        trends = self.storage.query_trends(
            date_range=(start_date, end_date),
            limit=100
        )
        
        # Query insights
        insights = self.storage.query_insights(
            start_date=start_date,
            end_date=end_date,
            limit=100
        )
        
        # Apply filters if provided
        if filters:
            if 'competitor' in filters:
                competitor_filter = filters['competitor']
                competitors = [c for c in competitors if c.competitor_id == competitor_filter]
            
            if 'topic' in filters:
                topic_filter = filters['topic'].lower()
                trends = [t for t in trends if topic_filter in t.topic.lower()]
                insights = [i for i in insights if topic_filter in i.title.lower()]
        
        logger.info(
            f"Retrieved {len(competitors)} competitors, "
            f"{len(trends)} trends, {len(insights)} insights"
        )
        
        return {
            'competitors': competitors,
            'trends': trends,
            'insights': insights
        }
    
    def calculate_summary_stats(
        self,
        data: Dict[str, Any],
        previous_data: Optional[Dict[str, Any]] = None
    ) -> ReportSummary:
        """
        Calculate summary statistics for report.
        
        Args:
            data: Current period data
            previous_data: Optional previous period data for comparison
            
        Returns:
            ReportSummary object
        """
        competitors = data.get('competitors', [])
        trends = data.get('trends', [])
        insights = data.get('insights', [])
        
        # Count new items (if we have previous data)
        new_competitors = len(competitors)
        if previous_data:
            prev_competitor_ids = {c.competitor_id for c in previous_data.get('competitors', [])}
            curr_competitor_ids = {c.competitor_id for c in competitors}
            new_competitors = len(curr_competitor_ids - prev_competitor_ids)
        
        # Count pricing changes
        pricing_changes = 0
        for comp in competitors:
            pricing_changes += len(comp.pricing_changes)
        
        # Count high priority insights (confidence > 80)
        high_priority_alerts = sum(1 for i in insights if i.confidence_score > 80)
        
        return ReportSummary(
            new_competitors_monitored=new_competitors,
            pricing_changes_detected=pricing_changes,
            new_trends_identified=len(trends),
            insights_generated=len(insights),
            high_priority_alerts=high_priority_alerts
        )
    
    def generate_html_report(
        self,
        report_type: str,
        data: Dict[str, Any],
        summary: ReportSummary,
        date_range: DateRange,
        include_charts: bool = True
    ) -> str:
        """
        Generate HTML report content.
        
        Args:
            report_type: Type of report (weekly, monthly, alert)
            data: Report data
            summary: Summary statistics
            date_range: Report date range
            include_charts: Whether to include charts
            
        Returns:
            HTML content string
        """
        from jinja2 import Template
        from .report_templates import ReportTemplates
        from .chart_generator import ChartGenerator
        
        logger.info(f"Generating HTML report: {report_type}")
        
        # Generate charts if requested
        charts = {}
        if include_charts:
            chart_gen = ChartGenerator()
            
            competitors_data = [c.model_dump() for c in data.get('competitors', [])]
            trends_data = [t.model_dump() for t in data.get('trends', [])]
            insights_data = [i.model_dump() for i in data.get('insights', [])]
            
            if competitors_data:
                charts['price_comparison'] = chart_gen.generate_price_comparison_chart(competitors_data)
            
            if trends_data:
                charts['trend_timeline'] = chart_gen.generate_trend_timeline_chart(trends_data)
                charts['category_distribution'] = chart_gen.generate_category_distribution_chart(trends_data)
                charts['sentiment'] = chart_gen.generate_sentiment_chart(trends_data)
            
            if insights_data:
                charts['insight_confidence'] = chart_gen.generate_insight_confidence_chart(insights_data)
        
        # Build content sections
        content_html = self._build_content_sections(
            report_type, data, summary, charts
        )
        
        # Get base template
        template_str = ReportTemplates.get_html_template()
        template = Template(template_str)
        
        # Render template
        html = template.render(
            title=self._get_report_title(report_type, date_range),
            report_type=report_type.capitalize(),
            date_range_start=date_range.start.strftime('%Y-%m-%d'),
            date_range_end=date_range.end.strftime('%Y-%m-%d'),
            generated_at=datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S UTC'),
            content=content_html
        )
        
        return html
    
    def _get_report_title(self, report_type: str, date_range: DateRange) -> str:
        """Generate report title"""
        if report_type == 'weekly':
            week_num = date_range.end.isocalendar()[1]
            return f"Weekly Market Intelligence Report - Week {week_num}, {date_range.end.year}"
        elif report_type == 'monthly':
            return f"Monthly Market Intelligence Report - {date_range.end.strftime('%B %Y')}"
        elif report_type == 'alert':
            return "Market Intelligence Alert"
        else:
            return f"Market Intelligence Report - {report_type.capitalize()}"
    
    def _build_content_sections(
        self,
        report_type: str,
        data: Dict[str, Any],
        summary: ReportSummary,
        charts: Dict[str, str]
    ) -> str:
        """Build HTML content sections"""
        from jinja2 import Template
        
        html_parts = []
        
        # Summary section
        html_parts.append(self._build_summary_section(summary))
        
        # Competitor section
        if data.get('competitors'):
            html_parts.append(self._build_competitor_section(
                data['competitors'], charts.get('price_comparison')
            ))
        
        # Trends section
        if data.get('trends'):
            html_parts.append(self._build_trends_section(
                data['trends'],
                charts.get('trend_timeline'),
                charts.get('category_distribution'),
                charts.get('sentiment')
            ))
        
        # Insights section
        if data.get('insights'):
            html_parts.append(self._build_insights_section(
                data['insights'], charts.get('insight_confidence')
            ))
        
        return '\n'.join(html_parts)
    
    def _build_summary_section(self, summary: ReportSummary) -> str:
        """Build summary statistics section"""
        return f"""
        <div class="summary">
            <h2>Executive Summary</h2>
            <div class="stats">
                <div class="stat-card">
                    <div class="label">New Competitors</div>
                    <div class="number">{summary.new_competitors_monitored}</div>
                </div>
                <div class="stat-card">
                    <div class="label">Pricing Changes</div>
                    <div class="number">{summary.pricing_changes_detected}</div>
                </div>
                <div class="stat-card">
                    <div class="label">New Trends</div>
                    <div class="number">{summary.new_trends_identified}</div>
                </div>
                <div class="stat-card">
                    <div class="label">Insights Generated</div>
                    <div class="number">{summary.insights_generated}</div>
                </div>
                <div class="stat-card">
                    <div class="label">High Priority Alerts</div>
                    <div class="number">{summary.high_priority_alerts}</div>
                </div>
            </div>
        </div>
        """
    
    def _build_competitor_section(
        self,
        competitors: List[CompetitorData],
        chart: Optional[str] = None
    ) -> str:
        """Build competitor analysis section"""
        html = '<div class="section"><h2>Competitor Analysis</h2>'
        
        if chart:
            html += f'<div class="chart-container"><img src="{chart}" alt="Price Comparison Chart"></div>'
        
        # Show top competitors
        for comp in competitors[:10]:
            pricing_badge = ''
            if comp.pricing_changes:
                pricing_badge = f'<span class="badge badge-info">{len(comp.pricing_changes)} price changes</span>'
            
            html += f"""
            <div class="item">
                <h4>{comp.name} {pricing_badge}</h4>
                <p><strong>Products:</strong> {len(comp.products)}</p>
                <p><strong>Last Updated:</strong> {comp.snapshot_timestamp.strftime('%Y-%m-%d %H:%M')}</p>
            </div>
            """
        
        html += '</div>'
        return html
    
    def _build_trends_section(
        self,
        trends: List[Trend],
        timeline_chart: Optional[str] = None,
        category_chart: Optional[str] = None,
        sentiment_chart: Optional[str] = None
    ) -> str:
        """Build trends section"""
        html = '<div class="section"><h2>Market Trends</h2>'
        
        if timeline_chart:
            html += f'<div class="chart-container"><img src="{timeline_chart}" alt="Trend Timeline"></div>'
        
        if category_chart:
            html += f'<div class="chart-container"><img src="{category_chart}" alt="Category Distribution"></div>'
        
        if sentiment_chart:
            html += f'<div class="chart-container"><img src="{sentiment_chart}" alt="Sentiment Analysis"></div>'
        
        # Show top trends
        sorted_trends = sorted(trends, key=lambda t: t.mention_count, reverse=True)
        for trend in sorted_trends[:10]:
            sentiment_class = 'high' if trend.sentiment_score > 0.7 else 'medium' if trend.sentiment_score > 0.4 else 'low'
            
            html += f"""
            <div class="item">
                <h4>{trend.topic} <span class="badge badge-{sentiment_class}">Sentiment: {trend.sentiment_score:.2f}</span></h4>
                <p><strong>Category:</strong> {trend.category}</p>
                <p><strong>Mentions:</strong> {trend.mention_count} | <strong>Growth:</strong> {trend.growth_rate:.1%}</p>
                <p><strong>Keywords:</strong> {', '.join(trend.related_keywords[:5])}</p>
            </div>
            """
        
        html += '</div>'
        return html
    
    def _build_insights_section(
        self,
        insights: List[Insight],
        chart: Optional[str] = None
    ) -> str:
        """Build insights and recommendations section"""
        html = '<div class="section"><h2>AI-Generated Insights & Recommendations</h2>'
        
        if chart:
            html += f'<div class="chart-container"><img src="{chart}" alt="Insight Confidence Distribution"></div>'
        
        # Show top insights
        sorted_insights = sorted(insights, key=lambda i: i.confidence_score, reverse=True)
        for insight in sorted_insights[:10]:
            confidence_class = 'high' if insight.confidence_score > 80 else 'medium' if insight.confidence_score > 60 else 'low'
            
            html += f"""
            <div class="item">
                <h4>{insight.title} <span class="badge badge-{confidence_class}">Confidence: {insight.confidence_score}</span></h4>
                <p>{insight.description[:300]}...</p>
                <p><strong>Target Market:</strong> {insight.target_market.segment}, Ages {insight.target_market.age_group}</p>
                <p><strong>Market Size:</strong> €{insight.market_size_estimate.value:,.0f} {insight.market_size_estimate.timeframe}</p>
                {self._format_recommendations(insight.recommendations[:3])}
            </div>
            """
        
        html += '</div>'
        return html
    
    def _format_recommendations(self, recommendations) -> str:
        """Format recommendations list"""
        if not recommendations:
            return ''
        
        html = '<p><strong>Key Recommendations:</strong></p><ul>'
        for rec in recommendations:
            html += f'<li>{rec.action} (Priority: {rec.priority})</li>'
        html += '</ul>'
        return html
    
    def generate_pdf_report(self, html_content: str) -> bytes:
        """
        Generate PDF from HTML content.
        
        Args:
            html_content: HTML content string
            
        Returns:
            PDF bytes
        """
        try:
            from weasyprint import HTML
            logger.info("Generating PDF report")
            pdf_bytes = HTML(string=html_content).write_pdf()
            return pdf_bytes
        except ImportError:
            logger.warning("WeasyPrint not available, PDF generation skipped")
            return b''
        except Exception as e:
            logger.error(f"Error generating PDF: {e}", exc_info=True)
            return b''
    
    def store_report_to_s3(
        self,
        report_id: str,
        html_content: str,
        pdf_content: Optional[bytes] = None
    ) -> Dict[str, str]:
        """
        Store report files to S3.
        
        Args:
            report_id: Report identifier
            html_content: HTML content
            pdf_content: Optional PDF content
            
        Returns:
            Dictionary with S3 keys
        """
        logger.info(f"Storing report {report_id} to S3")
        
        keys = {}
        
        # Store HTML
        html_key = f"reports/{report_id}.html"
        self.s3.put_object(
            Bucket=self.storage.s3_bucket_name,
            Key=html_key,
            Body=html_content.encode('utf-8'),
            ContentType='text/html'
        )
        keys['html'] = html_key
        logger.info(f"Stored HTML report: {html_key}")
        
        # Store PDF if available
        if pdf_content:
            pdf_key = f"reports/{report_id}.pdf"
            self.s3.put_object(
                Bucket=self.storage.s3_bucket_name,
                Key=pdf_key,
                Body=pdf_content,
                ContentType='application/pdf'
            )
            keys['pdf'] = pdf_key
            logger.info(f"Stored PDF report: {pdf_key}")
        
        return keys
    
    def generate_custom_report(
        self,
        title: str,
        date_range: DateRange,
        filters: Dict[str, Any],
        output_formats: List[str] = ['html', 'pdf'],
        include_charts: bool = True
    ) -> Dict[str, Any]:
        """
        Generate custom report with flexible filtering and output formats.
        
        Args:
            title: Custom report title
            date_range: Report date range
            filters: Filters to apply (competitor, topic, category, etc.)
            output_formats: List of output formats ('html', 'pdf', 'json', 'csv')
            include_charts: Whether to include charts
            
        Returns:
            Dictionary with report outputs
        """
        logger.info(f"Generating custom report: {title}")
        
        # Query data with filters
        data = self.query_report_data(
            date_range.start,
            date_range.end,
            filters
        )
        
        # Calculate summary
        summary = self.calculate_summary_stats(data)
        
        outputs = {}
        
        # Generate HTML if requested
        if 'html' in output_formats:
            html_content = self.generate_html_report(
                'custom', data, summary, date_range, include_charts
            )
            outputs['html'] = html_content
        
        # Generate PDF if requested
        if 'pdf' in output_formats:
            if 'html' not in outputs:
                html_content = self.generate_html_report(
                    'custom', data, summary, date_range, include_charts
                )
            else:
                html_content = outputs['html']
            
            pdf_content = self.generate_pdf_report(html_content)
            outputs['pdf'] = pdf_content
        
        # Generate JSON if requested
        if 'json' in output_formats:
            import json
            json_data = {
                'title': title,
                'date_range': {
                    'start': date_range.start.isoformat(),
                    'end': date_range.end.isoformat()
                },
                'summary': summary.model_dump(),
                'competitors': [c.model_dump() for c in data.get('competitors', [])],
                'trends': [t.model_dump() for t in data.get('trends', [])],
                'insights': [i.model_dump() for i in data.get('insights', [])]
            }
            outputs['json'] = json.dumps(json_data, default=str, indent=2)
        
        # Generate CSV if requested
        if 'csv' in output_formats:
            csv_content = self._generate_csv_export(data)
            outputs['csv'] = csv_content
        
        # Create report ID
        report_id = f"custom_{date_range.end.strftime('%Y_%m_%d_%H%M%S')}"
        
        # Store outputs to S3
        s3_keys = {}
        for format_type, content in outputs.items():
            if format_type in ['html', 'pdf', 'json', 'csv']:
                key = f"reports/{report_id}.{format_type}"
                
                if isinstance(content, bytes):
                    body = content
                else:
                    body = content.encode('utf-8')
                
                content_types = {
                    'html': 'text/html',
                    'pdf': 'application/pdf',
                    'json': 'application/json',
                    'csv': 'text/csv'
                }
                
                self.s3.put_object(
                    Bucket=self.storage.s3_bucket_name,
                    Key=key,
                    Body=body,
                    ContentType=content_types.get(format_type, 'application/octet-stream')
                )
                s3_keys[format_type] = key
        
        # Create and save report metadata
        report = Report(
            report_id=report_id,
            report_type='custom',
            title=title,
            date_range=date_range,
            generated_at=datetime.utcnow(),
            generated_by="report_generator_agent_v1",
            recipients=[],
            delivery_status="generated",
            s3_html_key=s3_keys.get('html'),
            s3_pdf_key=s3_keys.get('pdf'),
            summary=summary,
            sections=[
                ReportSection(
                    title="Custom Report",
                    content_preview=f"Custom report with filters: {filters}"
                )
            ]
        )
        
        self.storage.save_report(report)
        
        logger.info(f"Custom report generated: {report_id}")
        
        return {
            'report_id': report_id,
            'title': title,
            's3_keys': s3_keys,
            'summary': summary.model_dump(),
            'formats': list(outputs.keys())
        }
    
    def _generate_csv_export(self, data: Dict[str, Any]) -> str:
        """
        Generate CSV export of report data.
        
        Args:
            data: Report data
            
        Returns:
            CSV content string
        """
        import csv
        import io
        
        output = io.StringIO()
        
        # Export competitors
        if data.get('competitors'):
            output.write("# Competitors\n")
            writer = csv.writer(output)
            writer.writerow(['Competitor ID', 'Name', 'Website', 'Products Count', 'Snapshot Time'])
            
            for comp in data['competitors']:
                writer.writerow([
                    comp.competitor_id,
                    comp.name,
                    comp.website,
                    len(comp.products),
                    comp.snapshot_timestamp.isoformat()
                ])
            output.write("\n")
        
        # Export trends
        if data.get('trends'):
            output.write("# Trends\n")
            writer = csv.writer(output)
            writer.writerow(['Trend ID', 'Topic', 'Category', 'Mentions', 'Growth Rate', 'Sentiment'])
            
            for trend in data['trends']:
                writer.writerow([
                    trend.trend_id,
                    trend.topic,
                    trend.category,
                    trend.mention_count,
                    f"{trend.growth_rate:.2%}",
                    f"{trend.sentiment_score:.2f}"
                ])
            output.write("\n")
        
        # Export insights
        if data.get('insights'):
            output.write("# Insights\n")
            writer = csv.writer(output)
            writer.writerow(['Insight ID', 'Title', 'Type', 'Confidence', 'Market Size', 'Target Market'])
            
            for insight in data['insights']:
                writer.writerow([
                    insight.insight_id,
                    insight.title,
                    insight.type,
                    insight.confidence_score,
                    f"€{insight.market_size_estimate.value:,.0f}",
                    insight.target_market.segment
                ])
        
        return output.getvalue()
    
    def detect_and_send_alerts(
        self,
        data: Dict[str, Any],
        recipients: List[str]
    ) -> Dict[str, Any]:
        """
        Detect significant market changes and send alert emails.
        
        Args:
            data: Market data (competitors, trends, insights)
            recipients: List of recipient email addresses
            
        Returns:
            Dictionary with alert results
        """
        from .alert_detector import AlertDetector
        from .email_distributor import EmailDistributor
        
        logger.info("Detecting and sending market alerts")
        
        # Initialize alert detector
        detector = AlertDetector()
        
        # Detect alerts
        alerts = detector.detect_alerts(
            competitors=data.get('competitors', []),
            trends=data.get('trends', []),
            insights=data.get('insights', [])
        )
        
        if not alerts:
            logger.info("No alerts detected")
            return {'status': 'no_alerts', 'count': 0}
        
        # Prioritize alerts
        prioritized_alerts = detector.prioritize_alerts(alerts)
        
        # Get sender email from environment
        sender_email = os.environ.get('SENDER_EMAIL', 'noreply@buildlearn.com')
        
        # Initialize email distributor
        distributor = EmailDistributor(
            ses_client=self.ses,
            sender_email=sender_email,
            region_name=self.storage.region_name
        )
        
        # Send alerts (group by priority)
        sent_count = 0
        for alert in prioritized_alerts:
            try:
                result = distributor.send_alert_email(
                    recipients=recipients,
                    alert_title=alert['title'],
                    alert_message=alert['message'],
                    alert_data=alert.get('data'),
                    priority=alert.get('priority', 'medium')
                )
                
                if result.get('status') == 'sent':
                    sent_count += 1
                    
            except Exception as e:
                logger.error(f"Failed to send alert: {e}", exc_info=True)
        
        logger.info(f"Sent {sent_count} of {len(alerts)} alerts")
        
        return {
            'status': 'sent',
            'alerts_detected': len(alerts),
            'alerts_sent': sent_count,
            'high_priority_count': sum(1 for a in alerts if a.get('priority') == 'high')
        }
    
    def send_report_email(
        self,
        report: Report,
        recipients: List[str],
        include_pdf_attachment: bool = True
    ) -> Dict[str, Any]:
        """
        Send report via email.
        
        Args:
            report: Report object
            recipients: List of recipient email addresses
            include_pdf_attachment: Whether to attach PDF
            
        Returns:
            Dictionary with send results
        """
        from .email_distributor import EmailDistributor
        from .report_templates import ReportTemplates
        from jinja2 import Template
        
        logger.info(f"Sending report {report.report_id} to {len(recipients)} recipients")
        
        # Get sender email from environment
        sender_email = os.environ.get('SENDER_EMAIL', 'noreply@buildlearn.com')
        
        # Initialize email distributor
        distributor = EmailDistributor(
            ses_client=self.ses,
            sender_email=sender_email,
            region_name=self.storage.region_name
        )
        
        # Build email content
        email_template = ReportTemplates.get_email_template()
        template = Template(email_template)
        
        # Create summary content for email
        summary_html = f"""
        <h2>Report Summary</h2>
        <ul>
            <li><strong>New Competitors Monitored:</strong> {report.summary.new_competitors_monitored}</li>
            <li><strong>Pricing Changes Detected:</strong> {report.summary.pricing_changes_detected}</li>
            <li><strong>New Trends Identified:</strong> {report.summary.new_trends_identified}</li>
            <li><strong>Insights Generated:</strong> {report.summary.insights_generated}</li>
            <li><strong>High Priority Alerts:</strong> {report.summary.high_priority_alerts}</li>
        </ul>
        <p>The full report is available as an attachment or can be accessed from the dashboard.</p>
        """
        
        html_body = template.render(
            title=report.title,
            content=summary_html
        )
        
        # Prepare attachments
        attachments = []
        if include_pdf_attachment and report.s3_pdf_key:
            try:
                # Download PDF from S3
                pdf_response = self.s3.get_object(
                    Bucket=self.storage.s3_bucket_name,
                    Key=report.s3_pdf_key
                )
                pdf_content = pdf_response['Body'].read()
                
                attachments.append({
                    'filename': f"{report.report_id}.pdf",
                    'content': pdf_content,
                    'content_type': 'application/pdf'
                })
            except Exception as e:
                logger.warning(f"Failed to attach PDF: {e}")
        
        # Send email
        result = distributor.send_report_email(
            recipients=recipients,
            subject=report.title,
            html_body=html_body,
            attachments=attachments if attachments else None
        )
        
        # Update report delivery status
        report.delivery_status = 'sent'
        report.recipients = recipients
        self.storage.save_report(report)
        
        return result
    
    def generate_report(
        self,
        report_type: str,
        date_range: DateRange,
        filters: Optional[Dict[str, Any]] = None,
        include_charts: bool = True,
        generate_pdf: bool = True
    ) -> Report:
        """
        Generate complete report.
        
        Args:
            report_type: Type of report (weekly, monthly, alert, custom)
            date_range: Report date range
            filters: Optional filters
            include_charts: Whether to include charts
            generate_pdf: Whether to generate PDF version
            
        Returns:
            Report object
        """
        logger.info(f"Generating {report_type} report for {date_range.start} to {date_range.end}")
        
        # Query data
        data = self.query_report_data(
            date_range.start,
            date_range.end,
            filters
        )
        
        # Calculate summary
        summary = self.calculate_summary_stats(data)
        
        # Generate HTML
        html_content = self.generate_html_report(
            report_type, data, summary, date_range, include_charts
        )
        
        # Generate PDF if requested
        pdf_content = None
        if generate_pdf:
            pdf_content = self.generate_pdf_report(html_content)
        
        # Create report ID
        report_id = f"{report_type}_{date_range.end.strftime('%Y_%m_%d_%H%M%S')}"
        
        # Store to S3
        s3_keys = self.store_report_to_s3(report_id, html_content, pdf_content)
        
        # Create report sections for metadata
        sections = [
            ReportSection(title="Executive Summary", content_preview="Summary statistics and key metrics"),
            ReportSection(title="Competitor Analysis", content_preview=f"Analysis of {len(data['competitors'])} competitors"),
            ReportSection(title="Market Trends", content_preview=f"Identified {len(data['trends'])} market trends"),
            ReportSection(title="AI Insights", content_preview=f"Generated {len(data['insights'])} actionable insights")
        ]
        
        # Create Report object
        report = Report(
            report_id=report_id,
            report_type=report_type,
            title=self._get_report_title(report_type, date_range),
            date_range=date_range,
            generated_at=datetime.utcnow(),
            generated_by="report_generator_agent_v1",
            recipients=[],
            delivery_status="generated",
            s3_html_key=s3_keys.get('html'),
            s3_pdf_key=s3_keys.get('pdf'),
            summary=summary,
            sections=sections
        )
        
        # Store report metadata
        self.storage.save_report(report)
        
        logger.info(f"Report generated and stored: {report_id}")
        
        return report


def validate_input(event: Dict[str, Any]) -> Dict[str, Any]:
    """
    Validate and parse input event.
    
    Args:
        event: Lambda event
        
    Returns:
        Validated input dictionary
        
    Raises:
        ValueError: If input is invalid
    """
    report_type = event.get('report_type', 'weekly')
    
    valid_types = ['weekly', 'monthly', 'alert', 'custom']
    if report_type not in valid_types:
        raise ValueError(
            f"Invalid report_type: {report_type}. "
            f"Must be one of: {', '.join(valid_types)}"
        )
    
    # Parse date range
    date_range_data = event.get('date_range', {})
    if 'start' in date_range_data and 'end' in date_range_data:
        start = datetime.fromisoformat(date_range_data['start'].replace('Z', '+00:00'))
        end = datetime.fromisoformat(date_range_data['end'].replace('Z', '+00:00'))
    else:
        # Default to last week
        end = datetime.utcnow()
        start = end - timedelta(days=7)
    
    date_range = DateRange(start=start, end=end)
    
    # Validate output formats for custom reports
    output_formats = event.get('output_formats', ['html', 'pdf'])
    valid_formats = ['html', 'pdf', 'json', 'csv']
    for fmt in output_formats:
        if fmt not in valid_formats:
            raise ValueError(
                f"Invalid output format: {fmt}. "
                f"Must be one of: {', '.join(valid_formats)}"
            )
    
    return {
        'report_type': report_type,
        'date_range': date_range,
        'filters': event.get('filters', {}),
        'include_charts': event.get('include_charts', True),
        'generate_pdf': event.get('generate_pdf', True),
        'recipients': event.get('recipients', []),
        'send_alerts': event.get('send_alerts', False),
        'output_formats': output_formats,
        'custom_title': event.get('title')
    }


def handler(event, context):
    """
    Lambda handler for report generation.
    
    Args:
        event: Lambda event containing report configuration
            {
                "report_type": "weekly|monthly|alert|custom",
                "date_range": {
                    "start": "2025-11-19T00:00:00Z",
                    "end": "2025-11-26T00:00:00Z"
                },
                "filters": {
                    "competitor": "optional_competitor_id",
                    "topic": "optional_topic"
                },
                "include_charts": true,
                "generate_pdf": true,
                "recipients": ["email@example.com"]
            }
        context: Lambda context
        
    Returns:
        Response with report generation status
    """
    logger.info(f"Report Generator Agent started: {json.dumps(event, default=str)}")
    
    # Environment variables
    data_bucket = os.environ.get('DATA_BUCKET', 'buildlearn-market-intelligence')
    dynamodb_table = os.environ.get('DYNAMODB_TABLE', 'market-intelligence')
    region = os.environ.get('AWS_REGION', 'eu-central-1')
    
    try:
        # Validate input
        validated_input = validate_input(event)
        
        # Initialize services
        storage = DataStorage(
            dynamodb_table_name=dynamodb_table,
            s3_bucket_name=data_bucket,
            region_name=region
        )
        
        agent = ReportGeneratorAgent(storage=storage)
        
        # Generate report (custom or standard)
        if validated_input['report_type'] == 'custom':
            # Use custom report generation with multiple output formats
            custom_title = validated_input.get('custom_title') or 'Custom Market Intelligence Report'
            custom_result = agent.generate_custom_report(
                title=custom_title,
                date_range=validated_input['date_range'],
                filters=validated_input['filters'],
                output_formats=validated_input['output_formats'],
                include_charts=validated_input['include_charts']
            )
            
            # Create a Report object for consistency
            report = Report(
                report_id=custom_result['report_id'],
                report_type='custom',
                title=custom_result['title'],
                date_range=validated_input['date_range'],
                generated_at=datetime.utcnow(),
                generated_by="report_generator_agent_v1",
                recipients=[],
                delivery_status="generated",
                s3_html_key=custom_result['s3_keys'].get('html'),
                s3_pdf_key=custom_result['s3_keys'].get('pdf'),
                summary=ReportSummary(**custom_result['summary']),
                sections=[]
            )
        else:
            # Standard report generation
            report = agent.generate_report(
                report_type=validated_input['report_type'],
                date_range=validated_input['date_range'],
                filters=validated_input['filters'],
                include_charts=validated_input['include_charts'],
                generate_pdf=validated_input['generate_pdf']
            )
        
        # Send alerts if requested
        alert_result = None
        if validated_input.get('send_alerts') and validated_input['recipients']:
            try:
                # Query data for alert detection
                data = agent.query_report_data(
                    validated_input['date_range'].start,
                    validated_input['date_range'].end,
                    validated_input['filters']
                )
                
                alert_result = agent.detect_and_send_alerts(
                    data=data,
                    recipients=validated_input['recipients']
                )
            except Exception as e:
                logger.error(f"Failed to send alerts: {e}", exc_info=True)
                alert_result = {'status': 'failed', 'error': str(e)}
        
        # Send email if recipients specified
        email_result = None
        if validated_input['recipients']:
            try:
                email_result = agent.send_report_email(
                    report=report,
                    recipients=validated_input['recipients'],
                    include_pdf_attachment=validated_input['generate_pdf']
                )
            except Exception as e:
                logger.error(f"Failed to send report email: {e}", exc_info=True)
                email_result = {'status': 'failed', 'error': str(e)}
        
        # Prepare response
        response = {
            'status': 'success',
            'timestamp': datetime.utcnow().isoformat(),
            'report': {
                'report_id': report.report_id,
                'report_type': report.report_type,
                'title': report.title,
                's3_html_key': report.s3_html_key,
                's3_pdf_key': report.s3_pdf_key,
                'summary': report.summary.model_dump(),
                'delivery_status': report.delivery_status
            }
        }
        
        if email_result:
            response['email'] = email_result
        
        if alert_result:
            response['alerts'] = alert_result
        
        logger.info(f"Report generation completed: {json.dumps(response, default=str)}")
        
        return {
            'statusCode': 200,
            'body': json.dumps(response, default=str)
        }
        
    except ValueError as e:
        logger.error(f"Invalid input: {str(e)}")
        return {
            'statusCode': 400,
            'body': json.dumps({
                'status': 'error',
                'error': f"Invalid input: {str(e)}"
            })
        }
    
    except Exception as e:
        logger.error(f"Error in report generation: {str(e)}", exc_info=True)
        return {
            'statusCode': 500,
            'body': json.dumps({
                'status': 'error',
                'error': str(e)
            })
        }
