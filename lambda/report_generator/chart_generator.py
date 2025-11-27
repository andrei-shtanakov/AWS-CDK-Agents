"""
Chart Generation for Reports using matplotlib
"""
import io
import base64
from typing import List, Dict, Any, Optional
from datetime import datetime
import matplotlib
matplotlib.use('Agg')  # Use non-interactive backend for Lambda
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from collections import Counter


class ChartGenerator:
    """Generate charts for reports"""
    
    def __init__(self, style: str = 'seaborn-v0_8-darkgrid'):
        """
        Initialize chart generator.
        
        Args:
            style: Matplotlib style to use
        """
        try:
            plt.style.use(style)
        except:
            # Fallback to default if style not available
            pass
        
        self.fig_size = (10, 6)
        self.dpi = 100
    
    def _fig_to_base64(self, fig) -> str:
        """
        Convert matplotlib figure to base64 string.
        
        Args:
            fig: Matplotlib figure
            
        Returns:
            Base64 encoded image string
        """
        buf = io.BytesIO()
        fig.savefig(buf, format='png', dpi=self.dpi, bbox_inches='tight')
        buf.seek(0)
        img_base64 = base64.b64encode(buf.read()).decode('utf-8')
        plt.close(fig)
        return f"data:image/png;base64,{img_base64}"
    
    def generate_price_comparison_chart(
        self,
        competitors: List[Dict[str, Any]]
    ) -> str:
        """
        Generate price comparison bar chart.
        
        Args:
            competitors: List of competitor data with pricing
            
        Returns:
            Base64 encoded chart image
        """
        fig, ax = plt.subplots(figsize=self.fig_size)
        
        # Extract data
        names = []
        avg_prices = []
        
        for comp in competitors:
            names.append(comp.get('name', comp.get('competitor_id', 'Unknown')))
            products = comp.get('products', [])
            if products:
                prices = [p.get('price', 0) for p in products if p.get('price')]
                avg_prices.append(sum(prices) / len(prices) if prices else 0)
            else:
                avg_prices.append(0)
        
        # Create bar chart
        bars = ax.bar(names, avg_prices, color='#667eea', alpha=0.8)
        
        # Customize
        ax.set_xlabel('Competitor', fontsize=12, fontweight='bold')
        ax.set_ylabel('Average Price (€)', fontsize=12, fontweight='bold')
        ax.set_title('Competitor Average Pricing Comparison', fontsize=14, fontweight='bold')
        ax.tick_params(axis='x', rotation=45)
        
        # Add value labels on bars
        for bar in bars:
            height = bar.get_height()
            ax.text(
                bar.get_x() + bar.get_width()/2., height,
                f'€{height:.2f}',
                ha='center', va='bottom', fontsize=10
            )
        
        plt.tight_layout()
        return self._fig_to_base64(fig)
    
    def generate_trend_timeline_chart(
        self,
        trends: List[Dict[str, Any]]
    ) -> str:
        """
        Generate trend timeline chart.
        
        Args:
            trends: List of trend data with dates and mention counts
            
        Returns:
            Base64 encoded chart image
        """
        fig, ax = plt.subplots(figsize=self.fig_size)
        
        # Group trends by date
        date_mentions = {}
        for trend in trends:
            date_str = trend.get('date', '')
            if date_str:
                try:
                    date = datetime.fromisoformat(date_str.replace('Z', '+00:00'))
                    date_key = date.date()
                    mentions = trend.get('mention_count', 0)
                    date_mentions[date_key] = date_mentions.get(date_key, 0) + mentions
                except:
                    continue
        
        if not date_mentions:
            # No data - create empty chart
            ax.text(0.5, 0.5, 'No trend data available', 
                   ha='center', va='center', fontsize=14)
            ax.set_xlim(0, 1)
            ax.set_ylim(0, 1)
            ax.axis('off')
        else:
            # Sort by date
            sorted_dates = sorted(date_mentions.keys())
            sorted_mentions = [date_mentions[d] for d in sorted_dates]
            
            # Plot
            ax.plot(sorted_dates, sorted_mentions, marker='o', linewidth=2, 
                   markersize=8, color='#667eea', label='Total Mentions')
            ax.fill_between(sorted_dates, sorted_mentions, alpha=0.3, color='#667eea')
            
            # Customize
            ax.set_xlabel('Date', fontsize=12, fontweight='bold')
            ax.set_ylabel('Mention Count', fontsize=12, fontweight='bold')
            ax.set_title('Market Trend Activity Over Time', fontsize=14, fontweight='bold')
            ax.grid(True, alpha=0.3)
            ax.legend()
            
            # Format x-axis dates
            ax.xaxis.set_major_formatter(mdates.DateFormatter('%Y-%m-%d'))
            plt.xticks(rotation=45)
        
        plt.tight_layout()
        return self._fig_to_base64(fig)
    
    def generate_category_distribution_chart(
        self,
        trends: List[Dict[str, Any]]
    ) -> str:
        """
        Generate category distribution pie chart.
        
        Args:
            trends: List of trend data with categories
            
        Returns:
            Base64 encoded chart image
        """
        fig, ax = plt.subplots(figsize=self.fig_size)
        
        # Count categories
        categories = [t.get('category', 'Unknown') for t in trends]
        category_counts = Counter(categories)
        
        if not category_counts:
            ax.text(0.5, 0.5, 'No category data available', 
                   ha='center', va='center', fontsize=14)
            ax.axis('off')
        else:
            # Create pie chart
            labels = list(category_counts.keys())
            sizes = list(category_counts.values())
            colors = plt.cm.Set3(range(len(labels)))
            
            wedges, texts, autotexts = ax.pie(
                sizes, labels=labels, autopct='%1.1f%%',
                colors=colors, startangle=90
            )
            
            # Customize text
            for text in texts:
                text.set_fontsize(11)
            for autotext in autotexts:
                autotext.set_color('white')
                autotext.set_fontweight('bold')
                autotext.set_fontsize(10)
            
            ax.set_title('Trend Distribution by Category', fontsize=14, fontweight='bold')
        
        plt.tight_layout()
        return self._fig_to_base64(fig)
    
    def generate_sentiment_chart(
        self,
        trends: List[Dict[str, Any]]
    ) -> str:
        """
        Generate sentiment distribution chart.
        
        Args:
            trends: List of trend data with sentiment scores
            
        Returns:
            Base64 encoded chart image
        """
        fig, ax = plt.subplots(figsize=self.fig_size)
        
        # Aggregate sentiment
        total_positive = 0
        total_neutral = 0
        total_negative = 0
        count = 0
        
        for trend in trends:
            sentiment_dist = trend.get('sentiment_distribution', {})
            if sentiment_dist:
                total_positive += sentiment_dist.get('positive', 0)
                total_neutral += sentiment_dist.get('neutral', 0)
                total_negative += sentiment_dist.get('negative', 0)
                count += 1
        
        if count == 0:
            ax.text(0.5, 0.5, 'No sentiment data available', 
                   ha='center', va='center', fontsize=14)
            ax.axis('off')
        else:
            # Calculate averages
            avg_positive = total_positive / count
            avg_neutral = total_neutral / count
            avg_negative = total_negative / count
            
            # Create bar chart
            categories = ['Positive', 'Neutral', 'Negative']
            values = [avg_positive, avg_neutral, avg_negative]
            colors = ['#28a745', '#ffc107', '#dc3545']
            
            bars = ax.bar(categories, values, color=colors, alpha=0.8)
            
            # Customize
            ax.set_ylabel('Average Proportion', fontsize=12, fontweight='bold')
            ax.set_title('Average Sentiment Distribution', fontsize=14, fontweight='bold')
            ax.set_ylim(0, 1)
            
            # Add value labels
            for bar in bars:
                height = bar.get_height()
                ax.text(
                    bar.get_x() + bar.get_width()/2., height,
                    f'{height:.1%}',
                    ha='center', va='bottom', fontsize=11, fontweight='bold'
                )
        
        plt.tight_layout()
        return self._fig_to_base64(fig)
    
    def generate_insight_confidence_chart(
        self,
        insights: List[Dict[str, Any]]
    ) -> str:
        """
        Generate insight confidence score distribution.
        
        Args:
            insights: List of insight data with confidence scores
            
        Returns:
            Base64 encoded chart image
        """
        fig, ax = plt.subplots(figsize=self.fig_size)
        
        # Extract confidence scores
        scores = [i.get('confidence_score', 0) for i in insights]
        
        if not scores:
            ax.text(0.5, 0.5, 'No insight data available', 
                   ha='center', va='center', fontsize=14)
            ax.axis('off')
        else:
            # Create histogram
            ax.hist(scores, bins=10, range=(0, 100), color='#667eea', 
                   alpha=0.8, edgecolor='black')
            
            # Customize
            ax.set_xlabel('Confidence Score', fontsize=12, fontweight='bold')
            ax.set_ylabel('Number of Insights', fontsize=12, fontweight='bold')
            ax.set_title('Insight Confidence Score Distribution', fontsize=14, fontweight='bold')
            ax.grid(True, alpha=0.3, axis='y')
            
            # Add average line
            avg_score = sum(scores) / len(scores)
            ax.axvline(avg_score, color='red', linestyle='--', linewidth=2, 
                      label=f'Average: {avg_score:.1f}')
            ax.legend()
        
        plt.tight_layout()
        return self._fig_to_base64(fig)
