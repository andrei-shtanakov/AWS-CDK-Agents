# AWS Architecture Diagram

## High-Level Architecture

```mermaid
flowchart TB
    subgraph Scheduling["Scheduling Layer"]
        EB[("EventBridge<br/>Schedules")]
    end

    subgraph Orchestration["Orchestration Layer"]
        SF["Step Functions<br/>Workflows"]
    end

    subgraph Compute["Compute Layer - Lambda Functions"]
        CM["Competitor<br/>Monitor"]
        TA["Trend<br/>Analyzer"]
        IG["Insight<br/>Generator"]
        RG["Report<br/>Generator"]
        API["API<br/>Handler"]
        DR["Data<br/>Retention"]
    end

    subgraph AI["AI/ML Services"]
        COMP["Amazon<br/>Comprehend"]
        BR["Amazon<br/>Bedrock"]
    end

    subgraph Storage["Storage Layer"]
        DDB[("DynamoDB<br/>Tables")]
        S3[("S3<br/>Bucket")]
    end

    subgraph External["External"]
        WEB["Competitor<br/>Websites"]
        EMAIL["Email<br/>Recipients"]
        DASH["React<br/>Dashboard"]
    end

    subgraph Gateway["API Layer"]
        APIGW["API Gateway"]
    end

    subgraph Monitoring["Monitoring"]
        CW["CloudWatch"]
        XRAY["X-Ray"]
        SNS["SNS"]
    end

    %% Scheduling flows
    EB -->|"Daily 2AM"| SF
    EB -->|"Weekly Mon 3AM"| SF
    EB -->|"Monthly 1st 4AM"| SF

    %% Orchestration flows
    SF -->|"Invoke"| CM
    SF -->|"Invoke"| TA
    SF -->|"Invoke"| IG
    SF -->|"Invoke"| RG

    %% Competitor Monitor flows
    WEB -->|"HTTP"| CM
    CM -->|"Raw HTML"| S3
    CM -->|"Products"| DDB

    %% Trend Analyzer flows
    S3 -->|"Read Data"| TA
    TA -->|"Sentiment"| COMP
    COMP -->|"Scores"| TA
    TA -->|"Trends"| DDB

    %% Insight Generator flows
    DDB -->|"Context"| IG
    IG -->|"Prompt"| BR
    BR -->|"Insights"| IG
    IG -->|"Store"| DDB

    %% Report Generator flows
    DDB -->|"Data"| RG
    RG -->|"Reports"| S3
    RG -->|"Send"| SES["SES"]
    SES -->|"Email"| EMAIL

    %% API flows
    DASH -->|"REST"| APIGW
    APIGW -->|"Invoke"| API
    API -->|"Query"| DDB
    API -->|"Read"| S3

    %% Data Retention flows
    DR -->|"Cleanup"| DDB
    DR -->|"Cleanup"| S3

    %% Monitoring flows
    CM & TA & IG & RG & API -.->|"Logs"| CW
    CM & TA & IG & RG & API -.->|"Traces"| XRAY
    CW -.->|"Alarms"| SNS

    %% Styling
    classDef aws fill:#FF9900,stroke:#232F3E,color:#232F3E
    classDef storage fill:#3B48CC,stroke:#232F3E,color:white
    classDef compute fill:#ED7100,stroke:#232F3E,color:white
    classDef ai fill:#01A88D,stroke:#232F3E,color:white
    classDef external fill:#666,stroke:#333,color:white

    class EB,SF,APIGW,CW,XRAY,SNS,SES aws
    class DDB,S3 storage
    class CM,TA,IG,RG,API,DR compute
    class COMP,BR ai
    class WEB,EMAIL,DASH external
```

## Data Flow Diagram

