"""
Insight Generator Agent Lambda Handler
Generates AI-powered insights and product recommendations using AWS Bedrock
"""
import json
import os
import sys
import logging
from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional
import re

# Add parent directory to path for shared imports
parent_path = os.path.join(os.path.dirname(__file__), '..')
if parent_path not in sys.path:
    sys.path.insert(0, parent_path)

from shared.storage import DataStorage, StorageError
from shared.models import (
    Insight, TargetMarket, MarketSizeEstimate, Recommendation,
    Risk, SupportingData, CompetitorData, Trend, Currency
)

logger = logging.getLogger()
logger.setLevel(logging.INFO)


class InsightGeneratorAgent:
    """
    Insight generator agent that uses AWS Bedrock LLM to generate
    actionable business insights and product recommendations.
    """
    
    def __init__(
        self,
        storage: DataStorage,
        bedrock_client=None,
        model_id: str = "anthropic.claude-3-sonnet-20240229-v1:0"
    ):
        """
        Initialize insight generator agent.
        
        Args:
            storage: DataStorage instance for saving/loading data
            bedrock_client: Optional boto3 Bedrock Runtime client
            model_id: Bedrock model ID to use
        """
        self.storage = storage
        self.model_id = model_id
        
        # Initialize AWS Bedrock client
        if bedrock_client is None:
            import boto3
            self.bedrock = boto3.client(
                'bedrock-runtime',
                region_name=storage.region_name
            )
        else:
            self.bedrock = bedrock_client
    
    def fetch_context_data(
        self,
        days_back: int = 30,
        max_competitors: int = 10,
        max_trends: int = 20
    ) -> Dict[str, Any]:
        """
        Fetch competitor and trend data for context.
        
        Args:
            days_back: Number of days to look back
            max_competitors: Maximum number of competitors to include
            max_trends: Maximum number of trends to include
            
        Returns:
            Dictionary with competitor and trend data
        """
        logger.info(f"Fetching context data for last {days_back} days")
        
        end_date = datetime.utcnow()
        start_date = end_date - timedelta(days=days_back)
        
        # Fetch competitor data
        competitors = self.storage.query_competitors(
            start_date=start_date,
            end_date=end_date,
            limit=max_competitors
        )
        
        # Fetch trend data
        trends = self.storage.query_trends(
            date_range=(start_date, end_date),
            limit=max_trends
        )
        
        logger.info(f"Fetched {len(competitors)} competitors and {len(trends)} trends")
        
        return {
            'competitors': competitors,
            'trends': trends,
            'date_range': {
                'start': start_date,
                'end': end_date
            }
        }

    
    def build_prompt(
        self,
        context: Dict[str, Any],
        analysis_type: str = "product_opportunity",
        template_name: Optional[str] = None
    ) -> str:
        """
        Build LLM prompt from context data.
        
        Args:
            context: Context data with competitors and trends
            analysis_type: Type of analysis to perform
            template_name: Optional template name (uses analysis_type if not provided)
            
        Returns:
            Formatted prompt string
        """
        from .prompt_templates import PromptTemplateSystem
        
        template_system = PromptTemplateSystem()
        
        # Use template system to build prompt
        prompt = template_system.build_prompt(
            template_name=template_name or analysis_type,
            context=context
        )
        
        return prompt
    
    def call_bedrock_llm(
        self,
        prompt: str,
        max_tokens: int = 4096,
        temperature: float = 0.7
    ) -> Dict[str, Any]:
        """
        Call AWS Bedrock LLM with the given prompt.
        
        Args:
            prompt: Prompt text
            max_tokens: Maximum tokens to generate
            temperature: Sampling temperature
            
        Returns:
            Dictionary with response text and token counts
            
        Raises:
            Exception: If LLM call fails
        """
        logger.info(f"Calling Bedrock LLM: {self.model_id}")
        
        try:
            # Prepare request body for Claude 3
            request_body = {
                "anthropic_version": "bedrock-2023-05-31",
                "max_tokens": max_tokens,
                "temperature": temperature,
                "messages": [
                    {
                        "role": "user",
                        "content": prompt
                    }
                ]
            }
            
            # Call Bedrock
            response = self.bedrock.invoke_model(
                modelId=self.model_id,
                body=json.dumps(request_body)
            )
            
            # Parse response
            response_body = json.loads(response['body'].read())
            
            # Extract text from Claude 3 response format
            content = response_body.get('content', [])
            response_text = ''
            if content and len(content) > 0:
                response_text = content[0].get('text', '')
            
            # Get token usage
            usage = response_body.get('usage', {})
            prompt_tokens = usage.get('input_tokens', 0)
            completion_tokens = usage.get('output_tokens', 0)
            
            logger.info(
                f"LLM response received: {prompt_tokens} prompt tokens, "
                f"{completion_tokens} completion tokens"
            )
            
            return {
                'text': response_text,
                'prompt_tokens': prompt_tokens,
                'completion_tokens': completion_tokens
            }
            
        except Exception as e:
            logger.error(f"Error calling Bedrock LLM: {e}", exc_info=True)
            raise
    
    def parse_llm_response(
        self,
        response_text: str,
        analysis_type: str
    ) -> Dict[str, Any]:
        """
        Parse LLM response into structured data.
        
        Args:
            response_text: Raw LLM response text
            analysis_type: Type of analysis performed
            
        Returns:
            Parsed structured data
        """
        logger.info("Parsing LLM response")
        
        # Try to extract JSON from response
        # Look for JSON block in markdown code fence or raw JSON
        json_match = re.search(r'```json\s*(\{.*?\})\s*```', response_text, re.DOTALL)
        if json_match:
            try:
                parsed = json.loads(json_match.group(1))
                return parsed
            except json.JSONDecodeError:
                logger.warning("Failed to parse JSON from code fence")
        
        # Try to find raw JSON
        json_match = re.search(r'\{.*\}', response_text, re.DOTALL)
        if json_match:
            try:
                parsed = json.loads(json_match.group(0))
                return parsed
            except json.JSONDecodeError:
                logger.warning("Failed to parse raw JSON")
        
        # Fallback: parse as text sections
        logger.warning("Using fallback text parsing")
        return self._parse_text_response(response_text, analysis_type)
    
    def _parse_text_response(
        self,
        response_text: str,
        analysis_type: str
    ) -> Dict[str, Any]:
        """
        Parse text response when JSON parsing fails.
        
        Args:
            response_text: Raw response text
            analysis_type: Type of analysis
            
        Returns:
            Parsed data dictionary
        """
        # Extract title (first line or heading)
        lines = response_text.strip().split('\n')
        title = lines[0].strip('#').strip() if lines else "AI-Generated Insight"
        
        # Extract description (first paragraph)
        description = response_text[:500] if len(response_text) > 500 else response_text
        
        # Default structured data
        return {
            'title': title,
            'description': description,
            'target_market': {
                'segment': 'General market',
                'age_group': '5-14',
                'income_level': 'middle to upper-middle',
                'geographic_focus': ['DE', 'FR', 'UK']
            },
            'market_size_estimate': {
                'value': 10000000,
                'currency': 'EUR',
                'timeframe': 'annual',
                'confidence': 0.5
            },
            'confidence_score': 50,
            'recommendations': [],
            'risks': []
        }
    
    def validate_and_score_insight(
        self,
        parsed_data: Dict[str, Any],
        context: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Validate insight data and adjust confidence scoring.
        
        Args:
            parsed_data: Parsed insight data
            context: Original context data
            
        Returns:
            Validated and scored insight data
        """
        from .insight_validator import InsightValidator
        
        validator = InsightValidator()
        
        # Validate and enhance the insight
        validated_data = validator.validate_insight(parsed_data, context)
        
        return validated_data
    
    def generate_insight(
        self,
        analysis_type: str = "product_opportunity",
        days_back: int = 30,
        template_name: Optional[str] = None
    ) -> Insight:
        """
        Generate a complete insight using LLM.
        
        Args:
            analysis_type: Type of analysis to perform
            days_back: Number of days of historical data to use
            template_name: Optional template name
            
        Returns:
            Insight object
            
        Raises:
            Exception: If insight generation fails
        """
        logger.info(f"Generating insight: type={analysis_type}, days_back={days_back}")
        
        # Fetch context data
        context = self.fetch_context_data(days_back=days_back)
        
        # Build prompt
        prompt = self.build_prompt(
            context=context,
            analysis_type=analysis_type,
            template_name=template_name
        )
        
        # Call LLM
        llm_response = self.call_bedrock_llm(prompt)
        
        # Parse response
        parsed_data = self.parse_llm_response(
            llm_response['text'],
            analysis_type
        )
        
        # Validate and score
        validated_data = self.validate_and_score_insight(parsed_data, context)
        
        # Extract supporting data references
        supporting_data = SupportingData(
            trends=[t.trend_id for t in context['trends'][:5]],
            competitor_gaps=[
                f"{c.competitor_id}_gap"
                for c in context['competitors'][:3]
            ],
            customer_requests=[]  # Would be populated from feedback data
        )
        
        # Create Insight object
        insight = Insight(
            insight_id=f"ins_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}",
            type=analysis_type,
            title=validated_data['title'],
            description=validated_data['description'],
            target_market=TargetMarket(**validated_data['target_market']),
            market_size_estimate=MarketSizeEstimate(**validated_data['market_size_estimate']),
            confidence_score=validated_data['confidence_score'],
            supporting_data=supporting_data,
            recommendations=[
                Recommendation(**rec)
                for rec in validated_data.get('recommendations', [])
            ],
            risks=[
                Risk(**risk)
                for risk in validated_data.get('risks', [])
            ],
            generated_at=datetime.utcnow(),
            generated_by="insight_generator_agent_v1",
            model_used=self.model_id,
            prompt_tokens=llm_response['prompt_tokens'],
            completion_tokens=llm_response['completion_tokens'],
            status="active"
        )
        
        # Store insight
        self.storage.save_insight(insight)
        
        logger.info(f"Generated and stored insight: {insight.insight_id}")
        
        return insight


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
    analysis_type = event.get('analysis_type', 'product_opportunity')
    
    valid_types = [
        'product_opportunity',
        'market_gap',
        'competitive_positioning',
        'trend_analysis'
    ]
    
    if analysis_type not in valid_types:
        raise ValueError(
            f"Invalid analysis_type: {analysis_type}. "
            f"Must be one of: {', '.join(valid_types)}"
        )
    
    days_back = event.get('days_back', 30)
    if not isinstance(days_back, int) or days_back < 1 or days_back > 365:
        raise ValueError("days_back must be an integer between 1 and 365")
    
    return {
        'analysis_type': analysis_type,
        'days_back': days_back,
        'template_name': event.get('template_name'),
        'num_insights': event.get('num_insights', 1)
    }


def handler(event, context):
    """
    Lambda handler for insight generation.
    
    Args:
        event: Lambda event containing analysis configuration
            {
                "analysis_type": "product_opportunity|market_gap|competitive_positioning",
                "days_back": 30,
                "template_name": "optional_template_name",
                "num_insights": 1
            }
        context: Lambda context
        
    Returns:
        Response with generated insights
    """
    logger.info(f"Insight Generator Agent started: {json.dumps(event)}")
    
    # Environment variables
    data_bucket = os.environ.get('DATA_BUCKET', 'buildlearn-market-intelligence')
    dynamodb_table = os.environ.get('DYNAMODB_TABLE', 'market-intelligence')
    region = os.environ.get('AWS_REGION', 'eu-central-1')
    model_id = os.environ.get('BEDROCK_MODEL_ID', 'anthropic.claude-3-sonnet-20240229-v1:0')
    
    try:
        # Validate input
        validated_input = validate_input(event)
        
        # Initialize services
        storage = DataStorage(
            dynamodb_table_name=dynamodb_table,
            s3_bucket_name=data_bucket,
            region_name=region
        )
        
        agent = InsightGeneratorAgent(
            storage=storage,
            model_id=model_id
        )
        
        # Generate insights
        insights = []
        for i in range(validated_input['num_insights']):
            try:
                insight = agent.generate_insight(
                    analysis_type=validated_input['analysis_type'],
                    days_back=validated_input['days_back'],
                    template_name=validated_input['template_name']
                )
                insights.append(insight)
                
            except Exception as e:
                logger.error(f"Error generating insight {i+1}: {e}", exc_info=True)
                # Continue with other insights
        
        # Prepare response
        response = {
            'status': 'success',
            'timestamp': datetime.utcnow().isoformat(),
            'insights_generated': len(insights),
            'insights': [
                {
                    'insight_id': ins.insight_id,
                    'type': ins.type,
                    'title': ins.title,
                    'confidence_score': ins.confidence_score,
                    'market_size_estimate': ins.market_size_estimate.value,
                    'recommendations_count': len(ins.recommendations)
                }
                for ins in insights
            ]
        }
        
        logger.info(f"Insight generation completed: {json.dumps(response)}")
        
        return {
            'statusCode': 200,
            'body': json.dumps(response)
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
        logger.error(f"Error in insight generation: {str(e)}", exc_info=True)
        return {
            'statusCode': 500,
            'body': json.dumps({
                'status': 'error',
                'error': str(e)
            })
        }
