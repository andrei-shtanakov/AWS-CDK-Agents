# Opportunity Assessment Module

This document describes the opportunity assessment, forecasting, and ranking functionality implemented for the AI Market Research Platform.

## Overview

The opportunity assessment module provides comprehensive functionality for evaluating market opportunities across multiple dimensions, generating forecasts, and ranking opportunities to identify the most promising ones.

## Components

### 1. Opportunity Assessment (`shared/opportunity_assessment.py`)

Assesses market opportunities across four key dimensions:

#### Assessment Dimensions

1. **Market Size** (30% weight)
   - Calculates TAM (Total Addressable Market)
   - Calculates SAM (Serviceable Addressable Market)
   - Calculates SOM (Serviceable Obtainable Market)
   - Scores on 1-10 scale based on obtainable market size

2. **Growth Rate** (30% weight)
   - Estimates historical and projected growth rates
   - Determines growth stage (emerging, growth, mature, declining)
   - Scores based on projected growth potential

3. **Competition Intensity** (20% weight)
   - Analyzes competitor count and market concentration
   - Assesses entry barriers (low, medium, high)
   - Evaluates competitive advantage potential
   - Higher scores indicate less intense competition

4. **Capability Alignment** (20% weight)
   - Evaluates technical feasibility
   - Assesses resource availability
   - Measures strategic fit
   - Estimates time to market

#### Key Classes

- `OpportunityAssessor`: Main class for performing assessments
- `OpportunityScore`: Individual dimension score with rationale
- `OpportunityAssessment`: Complete assessment result

#### Usage Example

```python
from shared.opportunity_assessment import OpportunityAssessor
from shared.models import Insight, Trend, CompetitorData

assessor = OpportunityAssessor(
    company_capabilities=["educational_toy_design", "premium_manufacturing"]
)

assessment = assessor.assess_opportunity(
    insight=insight,
    trends=trends,
    competitors=competitors
)

print(f"Composite Score: {assessment.composite_score}/10")
print(f"Market Size Score: {assessment.market_size.score}/10")
print(f"SOM: €{assessment.market_size.serviceable_obtainable_market:,.0f}")
```

### 2. Market Forecasting (`shared/forecasting.py`)

Generates market forecasts with confidence intervals and documented assumptions.

#### Features

- **12-month forecasts**: Short-term market projections
- **36-month forecasts**: Long-term market projections
- **Confidence intervals**: Statistical bounds on projections (80%, 90%, or 95%)
- **Growth scenarios**: Conservative, moderate, and optimistic projections
- **Monthly projections**: Detailed month-by-month breakdown
- **Documented assumptions**: Key assumptions underlying each forecast

#### Key Classes

- `MarketForecaster`: Main class for generating forecasts
- `MarketForecast`: Complete forecast with projections and assumptions
- `MonthlyProjection`: Individual monthly projection with confidence interval
- `ConfidenceInterval`: Statistical bounds on forecast values
- `ForecastAssumption`: Documented assumption with impact and rationale

#### Usage Example

```python
from shared.forecasting import MarketForecaster, ForecastTimeframe

forecaster = MarketForecaster(
    confidence_level=0.80,
    volatility_factor=0.15
)

# Generate both 12 and 36 month forecasts
forecasts = forecaster.generate_all_forecasts(opportunity_assessment)

forecast_12m = forecasts["12_month"]
print(f"12-month projection: €{forecast_12m.final_value:,.0f}")
print(f"Growth: {(forecast_12m.final_value/forecast_12m.base_value - 1)*100:.1f}%")
print(f"Confidence interval: €{forecast_12m.confidence_intervals.lower_bound:,.0f} - €{forecast_12m.confidence_intervals.upper_bound:,.0f}")

# View assumptions
for assumption in forecast_12m.key_assumptions:
    print(f"- {assumption.assumption} (Impact: {assumption.impact})")
```

### 3. Opportunity Ranking (`shared/opportunity_ranking.py`)

Ranks opportunities and generates justifications for rankings.

#### Features

- **Composite scoring**: Weighted combination of dimension scores
- **Forecast integration**: Incorporates forecast potential into scoring
- **Top N selection**: Selects and ranks top opportunities
- **Justification generation**: Automatic generation of ranking rationale
- **Comparison**: Side-by-side comparison of opportunities
- **Report generation**: Comprehensive opportunity reports

#### Key Classes

- `OpportunityRanker`: Main class for ranking opportunities
- `RankedOpportunity`: Ranked opportunity with justification
- `create_opportunity_report()`: Function to create comprehensive reports