```mermaid
flowchart LR
    subgraph Input["Data Sources"]
        W["Web<br/>Scraping"]
        SM["Social Media<br/>(future)"]
        EC["E-commerce<br/>Data"]
    end

    subgraph Processing["Processing Pipeline"]
        direction TB
        P1["1. Collect"]
        P2["2. Analyze"]
        P3["3. Generate"]
        P4["4. Report"]
        P1 --> P2 --> P3 --> P4
    end

    subgraph Output["Outputs"]
        DB["Database"]
        REP["Reports"]
        API["API"]
        ALERT["Alerts"]
    end

    W --> P1
    SM --> P1
    EC --> P1

    P1 -->|"Raw Data"| DB
    P2 -->|"Trends"| DB
    P3 -->|"Insights"| DB
    P4 -->|"PDF/HTML"| REP

    DB --> API
    P4 --> ALERT
```

## AWS Services Used

```mermaid
mindmap
  root((AWS Services))
    Compute
      Lambda
        6 Functions
        Python 3.11
        Lambda Layer
    Storage
      DynamoDB
        5 Tables
        On-Demand
        GSI Indexes
      S3
        Raw Data
        Reports
        Lifecycle Policies
    AI/ML
      Comprehend
        Sentiment Analysis
        Key Phrases
      Bedrock
        Claude 3 Sonnet
        LLM Insights
    Integration
      API Gateway
        REST API
        API Keys
      EventBridge
        Schedules
        Rules
      Step Functions
        Workflows
        State Machines
    Messaging
      SES
        Email Reports
      SNS
        Alerts
    Monitoring
      CloudWatch
        Logs
        Metrics
        Alarms
        Dashboard
      X-Ray
        Tracing
    Security
      IAM
        Roles
        Policies
      Secrets Manager
        API Keys
```

## DynamoDB Tables Schema

```mermaid
erDiagram
    COMPETITORS {
        string PK "COMPETITOR#id"
        string SK "SNAPSHOT#timestamp"
        string competitor_id
        string name
        string website
        list products
        list pricing_changes
        string scrape_status
    }

    TRENDS {
        string PK "TREND#id"
        string SK "DATA#timestamp"
        string trend_name
        string category
        float sentiment_score
        int mention_count
        float growth_rate
    }

    INSIGHTS {
        string PK "INSIGHT#id"
        string SK "META"
        string insight_type
        float confidence_score
        list recommendations
        list risks
        string status
    }

    REPORTS {
        string PK "REPORT#id"
        string SK "META"
        string report_type
        string s3_key
        list recipients
        string status
    }

    WEBHOOKS {
        string PK "WEBHOOK#id"
        string SK "CONFIG"
        string url
        list events
        string status
    }

    COMPETITORS ||--o{ TRENDS : "generates"
    TRENDS ||--o{ INSIGHTS : "informs"
    INSIGHTS ||--o{ REPORTS : "included_in"
```

## Step Functions Workflows

```mermaid
stateDiagram-v2
    [*] --> DailyMonitoring: 2 AM UTC

    state DailyMonitoring {
        [*] --> MonitorCompetitors
        MonitorCompetitors --> CheckResults
        CheckResults --> Success: All OK
        CheckResults --> PartialFailure: Some failed
        PartialFailure --> NotifyTeam
        Success --> [*]
        NotifyTeam --> [*]
    }

    [*] --> WeeklyAnalysis: Monday 3 AM UTC

    state WeeklyAnalysis {
        [*] --> FetchData
        FetchData --> AnalyzeTrends
        AnalyzeTrends --> GenerateInsights
        GenerateInsights --> StoreResults
        StoreResults --> [*]
    }

    [*] --> MonthlyReporting: 1st 4 AM UTC

    state MonthlyReporting {
        [*] --> GatherData
        GatherData --> CreateReport
        CreateReport --> SendEmails
        SendEmails --> ArchiveReport
        ArchiveReport --> [*]
    }
```

## Lambda Function Details

| Function | Memory | Timeout | AI Service | Purpose |
|----------|--------|---------|------------|---------|
| CompetitorMonitor | 1 GB | 15 min | - | Web scraping |
| TrendAnalyzer | 2 GB | 15 min | Comprehend | NLP analysis |
| InsightGenerator | 2 GB | 15 min | Bedrock (Claude 3) | LLM insights |
| ReportGenerator | 1 GB | 10 min | - | Report creation |
| ApiHandler | 512 MB | 30 sec | - | REST API |
| DataRetention | 1 GB | 15 min | - | GDPR cleanup |

