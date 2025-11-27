"""
Alert Detection for Significant Market Changes
"""
import logging
from typing import List, Dict, Any, Optional, Tuple
from datetime import datetime, timedelta

logger = logging.getLogger()
logger.setLevel(logging.INFO)


class AlertDetector:
    """
    Detects significant market changes that warrant alerts.
    """
    
    def __init__(
        self,
        price_change_threshold: float = 10.0,
        trend_growth_threshold: float = 50.0,
        high_confidence_threshold: int = 85
    ):
        """
        Initialize alert detector.
        
        Args:
            price_change_threshold: Percentage change to trigger price alert
            trend_growth_threshold: Percentage growth to trigger trend alert
            high_confidence_threshold: Confidence score for insight alerts
        """
        self.price_change_threshold = price_change_threshold
        self.trend_growth_threshold = trend_growth_threshold
        self.high_confidence_threshold = high_confidence_threshold
    
    def detect_alerts(
        self,
        competitors: List[Any],
        trends: List[Any],
        insights: List[Any]
    ) -> List[Dict[str, Any]]:
        """
        Detect all types of alerts from market data.
        
        Args:
            competitors: List of CompetitorData objects
            trends: List of Trend objects
            insights: List of Insight objects
            
        Returns:
            List of alert dictionaries
        """
        logger.info("Detecting market alerts")
        
        alerts = []
        
        # Detect price change alerts
        price_alerts = self.detect_price_change_alerts(competitors)
        alerts.extend(price_alerts)
        
        # Detect trend alerts
        trend_alerts = self.detect_trend_alerts(trends)
        alerts.extend(trend_alerts)
        
        # Detect high-confidence insight alerts
        insight_alerts = self.detect_insight_alerts(insights)
        alerts.extend(insight_alerts)
        
        # Detect new competitor alerts
        new_competitor_alerts = self.detect_new_competitor_alerts(competitors)
        alerts.extend(new_competitor_alerts)
        
        logger.info(f"Detected {len(alerts)} total alerts")
        
        return alerts
    
    def detect_price_change_alerts(
        self,
        competitors: List[Any]
    ) -> List[Dict[str, Any]]:
        """
        Detect significant price changes.
        
        Args:
            competitors: List of CompetitorData objects
            
        Returns:
            List of price change alerts
        """
        alerts = []
        
        for competitor in competitors:
            for price_change in competitor.pricing_changes:
                change_percent = abs(price_change.change_percent)
                
                if change_percent >= self.price_change_threshold:
                    direction = 'increased' if price_change.change_percent > 0 else 'decreased'
                    
                    alert = {
                        'type': 'price_change',
                        'priority': 'high' if change_percent > 20 else 'medium',
                        'title': f"{competitor.name} Price Change Alert",
                        'message': (
                            f"{competitor.name} has {direction} the price of "
                            f"{price_change.product_id} by {change_percent:.1f}% "
                            f"(from €{price_change.old_price:.2f} to €{price_change.new_price:.2f})"
                        ),
                        'data': {
                            'competitor': competitor.name,
                            'competitor_id': competitor.competitor_id,
                            'product_id': price_change.product_id,
                            'old_price': price_change.old_price,
                            'new_price': price_change.new_price,
                            'change_percent': price_change.change_percent,
                            'change_date': price_change.change_date.isoformat()
                        },
                        'timestamp': datetime.utcnow()
                    }
                    
                    alerts.append(alert)
                    logger.info(f"Price change alert: {alert['message']}")
        
        return alerts
    
    def detect_trend_alerts(
        self,
        trends: List[Any]
    ) -> List[Dict[str, Any]]:
        """
        Detect rapidly growing trends.
        
        Args:
            trends: List of Trend objects
            
        Returns:
            List of trend alerts
        """
        alerts = []
        
        for trend in trends:
            growth_rate_percent = trend.growth_rate * 100
            
            if growth_rate_percent >= self.trend_growth_threshold:
                alert = {
                    'type': 'trend_growth',
                    'priority': 'high' if growth_rate_percent > 100 else 'medium',
                    'title': f"Rapid Trend Growth: {trend.topic}",
                    'message': (
                        f"The trend '{trend.topic}' is experiencing rapid growth "
                        f"with {growth_rate_percent:.1f}% increase and "
                        f"{trend.mention_count:,} mentions"
                    ),
                    'data': {
                        'trend_id': trend.trend_id,
                        'topic': trend.topic,
                        'category': trend.category,
                        'growth_rate': trend.growth_rate,
                        'mention_count': trend.mention_count,
                        'sentiment_score': trend.sentiment_score,
                        'keywords': trend.related_keywords[:5]
                    },
                    'timestamp': datetime.utcnow()
                }
                
                alerts.append(alert)
                logger.info(f"Trend growth alert: {alert['message']}")
        
        return alerts
    
    def detect_insight_alerts(
        self,
        insights: List[Any]
    ) -> List[Dict[str, Any]]:
        """
        Detect high-confidence insights.
        
        Args:
            insights: List of Insight objects
            
        Returns:
            List of insight alerts
        """
        alerts = []
        
        for insight in insights:
            if insight.confidence_score >= self.high_confidence_threshold:
                alert = {
                    'type': 'high_confidence_insight',
                    'priority': 'high',
                    'title': f"High-Confidence Opportunity: {insight.title}",
                    'message': (
                        f"AI has identified a high-confidence opportunity "
                        f"(score: {insight.confidence_score}/100): {insight.title}"
                    ),
                    'data': {
                        'insight_id': insight.insight_id,
                        'title': insight.title,
                        'description': insight.description[:200],
                        'confidence_score': insight.confidence_score,
                        'market_size': insight.market_size_estimate.value,
                        'target_market': insight.target_market.segment,
                        'recommendations_count': len(insight.recommendations)
                    },
                    'timestamp': datetime.utcnow()
                }
                
                alerts.append(alert)
                logger.info(f"High-confidence insight alert: {alert['message']}")
        
        return alerts
    
    def detect_new_competitor_alerts(
        self,
        competitors: List[Any],
        lookback_days: int = 7
    ) -> List[Dict[str, Any]]:
        """
        Detect newly monitored competitors.
        
        Args:
            competitors: List of CompetitorData objects
            lookback_days: Days to look back for "new" competitors
            
        Returns:
            List of new competitor alerts
        """
        alerts = []
        cutoff_date = datetime.utcnow() - timedelta(days=lookback_days)
        
        for competitor in competitors:
            # Check if this is a recent snapshot
            if competitor.snapshot_timestamp >= cutoff_date:
                # Check if this appears to be first snapshot (simple heuristic)
                if not competitor.pricing_changes:
                    alert = {
                        'type': 'new_competitor',
                        'priority': 'medium',
                        'title': f"New Competitor Monitored: {competitor.name}",
                        'message': (
                            f"Started monitoring {competitor.name} with "
                            f"{len(competitor.products)} products"
                        ),
                        'data': {
                            'competitor_id': competitor.competitor_id,
                            'name': competitor.name,
                            'website': competitor.website,
                            'products_count': len(competitor.products),
                            'first_seen': competitor.snapshot_timestamp.isoformat()
                        },
                        'timestamp': datetime.utcnow()
                    }
                    
                    alerts.append(alert)
                    logger.info(f"New competitor alert: {alert['message']}")
        
        return alerts
    
    def prioritize_alerts(
        self,
        alerts: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """
        Sort alerts by priority and timestamp.
        
        Args:
            alerts: List of alert dictionaries
            
        Returns:
            Sorted list of alerts (high priority first, then by timestamp)
        """
        priority_order = {'high': 0, 'medium': 1, 'low': 2}
        
        sorted_alerts = sorted(
            alerts,
            key=lambda a: (
                priority_order.get(a.get('priority', 'low'), 2),
                -(a.get('timestamp', datetime.min).timestamp())  # Negative for descending timestamp
            )
        )
        
        return sorted_alerts
    
    def should_send_alert(
        self,
        alert: Dict[str, Any],
        recent_alerts: Optional[List[Dict[str, Any]]] = None,
        cooldown_hours: int = 24
    ) -> bool:
        """
        Determine if an alert should be sent based on cooldown period.
        
        Args:
            alert: Alert to check
            recent_alerts: List of recently sent alerts
            cooldown_hours: Hours to wait before sending similar alert
            
        Returns:
            True if alert should be sent, False otherwise
        """
        if not recent_alerts:
            return True
        
        alert_type = alert.get('type')
        alert_data = alert.get('data', {})
        cutoff_time = datetime.utcnow() - timedelta(hours=cooldown_hours)
        
        # Check for similar recent alerts
        for recent in recent_alerts:
            if recent.get('type') != alert_type:
                continue
            
            recent_time = recent.get('timestamp', datetime.min)
            if recent_time < cutoff_time:
                continue
            
            # Check if it's the same subject
            recent_data = recent.get('data', {})
            
            if alert_type == 'price_change':
                if (recent_data.get('competitor_id') == alert_data.get('competitor_id') and
                    recent_data.get('product_id') == alert_data.get('product_id')):
                    logger.info(f"Skipping duplicate price change alert (cooldown)")
                    return False
            
            elif alert_type == 'trend_growth':
                if recent_data.get('trend_id') == alert_data.get('trend_id'):
                    logger.info(f"Skipping duplicate trend alert (cooldown)")
                    return False
            
            elif alert_type == 'high_confidence_insight':
                if recent_data.get('insight_id') == alert_data.get('insight_id'):
                    logger.info(f"Skipping duplicate insight alert (cooldown)")
                    return False
        
        return True
    
    def format_alert_summary(
        self,
        alerts: List[Dict[str, Any]]
    ) -> str:
        """
        Format alerts into a summary string.
        
        Args:
            alerts: List of alert dictionaries
            
        Returns:
            Formatted summary string
        """
        if not alerts:
            return "No significant market changes detected."
        
        summary_parts = [f"Detected {len(alerts)} significant market changes:\n"]
        
        # Group by type
        by_type = {}
        for alert in alerts:
            alert_type = alert.get('type', 'unknown')
            if alert_type not in by_type:
                by_type[alert_type] = []
            by_type[alert_type].append(alert)
        
        # Format each type
        type_names = {
            'price_change': 'Price Changes',
            'trend_growth': 'Rapid Trend Growth',
            'high_confidence_insight': 'High-Confidence Opportunities',
            'new_competitor': 'New Competitors'
        }
        
        for alert_type, type_alerts in by_type.items():
            type_name = type_names.get(alert_type, alert_type.replace('_', ' ').title())
            summary_parts.append(f"\n{type_name} ({len(type_alerts)}):")
            
            for alert in type_alerts[:5]:  # Limit to top 5 per type
                priority_emoji = '🔴' if alert.get('priority') == 'high' else '🟡'
                summary_parts.append(f"  {priority_emoji} {alert.get('message', 'N/A')}")
            
            if len(type_alerts) > 5:
                summary_parts.append(f"  ... and {len(type_alerts) - 5} more")
        
        return '\n'.join(summary_parts)
