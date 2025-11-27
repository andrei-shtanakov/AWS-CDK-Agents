"""
Prompt template system for LLM insight generation.

Provides templates for different analysis types with context injection
and token counting for cost optimization.
"""
import logging
from typing import Dict, Any, List, Optional
from datetime import datetime

logger = logging.getLogger(__name__)


class PromptTemplateSystem:
    """
    System for managing and rendering LLM prompt templates.
    """
    
    def __init__(self):
        """Initialize prompt template system."""
        self.templates = {
            'product_opportunity': self._product_opportunity_template,
            'market_gap': self._market_gap_template,
            'competitive_positioning': self._competitive_positioning_template,
            'trend_analysis': self._trend_analysis_template
        }
    
    def build_prompt(
        self,
        template_name: str,
        context: Dict[str, Any],
        max_context_tokens: int = 3000
    ) -> str:
        """
        Build a prompt from template and context.
        
        Args:
            template_name: Name of the template to use
            context: Context data (competitors, trends, etc.)
            max_context_tokens: Maximum tokens for context (for cost optimization)
            
        Returns:
            Formatted prompt string
            
        Raises:
            ValueError: If template not found
        """
        if template_name not in self.templates:
            raise ValueError(
                f"Template '{template_name}' not found. "
                f"Available: {', '.join(self.templates.keys())}"
            )
        
        # Get template function
        template_func = self.templates[template_name]
        
        # Optimize context for token limit
        optimized_context = self._optimize_context(context, max_context_tokens)
        
        # Build prompt
        prompt = template_func(optimized_context)
        
        # Count tokens (approximate)
        token_count = self.estimate_tokens(prompt)
        logger.info(f"Built prompt with ~{token_count} tokens")
        
        return prompt
    
    def estimate_tokens(self, text: str) -> int:
        """
        Estimate token count for text.
        
        Uses simple heuristic: ~4 characters per token for English text.
        For production, consider using tiktoken library for accurate counts.
        
        Args:
            text: Text to estimate
            
        Returns:
            Estimated token count
        """
        return len(text) // 4
    
    def _optimize_context(
        self,
        context: Dict[str, Any],
        max_tokens: int
    ) -> Dict[str, Any]:
        """
        Optimize context to fit within token limit.
        
        Args:
            context: Full context data
            max_tokens: Maximum tokens allowed
            
        Returns:
            Optimized context
        """
        # Start with full context
        optimized = context.copy()
        
        # Limit number of competitors
        if 'competitors' in optimized:
            competitors = optimized['competitors']
            if len(competitors) > 5:
                optimized['competitors'] = competitors[:5]
                logger.info(f"Limited competitors to 5 (from {len(competitors)})")
        
        # Limit number of trends
        if 'trends' in optimized:
            trends = optimized['trends']
            if len(trends) > 10:
                optimized['trends'] = trends[:10]
                logger.info(f"Limited trends to 10 (from {len(trends)})")
        
        return optimized
    
    def _summarize_competitors(self, competitors: List[Any]) -> str:
        """
        Summarize competitor data for prompt.
        
        Args:
            competitors: List of CompetitorData objects
            
        Returns:
            Formatted summary string
        """
        if not competitors:
            return "No competitor data available."
        
        summaries = []
        for comp in competitors:
            product_count = len(comp.products)
            price_range = "N/A"
            
            if comp.products:
                prices = [p.price for p in comp.products if p.price > 0]
                if prices:
                    price_range = f"€{min(prices):.2f} - €{max(prices):.2f}"
            
            summary = (
                f"- {comp.name} ({comp.competitor_id}): "
                f"{product_count} products, price range {price_range}"
            )
            
            # Add recent price changes if any
            if comp.pricing_changes:
                changes = comp.pricing_changes[:2]  # Top 2 changes
                change_desc = ", ".join([
                    f"{pc.change_percent:+.1f}%"
                    for pc in changes
                ])
                summary += f", recent changes: {change_desc}"
            
            summaries.append(summary)
        
        return "\n".join(summaries)
    
    def _summarize_trends(self, trends: List[Any]) -> str:
        """
        Summarize trend data for prompt.
        
        Args:
            trends: List of Trend objects
            
        Returns:
            Formatted summary string
        """
        if not trends:
            return "No trend data available."
        
        summaries = []
        for trend in trends:
            sentiment_label = "positive" if trend.sentiment_score > 0.3 else \
                            "negative" if trend.sentiment_score < -0.3 else "neutral"
            
            summary = (
                f"- {trend.topic} ({trend.category}): "
                f"{trend.mention_count} mentions, {sentiment_label} sentiment, "
                f"confidence {trend.confidence:.0%}"
            )
            
            # Add top keywords
            if trend.related_keywords:
                keywords = ", ".join(trend.related_keywords[:5])
                summary += f"\n  Keywords: {keywords}"
            
            summaries.append(summary)
        
        return "\n".join(summaries)
    
    def _product_opportunity_template(self, context: Dict[str, Any]) -> str:
        """
        Template for product opportunity analysis.
        
        Args:
            context: Context data
            
        Returns:
            Formatted prompt
        """
        competitor_summary = self._summarize_competitors(
            context.get('competitors', [])
        )
        trend_summary = self._summarize_trends(
            context.get('trends', [])
        )
        
        prompt = f"""You are a market research analyst for BuildLearn Innovations, a premium educational toy manufacturer specializing in construction toys and STEM learning products.

Your task is to analyze market data and identify a compelling product opportunity that:
1. Addresses unmet customer needs
2. Differentiates from competitors
3. Aligns with current market trends
4. Fits BuildLearn's premium positioning and educational focus

## Market Context

### Competitor Analysis
{competitor_summary}

### Market Trends
{trend_summary}

## Your Task

Generate a detailed product opportunity recommendation in JSON format with the following structure:

```json
{{
  "title": "Brief, compelling product concept name",
  "description": "2-3 paragraph detailed description of the product opportunity, including key features, educational value, and unique selling points",
  "target_market": {{
    "segment": "Primary customer segment (e.g., 'Tech-savvy parents', 'Educational institutions')",
    "age_group": "Target age range (e.g., '8-14')",
    "income_level": "Income level (e.g., 'upper-middle to high')",
    "geographic_focus": ["DE", "FR", "UK", "NL"]
  }},
  "market_size_estimate": {{
    "value": 15000000,
    "currency": "EUR",
    "timeframe": "annual",
    "confidence": 0.75
  }},
  "confidence_score": 85,
  "recommendations": [
    {{
      "action": "Specific action to take",
      "priority": "high|medium|low",
      "timeline": "When to execute (e.g., 'Q1 2026')",
      "estimated_cost": "Cost estimate (e.g., '€50,000-100,000')",
      "rationale": "Why this action is important"
    }}
  ],
  "risks": [
    {{
      "risk": "Potential risk description",
      "probability": "high|medium|low",
      "impact": "high|medium|low",
      "mitigation": "How to mitigate this risk"
    }}
  ]
}}
```

Ensure:
- Confidence score is between 0-100
- Market size is realistic for European toy market
- At least 3 actionable recommendations
- At least 2 identified risks with mitigations
- Description highlights educational value and innovation

Provide ONLY the JSON response, no additional text."""
        
        return prompt
    
    def _market_gap_template(self, context: Dict[str, Any]) -> str:
        """
        Template for market gap analysis.
        
        Args:
            context: Context data
            
        Returns:
            Formatted prompt
        """
        competitor_summary = self._summarize_competitors(
            context.get('competitors', [])
        )
        trend_summary = self._summarize_trends(
            context.get('trends', [])
        )
        
        prompt = f"""You are a market research analyst for BuildLearn Innovations, a premium educational toy manufacturer.

Your task is to identify a significant market gap - an underserved customer need or product category that competitors are not adequately addressing.

## Market Context

### Competitor Analysis
{competitor_summary}

### Market Trends
{trend_summary}

## Your Task

Identify a market gap and provide a recommendation in JSON format with the same structure as the product opportunity template.

Focus on:
- What customer needs are NOT being met by current products
- Which age groups or market segments are underserved
- What trends suggest emerging needs
- How BuildLearn can uniquely fill this gap

Provide ONLY the JSON response."""
        
        return prompt
    
    def _competitive_positioning_template(self, context: Dict[str, Any]) -> str:
        """
        Template for competitive positioning analysis.
        
        Args:
            context: Context data
            
        Returns:
            Formatted prompt
        """
        competitor_summary = self._summarize_competitors(
            context.get('competitors', [])
        )
        trend_summary = self._summarize_trends(
            context.get('trends', [])
        )
        
        prompt = f"""You are a market research analyst for BuildLearn Innovations, a premium educational toy manufacturer.

Your task is to recommend how BuildLearn should position itself relative to competitors to maximize market share and brand differentiation.

## Market Context

### Competitor Analysis
{competitor_summary}

### Market Trends
{trend_summary}

## Your Task

Provide a competitive positioning strategy in JSON format with the same structure as the product opportunity template.

Focus on:
- How BuildLearn should differentiate from LEGO, Playmobil, and other competitors
- What unique value proposition to emphasize
- Which market segments to target or avoid
- How to leverage current trends for positioning

Provide ONLY the JSON response."""
        
        return prompt
    
    def _trend_analysis_template(self, context: Dict[str, Any]) -> str:
        """
        Template for trend analysis and implications.
        
        Args:
            context: Context data
            
        Returns:
            Formatted prompt
        """
        trend_summary = self._summarize_trends(
            context.get('trends', [])
        )
        
        prompt = f"""You are a market research analyst for BuildLearn Innovations, a premium educational toy manufacturer.

Your task is to analyze current market trends and recommend how BuildLearn should respond to capitalize on these trends.

## Market Trends
{trend_summary}

## Your Task

Provide a trend-based strategic recommendation in JSON format with the same structure as the product opportunity template.

Focus on:
- Which trends are most important for BuildLearn
- How these trends will evolve over the next 12-36 months
- What product or strategy changes BuildLearn should make
- What risks exist if these trends are ignored

Provide ONLY the JSON response."""
        
        return prompt
