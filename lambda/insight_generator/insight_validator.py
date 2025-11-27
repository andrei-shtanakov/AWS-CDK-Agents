"""
Insight validation and scoring module.

Validates that generated insights have all required fields,
proper confidence scores, and data source references.
"""
import logging
from typing import Dict, Any, List, Optional

logger = logging.getLogger(__name__)


class InsightValidator:
    """
    Validates and enhances AI-generated insights.
    """
    
    def __init__(self):
        """Initialize insight validator."""
        pass
    
    def validate_insight(
        self,
        insight_data: Dict[str, Any],
        context: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Validate and enhance insight data.
        
        Args:
            insight_data: Raw insight data from LLM
            context: Original context data used for generation
            
        Returns:
            Validated and enhanced insight data
        """
        logger.info("Validating insight data")
        
        # Ensure all required fields are present
        validated = self._ensure_required_fields(insight_data)
        
        # Validate confidence score bounds
        validated = self._validate_confidence_score(validated)
        
        # Validate market size estimate
        validated = self._validate_market_size(validated)
        
        # Validate target market
        validated = self._validate_target_market(validated)
        
        # Validate recommendations
        validated = self._validate_recommendations(validated)
        
        # Validate risks
        validated = self._validate_risks(validated)
        
        # Add data source references
        validated = self._add_data_source_references(validated, context)
        
        # Adjust confidence based on data quality
        validated = self._adjust_confidence_score(validated, context)
        
        logger.info(
            f"Validation complete: confidence={validated['confidence_score']}, "
            f"recommendations={len(validated.get('recommendations', []))}"
        )
        
        return validated
    
    def _ensure_required_fields(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Ensure all required fields are present with defaults if missing.
        
        Args:
            data: Insight data
            
        Returns:
            Data with all required fields
        """
        required_fields = {
            'title': 'Untitled Insight',
            'description': 'No description provided',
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
        
        result = data.copy()
        
        for field, default_value in required_fields.items():
            if field not in result or result[field] is None:
                result[field] = default_value
                logger.warning(f"Missing field '{field}', using default: {default_value}")
            elif isinstance(default_value, dict):
                # Ensure nested dict has all required subfields
                for subfield, subdefault in default_value.items():
                    if subfield not in result[field]:
                        result[field][subfield] = subdefault
                        logger.warning(
                            f"Missing subfield '{field}.{subfield}', "
                            f"using default: {subdefault}"
                        )
        
        return result
    
    def _validate_confidence_score(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Validate confidence score is between 0 and 100.
        
        Args:
            data: Insight data
            
        Returns:
            Data with validated confidence score
        """
        score = data.get('confidence_score', 50)
        
        # Ensure it's an integer
        if isinstance(score, float):
            score = int(score)
        elif not isinstance(score, int):
            logger.warning(f"Invalid confidence_score type: {type(score)}, using 50")
            score = 50
        
        # Clamp to 0-100 range
        if score < 0:
            logger.warning(f"Confidence score {score} < 0, clamping to 0")
            score = 0
        elif score > 100:
            logger.warning(f"Confidence score {score} > 100, clamping to 100")
            score = 100
        
        data['confidence_score'] = score
        return data
    
    def _validate_market_size(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Validate market size estimate.
        
        Args:
            data: Insight data
            
        Returns:
            Data with validated market size
        """
        market_size = data.get('market_size_estimate', {})
        
        # Ensure value is positive
        value = market_size.get('value', 10000000)
        if value <= 0:
            logger.warning(f"Invalid market size {value}, using default 10M")
            market_size['value'] = 10000000
        
        # Ensure currency is valid
        valid_currencies = ['EUR', 'USD', 'GBP']
        currency = market_size.get('currency', 'EUR')
        if currency not in valid_currencies:
            logger.warning(f"Invalid currency {currency}, using EUR")
            market_size['currency'] = 'EUR'
        
        # Ensure confidence is 0-1
        confidence = market_size.get('confidence', 0.5)
        if not 0 <= confidence <= 1:
            logger.warning(f"Invalid market size confidence {confidence}, clamping")
            market_size['confidence'] = max(0.0, min(1.0, confidence))
        
        data['market_size_estimate'] = market_size
        return data
    
    def _validate_target_market(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Validate target market data.
        
        Args:
            data: Insight data
            
        Returns:
            Data with validated target market
        """
        target_market = data.get('target_market', {})
        
        # Ensure segment is not empty
        if not target_market.get('segment'):
            target_market['segment'] = 'General market'
        
        # Ensure age_group is not empty
        if not target_market.get('age_group'):
            target_market['age_group'] = '5-14'
        
        # Ensure income_level is not empty
        if not target_market.get('income_level'):
            target_market['income_level'] = 'middle to upper-middle'
        
        # Ensure geographic_focus is a list
        if not isinstance(target_market.get('geographic_focus'), list):
            target_market['geographic_focus'] = ['DE', 'FR', 'UK']
        elif not target_market['geographic_focus']:
            target_market['geographic_focus'] = ['DE', 'FR', 'UK']
        
        data['target_market'] = target_market
        return data
    
    def _validate_recommendations(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Validate recommendations list.
        
        Args:
            data: Insight data
            
        Returns:
            Data with validated recommendations
        """
        recommendations = data.get('recommendations', [])
        
        if not isinstance(recommendations, list):
            logger.warning("Recommendations is not a list, converting to empty list")
            recommendations = []
        
        validated_recs = []
        for i, rec in enumerate(recommendations):
            if not isinstance(rec, dict):
                logger.warning(f"Recommendation {i} is not a dict, skipping")
                continue
            
            # Ensure required fields
            if not rec.get('action'):
                logger.warning(f"Recommendation {i} missing action, skipping")
                continue
            
            # Set defaults for optional fields
            rec.setdefault('priority', 'medium')
            rec.setdefault('timeline', 'TBD')
            rec.setdefault('estimated_cost', None)
            rec.setdefault('rationale', None)
            
            # Validate priority
            valid_priorities = ['high', 'medium', 'low']
            if rec['priority'] not in valid_priorities:
                rec['priority'] = 'medium'
            
            validated_recs.append(rec)
        
        data['recommendations'] = validated_recs
        return data
    
    def _validate_risks(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Validate risks list.
        
        Args:
            data: Insight data
            
        Returns:
            Data with validated risks
        """
        risks = data.get('risks', [])
        
        if not isinstance(risks, list):
            logger.warning("Risks is not a list, converting to empty list")
            risks = []
        
        validated_risks = []
        for i, risk in enumerate(risks):
            if not isinstance(risk, dict):
                logger.warning(f"Risk {i} is not a dict, skipping")
                continue
            
            # Ensure required fields
            required_risk_fields = ['risk', 'probability', 'impact', 'mitigation']
            if not all(risk.get(field) for field in required_risk_fields):
                logger.warning(f"Risk {i} missing required fields, skipping")
                continue
            
            # Validate probability and impact
            valid_levels = ['high', 'medium', 'low']
            if risk['probability'] not in valid_levels:
                risk['probability'] = 'medium'
            if risk['impact'] not in valid_levels:
                risk['impact'] = 'medium'
            
            validated_risks.append(risk)
        
        data['risks'] = validated_risks
        return data
    
    def _add_data_source_references(
        self,
        data: Dict[str, Any],
        context: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Add references to supporting data sources.
        
        Args:
            data: Insight data
            context: Context data with competitors and trends
            
        Returns:
            Data with data source references added
        """
        # This is handled in the main generate_insight method
        # where we create the SupportingData object
        # This method can be used for additional validation
        
        return data
    
    def _adjust_confidence_score(
        self,
        data: Dict[str, Any],
        context: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Adjust confidence score based on data quality and quantity.
        
        Args:
            data: Insight data
            context: Context data
            
        Returns:
            Data with adjusted confidence score
        """
        score = data['confidence_score']
        
        # Reduce confidence if limited data
        competitors = context.get('competitors', [])
        trends = context.get('trends', [])
        
        # Penalty for limited competitor data
        if len(competitors) < 3:
            penalty = (3 - len(competitors)) * 5
            score = max(0, score - penalty)
            logger.info(f"Reduced confidence by {penalty} due to limited competitor data")
        
        # Penalty for limited trend data
        if len(trends) < 5:
            penalty = (5 - len(trends)) * 3
            score = max(0, score - penalty)
            logger.info(f"Reduced confidence by {penalty} due to limited trend data")
        
        # Bonus for having recommendations
        if len(data.get('recommendations', [])) >= 3:
            score = min(100, score + 5)
        
        # Bonus for having risk analysis
        if len(data.get('risks', [])) >= 2:
            score = min(100, score + 5)
        
        data['confidence_score'] = score
        return data
