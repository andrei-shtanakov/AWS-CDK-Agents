"""
Data models for the AI Market Research Platform.

These Pydantic models define the structure for all data entities in the system,
including validation rules, serialization/deserialization, and metadata fields.
"""

from datetime import datetime
from typing import List, Dict, Optional, Any
from enum import Enum
from pydantic import BaseModel, Field, field_validator, ConfigDict


class Currency(str, Enum):
    """Supported currencies"""
    EUR = "EUR"
    USD = "USD"
    GBP = "GBP"


class SentimentDistribution(BaseModel):
    """Sentiment distribution breakdown"""
    positive: float = Field(ge=0.0, le=1.0)
    neutral: float = Field(ge=0.0, le=1.0)
    negative: float = Field(ge=0.0, le=1.0)
    
    @field_validator('positive', 'neutral', 'negative')
    @classmethod
    def validate_probability(cls, v: float) -> float:
        """Ensure probabilities are between 0 and 1"""
        if not 0.0 <= v <= 1.0:
            raise ValueError(f"Probability must be between 0 and 1, got {v}")
        return v


class Product(BaseModel):
    """Product data model"""
    model_config = ConfigDict(str_strip_whitespace=True)
    
    product_id: str = Field(..., min_length=1, description="Unique product identifier")
    name: str = Field(..., min_length=1, description="Product name")
    price: float = Field(..., gt=0, description="Product price")
    currency: Currency = Field(default=Currency.EUR, description="Price currency")
    age_range: str = Field(..., description="Target age range (e.g., '10-16')")
    category: str = Field(..., min_length=1, description="Product category")
    features: List[str] = Field(default_factory=list, description="Product features")
    url: str = Field(..., description="Product URL")
    first_seen: datetime = Field(default_factory=datetime.utcnow, description="First detection timestamp")
    last_updated: datetime = Field(default_factory=datetime.utcnow, description="Last update timestamp")
    
    def to_dynamodb(self) -> Dict[str, Any]:
        """Convert to DynamoDB format"""
        data = self.model_dump()
        data['first_seen'] = self.first_seen.isoformat()
        data['last_updated'] = self.last_updated.isoformat()
        return data
    
    @classmethod
    def from_dynamodb(cls, data: Dict[str, Any]) -> 'Product':
        """Create from DynamoDB format"""
        if isinstance(data.get('first_seen'), str):
            data['first_seen'] = datetime.fromisoformat(data['first_seen'])
        if isinstance(data.get('last_updated'), str):
            data['last_updated'] = datetime.fromisoformat(data['last_updated'])
        return cls(**data)


class PriceChange(BaseModel):
    """Price change record"""
    product_id: str = Field(..., min_length=1)
    old_price: float = Field(..., gt=0)
    new_price: float = Field(..., gt=0)
    change_date: datetime = Field(default_factory=datetime.utcnow)
    change_percent: float = Field(...)
    
    def to_dynamodb(self) -> Dict[str, Any]:
        """Convert to DynamoDB format"""
        data = self.model_dump()
        data['change_date'] = self.change_date.isoformat()
        return data
    
    @classmethod
    def from_dynamodb(cls, data: Dict[str, Any]) -> 'PriceChange':
        """Create from DynamoDB format"""
        if isinstance(data.get('change_date'), str):
            data['change_date'] = datetime.fromisoformat(data['change_date'])
        return cls(**data)