## Cost Breakdown by Service

```mermaid
pie title Monthly Cost Distribution (Estimated)
    "Lambda" : 30
    "DynamoDB" : 25
    "Bedrock (LLM)" : 20
    "S3" : 10
    "API Gateway" : 5
    "Comprehend" : 5
    "Other (SES, CloudWatch)" : 5
```

## Security Architecture

```mermaid
flowchart TB
    subgraph Internet
        USER["User/Dashboard"]
    end

    subgraph AWS["AWS Cloud"]
        subgraph Public["Public Subnet"]
            APIGW["API Gateway<br/>+ API Key Auth"]
        end

        subgraph Private["Private Resources"]
            LAMBDA["Lambda Functions"]
            DDB["DynamoDB<br/>(Encrypted)"]
            S3["S3<br/>(Encrypted, SSE)"]
            SM["Secrets Manager"]
        end

        subgraph IAM["IAM"]
            ROLE["Lambda<br/>Execution Role"]
            POLICY["Least Privilege<br/>Policies"]
        end
    end

    USER -->|"HTTPS + API Key"| APIGW
    APIGW -->|"Invoke"| LAMBDA
    LAMBDA -->|"IAM Role"| ROLE
    ROLE -->|"Permissions"| POLICY
    LAMBDA -->|"Read/Write"| DDB
    LAMBDA -->|"Read/Write"| S3
    LAMBDA -->|"Get Secrets"| SM

    classDef secure fill:#28a745,stroke:#1e7e34,color:white
    class DDB,S3,SM secure
```

## Network Flow

```
┌─────────────────────────────────────────────────────────────────────────┐
│                              INTERNET                                    │
└─────────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────────────────────┐
│                         API GATEWAY (REST)                               │
│                     api.execute-api.eu-central-1                         │
│                          + API Key Auth                                  │
│                          + Rate Limiting                                 │
└─────────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────────────────────┐
│                         LAMBDA FUNCTIONS                                 │
│  ┌───────────┐ ┌───────────┐ ┌───────────┐ ┌───────────┐ ┌───────────┐ │
│  │ Competitor│ │   Trend   │ │  Insight  │ │  Report   │ │    API    │ │
│  │  Monitor  │ │  Analyzer │ │ Generator │ │ Generator │ │  Handler  │ │
│  └─────┬─────┘ └─────┬─────┘ └─────┬─────┘ └─────┬─────┘ └─────┬─────┘ │
│        │             │             │             │             │       │
│        └─────────────┴──────┬──────┴─────────────┴─────────────┘       │
│                             │                                           │
│                    ┌────────┴────────┐                                  │
│                    │  Lambda Layer   │                                  │
│                    │  (Dependencies) │                                  │
│                    └─────────────────┘                                  │
└─────────────────────────────────────────────────────────────────────────┘
                                    │
          ┌─────────────────────────┼─────────────────────────┐
          │                         │                         │
          ▼                         ▼                         ▼
┌─────────────────┐     ┌─────────────────┐     ┌─────────────────┐
│    DynamoDB     │     │       S3        │     │  AI Services    │
│                 │     │                 │     │                 │
│ • Competitors   │     │ • Raw HTML      │     │ • Comprehend    │
│ • Trends        │     │ • Reports       │     │ • Bedrock       │
│ • Insights      │     │ • Layer ZIP     │     │   (Claude 3)    │
│ • Reports       │     │                 │     │                 │
│ • Webhooks      │     │                 │     │                 │
└─────────────────┘     └─────────────────┘     └─────────────────┘
```

## Deployment Dependencies

```mermaid
flowchart BT
    subgraph Stacks["CDK Stacks (Deploy Order)"]
        DATA["1. DataStack<br/>(DynamoDB, S3)"]
        COMPUTE["2. ComputeStack<br/>(Lambda, Layer)"]
        ORCH["3. OrchestrationStack<br/>(Step Functions)"]
        API["4. ApiStack<br/>(API Gateway)"]
        MON["5. MonitoringStack<br/>(CloudWatch)"]
    end

    DATA --> COMPUTE
    COMPUTE --> ORCH
    DATA --> API
    COMPUTE --> API
    ORCH --> MON
    API --> MON
    COMPUTE --> MON
```

