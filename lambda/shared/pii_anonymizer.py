"""
PII Detection and Anonymization Module

This module provides functionality to detect and anonymize personally identifiable
information (PII) in text data to ensure compliance with data privacy regulations.
"""

import re
import logging
from typing import Dict, List, Tuple, Any
from dataclasses import dataclass

logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)


@dataclass
class PIIPattern:
    """PII pattern definition"""
    name: str
    pattern: re.Pattern
    replacement: str
    description: str


class PIIAnonymizer:
    """
    Detects and anonymizes PII in text data.
    
    Supports detection of:
    - Email addresses
    - Phone numbers (various formats)
    - Names (common patterns)
    - Credit card numbers
    - Social security numbers
    - IP addresses
    - URLs with personal data
    """
    
    def __init__(self):
        """Initialize PII patterns"""
        self.patterns: List[PIIPattern] = [
            # Email addresses
            PIIPattern(
                name="email",
                pattern=re.compile(
                    r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b',
                    re.IGNORECASE
                ),
                replacement="[EMAIL_REDACTED]",
                description="Email address"
            ),
            
            # Phone numbers - various formats
            # International format: +XX XXX XXX XXXX
            PIIPattern(
                name="phone_international",
                pattern=re.compile(
                    r'\+\d{1,3}[\s.-]?\(?\d{1,4}\)?[\s.-]?\d{1,4}[\s.-]?\d{1,9}',
                    re.IGNORECASE
                ),
                replacement="[PHONE_REDACTED]",
                description="International phone number"
            ),
            
            # US/EU phone formats: (XXX) XXX-XXXX, XXX-XXX-XXXX, XXX.XXX.XXXX
            PIIPattern(
                name="phone_standard",
                pattern=re.compile(
                    r'\(?\d{3}\)?[\s.-]?\d{3}[\s.-]?\d{4}\b',
                    re.IGNORECASE
                ),
                replacement="[PHONE_REDACTED]",
                description="Standard phone number"
            ),
            
            # Credit card numbers (basic pattern)
            PIIPattern(
                name="credit_card",
                pattern=re.compile(
                    r'\b\d{4}[\s-]?\d{4}[\s-]?\d{4}[\s-]?\d{4}\b',
                    re.IGNORECASE
                ),
                replacement="[CARD_REDACTED]",
                description="Credit card number"
            ),
            
            # Social Security Numbers (US format: XXX-XX-XXXX)
            PIIPattern(
                name="ssn",
                pattern=re.compile(
                    r'\b\d{3}-\d{2}-\d{4}\b',
                    re.IGNORECASE
                ),
                replacement="[SSN_REDACTED]",
                description="Social Security Number"
            ),
            
            # IP addresses (IPv4)
            PIIPattern(
                name="ip_address",
                pattern=re.compile(
                    r'\b(?:\d{1,3}\.){3}\d{1,3}\b',
                    re.IGNORECASE
                ),
                replacement="[IP_REDACTED]",
                description="IP address"
            ),
            
            # Street addresses (basic pattern)
            PIIPattern(
                name="street_address",
                pattern=re.compile(
                    r'\b\d{1,5}\s+[\w\s]{1,50}(?:street|st|avenue|ave|road|rd|highway|hwy|square|sq|trail|trl|drive|dr|court|ct|parkway|pkwy|circle|cir|boulevard|blvd)\b',
                    re.IGNORECASE
                ),
                replacement="[ADDRESS_REDACTED]",
                description="Street address"
            ),
            
            # Postal codes (US ZIP codes)
            PIIPattern(
                name="zip_code",
                pattern=re.compile(
                    r'\b\d{5}(?:-\d{4})?\b',
                    re.IGNORECASE
                ),
                replacement="[ZIP_REDACTED]",
                description="ZIP code"
            ),
            
            # Names - common patterns (Mr., Mrs., Dr. followed by capitalized words)
            PIIPattern(
                name="name_with_title",
                pattern=re.compile(
                    r'\b(?:Mr|Mrs|Ms|Dr|Prof)\.?\s+[A-Z][a-z]+(?:\s+[A-Z][a-z]+)*\b',
                    re.IGNORECASE
                ),
                replacement="[NAME_REDACTED]",
                description="Name with title"
            ),
        ]
        
        logger.info(f"Initialized PIIAnonymizer with {len(self.patterns)} patterns")
    
    def detect_pii(self, text: str) -> List[Dict[str, Any]]:
        """
        Detect PII in text without anonymizing.
        
        Args:
            text: Text to scan for PII
            
        Returns:
            List of detected PII instances with type and position
        """
        if not text:
            return []
        
        detections = []
        
        for pattern_def in self.patterns:
            matches = pattern_def.pattern.finditer(text)
            for match in matches:
                detections.append({
                    'type': pattern_def.name,
                    'value': match.group(),
                    'start': match.start(),
                    'end': match.end(),
                    'description': pattern_def.description
                })
        
        # Sort by position
        detections.sort(key=lambda x: x['start'])
        
        return detections
    
    def anonymize_text(self, text: str) -> Tuple[str, List[Dict[str, Any]]]:
        """
        Anonymize PII in text.
        
        Args:
            text: Text to anonymize
            
        Returns:
            Tuple of (anonymized_text, list of replacements made)
        """
        if not text:
            return text, []
        
        anonymized = text
        replacements = []
        
        # Apply patterns in order, tracking replacements
        for pattern_def in self.patterns:
            matches = list(pattern_def.pattern.finditer(anonymized))
            
            if matches:
                # Replace from end to start to maintain positions
                for match in reversed(matches):
                    original_value = match.group()
                    anonymized = (
                        anonymized[:match.start()] +
                        pattern_def.replacement +
                        anonymized[match.end():]
                    )
                    
                    replacements.append({
                        'type': pattern_def.name,
                        'original_length': len(original_value),
                        'replacement': pattern_def.replacement,
                        'position': match.start()
                    })
        
        if replacements:
            logger.info(f"Anonymized {len(replacements)} PII instances in text")
        
        return anonymized, replacements
    
    def anonymize_dict(
        self,
        data: Dict[str, Any],
        fields_to_check: List[str] = None
    ) -> Tuple[Dict[str, Any], Dict[str, List[Dict[str, Any]]]]:
        """
        Anonymize PII in dictionary fields.
        
        Args:
            data: Dictionary to anonymize
            fields_to_check: List of field names to check (None = check all string fields)
            
        Returns:
            Tuple of (anonymized_dict, dict of replacements by field)
        """
        if not data:
            return data, {}
        
        anonymized_data = data.copy()
        all_replacements = {}
        
        for key, value in data.items():
            # Skip if not in fields to check
            if fields_to_check and key not in fields_to_check:
                continue
            
            # Process string values
            if isinstance(value, str):
                anonymized_value, replacements = self.anonymize_text(value)
                if replacements:
                    anonymized_data[key] = anonymized_value
                    all_replacements[key] = replacements
            
            # Recursively process nested dicts
            elif isinstance(value, dict):
                anonymized_nested, nested_replacements = self.anonymize_dict(
                    value,
                    fields_to_check
                )
                if nested_replacements:
                    anonymized_data[key] = anonymized_nested
                    all_replacements[key] = nested_replacements
            
            # Process lists
            elif isinstance(value, list):
                anonymized_list = []
                list_replacements = []
                
                for i, item in enumerate(value):
                    if isinstance(item, str):
                        anonymized_item, item_replacements = self.anonymize_text(item)
                        anonymized_list.append(anonymized_item)
                        if item_replacements:
                            list_replacements.append({
                                'index': i,
                                'replacements': item_replacements
                            })
                    elif isinstance(item, dict):
                        anonymized_item, item_replacements = self.anonymize_dict(
                            item,
                            fields_to_check
                        )
                        anonymized_list.append(anonymized_item)
                        if item_replacements:
                            list_replacements.append({
                                'index': i,
                                'replacements': item_replacements
                            })
                    else:
                        anonymized_list.append(item)
                
                if list_replacements:
                    anonymized_data[key] = anonymized_list
                    all_replacements[key] = list_replacements
        
        return anonymized_data, all_replacements
    
    def should_exclude_field(self, field_name: str) -> bool:
        """
        Determine if a field should be excluded entirely based on name.
        
        Args:
            field_name: Field name to check
            
        Returns:
            True if field should be excluded
        """
        sensitive_field_patterns = [
            r'password',
            r'passwd',
            r'pwd',
            r'secret',
            r'token',
            r'api[_-]?key',
            r'auth',
            r'credential',
            r'ssn',
            r'social[_-]?security',
            r'credit[_-]?card',
            r'card[_-]?number',
        ]
        
        field_lower = field_name.lower()
        
        for pattern in sensitive_field_patterns:
            if re.search(pattern, field_lower):
                return True
        
        return False
    
    def sanitize_for_storage(
        self,
        data: Dict[str, Any],
        exclude_sensitive_fields: bool = True
    ) -> Dict[str, Any]:
        """
        Sanitize data for storage by anonymizing PII and optionally excluding sensitive fields.
        
        Args:
            data: Data to sanitize
            exclude_sensitive_fields: Whether to exclude fields with sensitive names
            
        Returns:
            Sanitized data dictionary
        """
        if not data:
            return data
        
        sanitized = {}
        
        for key, value in data.items():
            # Exclude sensitive fields if requested
            if exclude_sensitive_fields and self.should_exclude_field(key):
                logger.info(f"Excluding sensitive field: {key}")
                continue
            
            # Process the value
            if isinstance(value, str):
                anonymized_value, _ = self.anonymize_text(value)
                sanitized[key] = anonymized_value
            elif isinstance(value, dict):
                sanitized[key] = self.sanitize_for_storage(
                    value,
                    exclude_sensitive_fields
                )
            elif isinstance(value, list):
                sanitized_list = []
                for item in value:
                    if isinstance(item, str):
                        anonymized_item, _ = self.anonymize_text(item)
                        sanitized_list.append(anonymized_item)
                    elif isinstance(item, dict):
                        sanitized_list.append(
                            self.sanitize_for_storage(item, exclude_sensitive_fields)
                        )
                    else:
                        sanitized_list.append(item)
                sanitized[key] = sanitized_list
            else:
                sanitized[key] = value
        
        return sanitized


# Global instance for easy import
_anonymizer_instance = None


def get_anonymizer() -> PIIAnonymizer:
    """Get or create global PIIAnonymizer instance"""
    global _anonymizer_instance
    if _anonymizer_instance is None:
        _anonymizer_instance = PIIAnonymizer()
    return _anonymizer_instance
