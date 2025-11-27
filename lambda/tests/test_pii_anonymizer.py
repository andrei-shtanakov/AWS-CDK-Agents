"""
Tests for PII detection and anonymization functionality.
"""

import sys
from pathlib import Path

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

import pytest
from shared.pii_anonymizer import PIIAnonymizer, get_anonymizer


class TestPIIAnonymizer:
    """Test PII anonymization functionality"""
    
    def setup_method(self):
        """Set up test fixtures"""
        self.anonymizer = PIIAnonymizer()
    
    def test_email_detection(self):
        """Test email address detection"""
        text = "Contact me at john.doe@example.com for more info"
        detections = self.anonymizer.detect_pii(text)
        
        assert len(detections) == 1
        assert detections[0]['type'] == 'email'
        assert detections[0]['value'] == 'john.doe@example.com'
    
    def test_email_anonymization(self):
        """Test email address anonymization"""
        text = "Contact me at john.doe@example.com for more info"
        anonymized, replacements = self.anonymizer.anonymize_text(text)
        
        assert 'john.doe@example.com' not in anonymized
        assert '[EMAIL_REDACTED]' in anonymized
        assert len(replacements) == 1
        assert replacements[0]['type'] == 'email'
    
    def test_phone_number_detection(self):
        """Test phone number detection"""
        text = "Call me at (555) 123-4567 or +1 555-123-4567"
        detections = self.anonymizer.detect_pii(text)
        
        # Should detect both phone numbers
        assert len(detections) >= 2
        phone_detections = [d for d in detections if 'phone' in d['type']]
        assert len(phone_detections) >= 2
    
    def test_phone_number_anonymization(self):
        """Test phone number anonymization"""
        text = "Call me at (555) 123-4567"
        anonymized, replacements = self.anonymizer.anonymize_text(text)
        
        assert '(555) 123-4567' not in anonymized
        assert '[PHONE_REDACTED]' in anonymized
    
    def test_credit_card_detection(self):
        """Test credit card number detection"""
        text = "My card is 1234 5678 9012 3456"
        detections = self.anonymizer.detect_pii(text)
        
        assert len(detections) == 1
        assert detections[0]['type'] == 'credit_card'
    
    def test_credit_card_anonymization(self):
        """Test credit card anonymization"""
        text = "My card is 1234 5678 9012 3456"
        anonymized, replacements = self.anonymizer.anonymize_text(text)
        
        assert '1234 5678 9012 3456' not in anonymized
        assert '[CARD_REDACTED]' in anonymized
    
    def test_ssn_detection(self):
        """Test SSN detection"""
        text = "My SSN is 123-45-6789"
        detections = self.anonymizer.detect_pii(text)
        
        assert len(detections) == 1
        assert detections[0]['type'] == 'ssn'
    
    def test_ssn_anonymization(self):
        """Test SSN anonymization"""
        text = "My SSN is 123-45-6789"
        anonymized, replacements = self.anonymizer.anonymize_text(text)
        
        assert '123-45-6789' not in anonymized
        assert '[SSN_REDACTED]' in anonymized
    
    def test_ip_address_detection(self):
        """Test IP address detection"""
        text = "Server IP is 192.168.1.1"
        detections = self.anonymizer.detect_pii(text)
        
        assert len(detections) == 1
        assert detections[0]['type'] == 'ip_address'
    
    def test_ip_address_anonymization(self):
        """Test IP address anonymization"""
        text = "Server IP is 192.168.1.1"
        anonymized, replacements = self.anonymizer.anonymize_text(text)
        
        assert '192.168.1.1' not in anonymized
        assert '[IP_REDACTED]' in anonymized
    
    def test_name_with_title_detection(self):
        """Test name with title detection"""
        text = "Dr. John Smith will present"
        detections = self.anonymizer.detect_pii(text)
        
        assert len(detections) == 1
        assert detections[0]['type'] == 'name_with_title'
    
    def test_name_with_title_anonymization(self):
        """Test name with title anonymization"""
        text = "Dr. John Smith will present"
        anonymized, replacements = self.anonymizer.anonymize_text(text)
        
        assert 'Dr. John Smith' not in anonymized
        assert '[NAME_REDACTED]' in anonymized
    
    def test_multiple_pii_types(self):
        """Test detection of multiple PII types in same text"""
        text = "Contact Dr. Smith at john.smith@example.com or (555) 123-4567"
        detections = self.anonymizer.detect_pii(text)
        
        # Should detect name, email, and phone
        assert len(detections) >= 3
        types = {d['type'] for d in detections}
        assert 'name_with_title' in types
        assert 'email' in types
        assert any('phone' in t for t in types)
    
    def test_anonymize_dict_simple(self):
        """Test anonymizing PII in dictionary"""
        data = {
            'name': 'Dr. John Smith',
            'email': 'john@example.com',
            'phone': '555-123-4567',
            'age': 35
        }
        
        anonymized, replacements = self.anonymizer.anonymize_dict(data)
        
        assert 'Dr. John Smith' not in anonymized['name']
        assert 'john@example.com' not in anonymized['email']
        assert '555-123-4567' not in anonymized['phone']
        assert anonymized['age'] == 35  # Non-string fields unchanged
        assert len(replacements) >= 3
    
    def test_anonymize_dict_nested(self):
        """Test anonymizing PII in nested dictionary"""
        data = {
            'user': {
                'name': 'Dr. Jane Doe',
                'contact': {
                    'email': 'jane@example.com',
                    'phone': '555-987-6543'
                }
            },
            'id': 123
        }
        
        anonymized, replacements = self.anonymizer.anonymize_dict(data)
        
        assert 'Dr. Jane Doe' not in anonymized['user']['name']
        assert 'jane@example.com' not in anonymized['user']['contact']['email']
        assert '555-987-6543' not in anonymized['user']['contact']['phone']
        assert anonymized['id'] == 123
    
    def test_anonymize_dict_with_lists(self):
        """Test anonymizing PII in dictionary with lists"""
        data = {
            'contacts': [
                'john@example.com',
                'jane@example.com'
            ],
            'notes': 'Call (555) 123-4567'
        }
        
        anonymized, replacements = self.anonymizer.anonymize_dict(data)
        
        assert 'john@example.com' not in anonymized['contacts'][0]
        assert 'jane@example.com' not in anonymized['contacts'][1]
        assert '(555) 123-4567' not in anonymized['notes']
    
    def test_should_exclude_field(self):
        """Test sensitive field detection"""
        assert self.anonymizer.should_exclude_field('password')
        assert self.anonymizer.should_exclude_field('api_key')
        assert self.anonymizer.should_exclude_field('secret_token')
        assert self.anonymizer.should_exclude_field('credit_card_number')
        assert not self.anonymizer.should_exclude_field('name')
        assert not self.anonymizer.should_exclude_field('description')
    
    def test_sanitize_for_storage(self):
        """Test full sanitization for storage"""
        data = {
            'name': 'Dr. John Smith',
            'email': 'john@example.com',
            'password': 'secret123',  # Should be excluded
            'description': 'Contact at (555) 123-4567'
        }
        
        sanitized = self.anonymizer.sanitize_for_storage(data, exclude_sensitive_fields=True)
        
        assert 'password' not in sanitized  # Excluded
        assert 'Dr. John Smith' not in sanitized['name']
        assert 'john@example.com' not in sanitized['email']
        assert '(555) 123-4567' not in sanitized['description']
    
    def test_empty_text(self):
        """Test handling of empty text"""
        anonymized, replacements = self.anonymizer.anonymize_text("")
        assert anonymized == ""
        assert len(replacements) == 0
    
    def test_text_without_pii(self):
        """Test text without PII"""
        text = "This is a normal text without any personal information"
        anonymized, replacements = self.anonymizer.anonymize_text(text)
        
        assert anonymized == text
        assert len(replacements) == 0
    
    def test_get_anonymizer_singleton(self):
        """Test global anonymizer instance"""
        anonymizer1 = get_anonymizer()
        anonymizer2 = get_anonymizer()
        
        assert anonymizer1 is anonymizer2  # Same instance
    
    def test_street_address_detection(self):
        """Test street address detection"""
        text = "I live at 123 Main Street"
        detections = self.anonymizer.detect_pii(text)
        
        assert len(detections) == 1
        assert detections[0]['type'] == 'street_address'
    
    def test_street_address_anonymization(self):
        """Test street address anonymization"""
        text = "I live at 123 Main Street"
        anonymized, replacements = self.anonymizer.anonymize_text(text)
        
        assert '123 Main Street' not in anonymized
        assert '[ADDRESS_REDACTED]' in anonymized
    
    def test_zip_code_detection(self):
        """Test ZIP code detection"""
        text = "ZIP code is 12345"
        detections = self.anonymizer.detect_pii(text)
        
        assert len(detections) == 1
        assert detections[0]['type'] == 'zip_code'
    
    def test_zip_code_anonymization(self):
        """Test ZIP code anonymization"""
        text = "ZIP code is 12345"
        anonymized, replacements = self.anonymizer.anonymize_text(text)
        
        assert '12345' not in anonymized
        assert '[ZIP_REDACTED]' in anonymized
    
    def test_complex_text_anonymization(self):
        """Test anonymization of complex text with multiple PII types"""
        text = """
        Customer Information:
        Name: Dr. John Smith
        Email: john.smith@example.com
        Phone: (555) 123-4567
        Address: 123 Main Street
        ZIP: 12345
        Card: 1234-5678-9012-3456
        """
        
        anonymized, replacements = self.anonymizer.anonymize_text(text)
        
        # Verify all PII is removed
        assert 'Dr. John Smith' not in anonymized
        assert 'john.smith@example.com' not in anonymized
        assert '(555) 123-4567' not in anonymized
        assert '123 Main Street' not in anonymized
        assert '12345' not in anonymized
        assert '1234-5678-9012-3456' not in anonymized
        
        # Verify replacements were made
        assert len(replacements) >= 6