#### Usage Example

```python
from shared.opportunity_ranking import OpportunityRanker, create_opportunity_report

ranker = OpportunityRanker()

# Rank multiple opportunities
opportunities_with_forecasts = [
    (assessment1, forecasts1),
    (assessment2, forecasts2),
    (assessment3, forecasts3)
]

ranked = ranker.rank_opportunities(
    opportunities=opportunities_with_forecasts,
    limit=10
)

# Generate report
report = create_opportunity_report(ranked, include_forecasts=True)

for opp in ranked:
    print(f"#{opp.rank}: {opp.opportunity_assessment.opportunity_title}")
    print(f"  Score: {opp.composite_score:.2f}/10")
    print(f"  {opp.justification}")
```

### 4. Opportunity Pipeline (`shared/opportunity_pipeline.py`)

Complete end-to-end pipeline for processing opportunities.

#### Features

- **Single opportunity processing**: Complete analysis of one opportunity
- **Batch processing**: Process and rank multiple opportunities
- **Comparison**: Compare two opportunities side-by-side
- **Integrated workflow**: Seamlessly combines assessment, forecasting, and ranking

#### Usage Example

```python
from shared.opportunity_pipeline import OpportunityPipeline

pipeline = OpportunityPipeline(
    company_capabilities=["educational_toy_design", "premium_manufacturing"],
    confidence_level=0.80,
    volatility_factor=0.15
)

# Process multiple opportunities and get top 10
report = pipeline.process_multiple_opportunities(
    insights=insights,
    trends=trends,
    competitors=competitors,
    include_forecasts=True,
    top_n=10
)

print(f"Total opportunities assessed: {report['total_opportunities_assessed']}")
for opp in report['top_opportunities']:
    print(f"#{opp['rank']}: {opp['title']} - Score: {opp['composite_score']:.2f}")
```

## Data Flow

```
Insight + Trends + Competitors
         ↓
   OpportunityAssessor
         ↓
   OpportunityAssessment (4 dimensions scored)
         ↓
   MarketForecaster
         ↓
   MarketForecast (12m + 36m projections)
         ↓
   OpportunityRanker
         ↓
   RankedOpportunity (with justification)
```

## Scoring System

### Dimension Scores (1-10 scale)

All dimension scores are on a 1-10 scale where:
- **1-3**: Poor/Low potential
- **4-6**: Moderate potential
- **7-8**: Good potential
- **9-10**: Excellent potential

### Composite Score Calculation

The composite score is a weighted average of dimension scores:

```
Composite Score = (Market Size × 0.30) + 
                  (Growth Rate × 0.30) + 
                  (Competition × 0.20) + 
                  (Capability × 0.20) +
                  (Forecast Potential × 0.15)  [if forecasts available]
```

## Requirements Validation

This implementation satisfies the following requirements:

### Requirement 4.1 - Opportunity Assessment Dimensions
✅ Evaluates market size, growth rate, competition intensity, and capability alignment

### Requirement 4.2 - Forecast Timeframes
✅ Generates both 12-month and 36-month forecasts

### Requirement 4.3 - Opportunity Scoring
✅ Scores opportunities on 1-10 scale across multiple dimensions

### Requirement 4.4 - Forecast Metadata
✅ Provides confidence intervals and documents key assumptions

### Requirement 4.5 - Top Opportunities Ranking
✅ Ranks opportunities and selects top 10 with detailed justifications

## Testing

Comprehensive test coverage includes:

- **Unit tests**: 25 tests covering all core functionality
- **Validation tests**: Score bounds, confidence intervals, data validation
- **Integration tests**: End-to-end workflow testing
- **Edge cases**: Empty data, boundary conditions, error handling

Run tests:
```bash
pytest lambda/tests/test_opportunity_assessment.py -v
pytest lambda/tests/test_forecasting.py -v
pytest lambda/tests/test_opportunity_ranking.py -v
```

## Future Enhancements

Potential improvements for future iterations:

1. **Machine Learning Integration**: Use historical data to improve forecast accuracy
2. **Sensitivity Analysis**: Show how changes in assumptions affect forecasts
3. **Monte Carlo Simulation**: Generate probabilistic forecasts
4. **Competitive Dynamics**: Model competitive responses to market entry
5. **Risk Scoring**: Quantitative risk assessment for each opportunity
6. **Portfolio Optimization**: Recommend optimal portfolio of opportunities

## Dependencies

- Python 3.11+
- Pydantic (for data models)
- datetime, math (standard library)

No external API dependencies - all calculations are performed locally.