class CompetitorData(BaseModel):
    """Competitor data snapshot"""
    model_config = ConfigDict(str_strip_whitespace=True)
    
    competitor_id: str = Field(..., min_length=1, description="Unique competitor identifier")
    name: str = Field(..., min_length=1, description="Competitor name")
    website: str = Field(..., description="Competitor website URL")
    snapshot_timestamp: datetime = Field(default_factory=datetime.utcnow, description="Snapshot timestamp")
    products: List[Product] = Field(default_factory=list, description="List of products")
    pricing_changes: List[PriceChange] = Field(default_factory=list, description="Price changes detected")
    raw_data_s3_key: Optional[str] = Field(None, description="S3 key for raw HTML/JSON data")
    scrape_duration_ms: Optional[int] = Field(None, ge=0, description="Scraping duration in milliseconds")
    scrape_status: str = Field(default="success", description="Scraping status")
    
    def to_dynamodb(self) -> Dict[str, Any]:
        """Convert to DynamoDB format"""
        data = self.model_dump()
        data['snapshot_timestamp'] = self.snapshot_timestamp.isoformat()
        data['products'] = [p.to_dynamodb() for p in self.products]
        data['pricing_changes'] = [pc.to_dynamodb() for pc in self.pricing_changes]
        # Create partition and sort keys
        data['PK'] = f"COMPETITOR#{self.competitor_id}"
        data['SK'] = f"SNAPSHOT#{self.snapshot_timestamp.isoformat()}"
        return data
    
    @classmethod
    def from_dynamodb(cls, data: Dict[str, Any]) -> 'CompetitorData':
        """Create from DynamoDB format"""
        # Remove DynamoDB keys
        data.pop('PK', None)
        data.pop('SK', None)
        
        if isinstance(data.get('snapshot_timestamp'), str):
            data['snapshot_timestamp'] = datetime.fromisoformat(data['snapshot_timestamp'])
        if 'products' in data:
            data['products'] = [Product.from_dynamodb(p) for p in data['products']]
        if 'pricing_changes' in data:
            data['pricing_changes'] = [PriceChange.from_dynamodb(pc) for pc in data['pricing_changes']]
        return cls(**data)


class SampleMention(BaseModel):
    """Sample social media mention"""
    text: str = Field(..., min_length=1)
    source: str = Field(..., min_length=1)
    sentiment: float = Field(..., ge=-1.0, le=1.0)
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    
    def to_dynamodb(self) -> Dict[str, Any]:
        """Convert to DynamoDB format"""
        data = self.model_dump()
        data['timestamp'] = self.timestamp.isoformat()
        return data
    
    @classmethod
    def from_dynamodb(cls, data: Dict[str, Any]) -> 'SampleMention':
        """Create from DynamoDB format"""
        if isinstance(data.get('timestamp'), str):
            data['timestamp'] = datetime.fromisoformat(data['timestamp'])
        return cls(**data)


class Trend(BaseModel):
    """Market trend data model"""
    model_config = ConfigDict(str_strip_whitespace=True)
    
    trend_id: str = Field(..., min_length=1, description="Unique trend identifier")
    topic: str = Field(..., min_length=1, description="Trend topic")
    category: str = Field(..., min_length=1, description="Trend category")
    date: datetime = Field(default_factory=datetime.utcnow, description="Trend date")
    sentiment_score: float = Field(..., ge=-1.0, le=1.0, description="Overall sentiment score")
    sentiment_distribution: SentimentDistribution = Field(..., description="Sentiment breakdown")
    mention_count: int = Field(..., ge=0, description="Number of mentions")
    growth_rate: float = Field(..., description="Growth rate (can be negative)")
    related_keywords: List[str] = Field(default_factory=list, description="Related keywords")
    data_sources: List[str] = Field(default_factory=list, description="Data sources")
    geographic_distribution: Dict[str, float] = Field(default_factory=dict, description="Geographic distribution")
    age_group_interest: Dict[str, float] = Field(default_factory=dict, description="Age group interest")
    confidence: float = Field(..., ge=0.0, le=1.0, description="Confidence score")
    sample_mentions: List[SampleMention] = Field(default_factory=list, description="Sample mentions")
    
    def to_dynamodb(self) -> Dict[str, Any]:
        """Convert to DynamoDB format"""
        data = self.model_dump()
        data['date'] = self.date.isoformat()
        data['sentiment_distribution'] = self.sentiment_distribution.model_dump()
        data['sample_mentions'] = [sm.to_dynamodb() for sm in self.sample_mentions]
        # Create partition and sort keys
        data['PK'] = f"TREND#{self.topic.replace(' ', '_')}"
        data['SK'] = f"DATE#{self.date.isoformat()}"
        return data
    
    @classmethod
    def from_dynamodb(cls, data: Dict[str, Any]) -> 'Trend':
        """Create from DynamoDB format"""
        # Remove DynamoDB keys
        data.pop('PK', None)
        data.pop('SK', None)
        
        if isinstance(data.get('date'), str):
            data['date'] = datetime.fromisoformat(data['date'])
        if 'sentiment_distribution' in data and isinstance(data['sentiment_distribution'], dict):
            data['sentiment_distribution'] = SentimentDistribution(**data['sentiment_distribution'])
        if 'sample_mentions' in data:
            data['sample_mentions'] = [SampleMention.from_dynamodb(sm) for sm in data['sample_mentions']]
        return cls(**data)