---

## ASCII Architecture (Text Version)

```
╔══════════════════════════════════════════════════════════════════════════════╗
║                        AI MARKET INTELLIGENCE PLATFORM                        ║
╠══════════════════════════════════════════════════════════════════════════════╣
║                                                                              ║
║  ┌─────────────────────────────────────────────────────────────────────────┐ ║
║  │                         SCHEDULING LAYER                                 │ ║
║  │                                                                         │ ║
║  │    EventBridge Schedules                                                │ ║
║  │    ├── Daily:   2 AM UTC  ──► Competitor Monitoring                     │ ║
║  │    ├── Weekly:  Mon 3 AM  ──► Trend Analysis                            │ ║
║  │    └── Monthly: 1st 4 AM  ──► Report Generation                         │ ║
║  └─────────────────────────────────────────────────────────────────────────┘ ║
║                                      │                                       ║
║                                      ▼                                       ║
║  ┌─────────────────────────────────────────────────────────────────────────┐ ║
║  │                       ORCHESTRATION LAYER                                │ ║
║  │                                                                         │ ║
║  │    Step Functions Workflows                                             │ ║
║  │    ├── DailyMonitoringWorkflow                                          │ ║
║  │    ├── WeeklyAnalysisWorkflow                                           │ ║
║  │    └── MonthlyReportingWorkflow                                         │ ║
║  └─────────────────────────────────────────────────────────────────────────┘ ║
║                                      │                                       ║
║                                      ▼                                       ║
║  ┌─────────────────────────────────────────────────────────────────────────┐ ║
║  │                          COMPUTE LAYER                                   │ ║
║  │                                                                         │ ║
║  │  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐    │ ║
║  │  │ Competitor  │  │    Trend    │  │   Insight   │  │   Report    │    │ ║
║  │  │   Monitor   │  │   Analyzer  │  │  Generator  │  │  Generator  │    │ ║
║  │  │             │  │             │  │             │  │             │    │ ║
║  │  │ • Scraping  │  │ • Sentiment │  │ • LLM Call  │  │ • Templates │    │ ║
║  │  │ • Extract   │  │ • Phrases   │  │ • Insights  │  │ • Charts    │    │ ║
║  │  │ • Store     │  │ • Trends    │  │ • Recommend │  │ • Email     │    │ ║
║  │  └──────┬──────┘  └──────┬──────┘  └──────┬──────┘  └──────┬──────┘    │ ║
║  │         │                │                │                │           │ ║
║  │  ┌─────────────┐  ┌─────────────┐                                      │ ║
║  │  │     API     │  │    Data     │         Lambda Layer                 │ ║
║  │  │   Handler   │  │  Retention  │    (shared dependencies)             │ ║
║  │  └─────────────┘  └─────────────┘                                      │ ║
║  └─────────────────────────────────────────────────────────────────────────┘ ║
║         │                │                │                │                 ║
║         │                │                │                │                 ║
║         ▼                ▼                ▼                ▼                 ║
║  ┌─────────────────────────────────────────────────────────────────────────┐ ║
║  │                          AI/ML SERVICES                                  │ ║
║  │                                                                         │ ║
║  │    ┌────────────────────────┐    ┌────────────────────────┐            │ ║
║  │    │    AWS Comprehend      │    │     AWS Bedrock        │            │ ║
║  │    │                        │    │                        │            │ ║
║  │    │  • Sentiment Analysis  │    │  • Claude 3 Sonnet     │            │ ║
║  │    │  • Key Phrase Extract  │    │  • LLM Inference       │            │ ║
║  │    │  • Entity Recognition  │    │  • Insight Generation  │            │ ║
║  │    └────────────────────────┘    └────────────────────────┘            │ ║
║  └─────────────────────────────────────────────────────────────────────────┘ ║
║                                      │                                       ║
║                                      ▼                                       ║
║  ┌─────────────────────────────────────────────────────────────────────────┐ ║
║  │                          STORAGE LAYER                                   │ ║
║  │                                                                         │ ║
║  │    ┌────────────────────────┐    ┌────────────────────────┐            │ ║
║  │    │      DynamoDB          │    │         S3             │            │ ║
║  │    │                        │    │                        │            │ ║
║  │    │  • Competitors Table   │    │  • Raw HTML data       │            │ ║
║  │    │  • Trends Table        │    │  • Generated reports   │            │ ║
║  │    │  • Insights Table      │    │  • Lambda Layer ZIP    │            │ ║
║  │    │  • Reports Table       │    │  • Archived data       │            │ ║
║  │    │  • Webhooks Table      │    │                        │            │ ║
║  │    └────────────────────────┘    └────────────────────────┘            │ ║
║  └─────────────────────────────────────────────────────────────────────────┘ ║
║                                      │                                       ║
║                                      ▼                                       ║
║  ┌─────────────────────────────────────────────────────────────────────────┐ ║
║  │                            API LAYER                                     │ ║
║  │                                                                         │ ║
║  │    API Gateway (REST)                                                   │ ║
║  │    ├── GET  /api/competitors                                            │ ║
║  │    ├── GET  /api/competitors/{id}                                       │ ║
║  │    ├── GET  /api/trends                                                 │ ║
║  │    ├── GET  /api/insights                                               │ ║
║  │    ├── POST /api/reports/generate                                       │ ║
║  │    └── GET  /api/metrics                                                │ ║
║  │                                                                         │ ║
║  │    Authentication: API Key                                              │ ║
║  │    Rate Limit: 100 req/sec                                              │ ║
║  └─────────────────────────────────────────────────────────────────────────┘ ║
║                                      │                                       ║
║                                      ▼                                       ║
║  ┌─────────────────────────────────────────────────────────────────────────┐ ║
║  │                         PRESENTATION LAYER                               │ ║
║  │                                                                         │ ║
║  │    React Dashboard                                                      │ ║
║  │    ├── Overview      (metrics, recent updates)                          │ ║
║  │    ├── Competitors   (pricing, features)                                │ ║
║  │    ├── Trends        (charts, sentiment)                                │ ║
║  │    ├── Insights      (AI recommendations)                               │ ║
║  │    ├── Reports       (generate, download)                               │ ║
║  │    ├── System Health (monitoring)                                       │ ║
║  │    └── Settings      (configuration)                                    │ ║
║  └─────────────────────────────────────────────────────────────────────────┘ ║
║                                                                              ║
╠══════════════════════════════════════════════════════════════════════════════╣
║                           MONITORING & SECURITY                              ║
║                                                                              ║
║  CloudWatch          X-Ray             SNS              IAM                  ║
║  ├── Logs            ├── Traces        ├── Alerts       ├── Roles            ║
║  ├── Metrics         └── Service Map   └── Notifications└── Policies         ║
║  ├── Alarms                                                                  ║
║  └── Dashboard       Secrets Manager   SES                                   ║
║                      └── API Keys      └── Email Reports                     ║
╚══════════════════════════════════════════════════════════════════════════════╝
```

## Data Flow Summary

```
┌──────────────┐     ┌──────────────┐     ┌──────────────┐     ┌──────────────┐
│   COLLECT    │────►│   ANALYZE    │────►│   GENERATE   │────►│   DELIVER    │
│              │     │              │     │              │     │              │
│ • Scrape web │     │ • Comprehend │     │ • Bedrock    │     │ • API        │
│ • Store HTML │     │ • Sentiment  │     │ • Claude 3   │     │ • Dashboard  │
│ • Extract    │     │ • Keywords   │     │ • Insights   │     │ • Email      │
│   products   │     │ • Trends     │     │ • Recommend  │     │ • Reports    │
└──────────────┘     └──────────────┘     └──────────────┘     └──────────────┘
       │                    │                    │                    │
       ▼                    ▼                    ▼                    ▼
   DynamoDB +           DynamoDB            DynamoDB              S3 + SES
      S3
```