class TargetMarket(BaseModel):
    """Target market definition"""
    segment: str = Field(..., min_length=1)
    age_group: str = Field(..., min_length=1)
    income_level: str = Field(..., min_length=1)
    geographic_focus: List[str] = Field(default_factory=list)


class MarketSizeEstimate(BaseModel):
    """Market size estimate"""
    value: float = Field(..., gt=0)
    currency: Currency = Field(default=Currency.EUR)
    timeframe: str = Field(..., min_length=1)
    confidence: float = Field(..., ge=0.0, le=1.0)


class Recommendation(BaseModel):
    """Action recommendation"""
    action: str = Field(..., min_length=1)
    priority: str = Field(..., min_length=1)
    timeline: str = Field(..., min_length=1)
    estimated_cost: Optional[str] = None
    rationale: Optional[str] = None


class Risk(BaseModel):
    """Risk assessment"""
    risk: str = Field(..., min_length=1)
    probability: str = Field(..., min_length=1)
    impact: str = Field(..., min_length=1)
    mitigation: str = Field(..., min_length=1)


class SupportingData(BaseModel):
    """Supporting data references"""
    trends: List[str] = Field(default_factory=list)
    competitor_gaps: List[str] = Field(default_factory=list)
    customer_requests: List[str] = Field(default_factory=list)


class Insight(BaseModel):
    """AI-generated insight data model"""
    model_config = ConfigDict(str_strip_whitespace=True)
    
    insight_id: str = Field(..., min_length=1, description="Unique insight identifier")
    type: str = Field(..., min_length=1, description="Insight type")
    title: str = Field(..., min_length=1, description="Insight title")
    description: str = Field(..., min_length=1, description="Detailed description")
    target_market: TargetMarket = Field(..., description="Target market")
    market_size_estimate: MarketSizeEstimate = Field(..., description="Market size estimate")
    confidence_score: int = Field(..., ge=0, le=100, description="Confidence score (0-100)")
    supporting_data: SupportingData = Field(..., description="Supporting data references")
    recommendations: List[Recommendation] = Field(default_factory=list, description="Action recommendations")
    risks: List[Risk] = Field(default_factory=list, description="Risk assessments")
    generated_at: datetime = Field(default_factory=datetime.utcnow, description="Generation timestamp")
    generated_by: str = Field(..., min_length=1, description="Generator agent identifier")
    model_used: str = Field(..., min_length=1, description="LLM model used")
    prompt_tokens: Optional[int] = Field(None, ge=0, description="Prompt tokens used")
    completion_tokens: Optional[int] = Field(None, ge=0, description="Completion tokens used")
    status: str = Field(default="active", description="Insight status")
    
    @field_validator('confidence_score')
    @classmethod
    def validate_confidence_score(cls, v: int) -> int:
        """Ensure confidence score is between 0 and 100"""
        if not 0 <= v <= 100:
            raise ValueError(f"Confidence score must be between 0 and 100, got {v}")
        return v
    
    def to_dynamodb(self) -> Dict[str, Any]:
        """Convert to DynamoDB format"""
        data = self.model_dump()
        data['generated_at'] = self.generated_at.isoformat()
        data['target_market'] = self.target_market.model_dump()
        data['market_size_estimate'] = self.market_size_estimate.model_dump()
        data['supporting_data'] = self.supporting_data.model_dump()
        data['recommendations'] = [r.model_dump() for r in self.recommendations]
        data['risks'] = [r.model_dump() for r in self.risks]
        # Create partition and sort keys
        data['PK'] = f"INSIGHT#{self.insight_id}"
        data['SK'] = "VERSION#v1"
        return data
    
    @classmethod
    def from_dynamodb(cls, data: Dict[str, Any]) -> 'Insight':
        """Create from DynamoDB format"""
        # Remove DynamoDB keys
        data.pop('PK', None)
        data.pop('SK', None)
        
        if isinstance(data.get('generated_at'), str):
            data['generated_at'] = datetime.fromisoformat(data['generated_at'])
        if 'target_market' in data and isinstance(data['target_market'], dict):
            data['target_market'] = TargetMarket(**data['target_market'])
        if 'market_size_estimate' in data and isinstance(data['market_size_estimate'], dict):
            data['market_size_estimate'] = MarketSizeEstimate(**data['market_size_estimate'])
        if 'supporting_data' in data and isinstance(data['supporting_data'], dict):
            data['supporting_data'] = SupportingData(**data['supporting_data'])
        if 'recommendations' in data:
            data['recommendations'] = [Recommendation(**r) for r in data['recommendations']]
        if 'risks' in data:
            data['risks'] = [Risk(**r) for r in data['risks']]
        return cls(**data)


class ReportSection(BaseModel):
    """Report section"""
    title: str = Field(..., min_length=1)
    content_preview: str = Field(..., min_length=1)


class ReportSummary(BaseModel):
    """Report summary statistics"""
    new_competitors_monitored: int = Field(default=0, ge=0)
    pricing_changes_detected: int = Field(default=0, ge=0)
    new_trends_identified: int = Field(default=0, ge=0)
    insights_generated: int = Field(default=0, ge=0)
    high_priority_alerts: int = Field(default=0, ge=0)


class DateRange(BaseModel):
    """Date range"""
    start: datetime
    end: datetime
    
    def to_dynamodb(self) -> Dict[str, Any]:
        """Convert to DynamoDB format"""
        return {
            'start': self.start.isoformat(),
            'end': self.end.isoformat()
        }
    
    @classmethod
    def from_dynamodb(cls, data: Dict[str, Any]) -> 'DateRange':
        """Create from DynamoDB format"""
        if isinstance(data.get('start'), str):
            data['start'] = datetime.fromisoformat(data['start'])
        if isinstance(data.get('end'), str):
            data['end'] = datetime.fromisoformat(data['end'])
        return cls(**data)


class Report(BaseModel):
    """Report data model"""
    model_config = ConfigDict(str_strip_whitespace=True)
    
    report_id: str = Field(..., min_length=1, description="Unique report identifier")
    report_type: str = Field(..., min_length=1, description="Report type (weekly, monthly, alert)")
    title: str = Field(..., min_length=1, description="Report title")
    date_range: DateRange = Field(..., description="Report date range")
    generated_at: datetime = Field(default_factory=datetime.utcnow, description="Generation timestamp")
    generated_by: str = Field(..., min_length=1, description="Generator agent identifier")
    recipients: List[str] = Field(default_factory=list, description="Email recipients")
    delivery_status: str = Field(default="pending", description="Delivery status")
    s3_html_key: Optional[str] = Field(None, description="S3 key for HTML report")
    s3_pdf_key: Optional[str] = Field(None, description="S3 key for PDF report")
    summary: ReportSummary = Field(default_factory=ReportSummary, description="Report summary")
    sections: List[ReportSection] = Field(default_factory=list, description="Report sections")
    
    def to_dynamodb(self) -> Dict[str, Any]:
        """Convert to DynamoDB format"""
        data = self.model_dump()
        data['date_range'] = self.date_range.to_dynamodb()
        data['generated_at'] = self.generated_at.isoformat()
        data['summary'] = self.summary.model_dump()
        data['sections'] = [s.model_dump() for s in self.sections]
        # Create partition and sort keys
        data['PK'] = f"REPORT#{self.report_id}"
        data['SK'] = "METADATA"
        return data
    
    @classmethod
    def from_dynamodb(cls, data: Dict[str, Any]) -> 'Report':
        """Create from DynamoDB format"""
        # Remove DynamoDB keys
        data.pop('PK', None)
        data.pop('SK', None)
        
        if isinstance(data.get('generated_at'), str):
            data['generated_at'] = datetime.fromisoformat(data['generated_at'])
        if 'date_range' in data and isinstance(data['date_range'], dict):
            data['date_range'] = DateRange.from_dynamodb(data['date_range'])
        if 'summary' in data and isinstance(data['summary'], dict):
            data['summary'] = ReportSummary(**data['summary'])
        if 'sections' in data:
            data['sections'] = [ReportSection(**s) for s in data['sections']]
        return cls(**data)
