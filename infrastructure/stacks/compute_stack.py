"""
Compute Stack - Lambda functions for AI agents
"""
from aws_cdk import (
    Stack,
    Duration,
    aws_lambda as lambda_,
    aws_iam as iam,
    aws_logs as logs,
    aws_sqs as sqs,
)
from constructs import Construct
from .data_stack import DataStack


class ComputeStack(Stack):
    """
    Compute layer with Lambda functions for AI agents
    """

    def __init__(
        self,
        scope: Construct,
        construct_id: str,
        data_stack: DataStack,
        **kwargs
    ) -> None:
        super().__init__(scope, construct_id, **kwargs)

        # Lambda Layer with common dependencies and shared modules
        # Dependencies installed locally with: uv pip install -r requirements.txt --target layer/python
        # Shared modules copied with: cp -r shared layer/python/
        dependencies_layer = lambda_.LayerVersion(
            self,
            "DependenciesLayer",
            code=lambda_.Code.from_asset("../lambda/layer"),
            compatible_runtimes=[lambda_.Runtime.PYTHON_3_11],
            description="Common Python dependencies and shared modules for Lambda functions"
        )

        # Dead Letter Queue for failed Lambda executions
        self.dlq = sqs.Queue(
            self,
            "AgentDLQ",
            queue_name="market-intel-agent-dlq",
            retention_period=Duration.days(14),
            visibility_timeout=Duration.minutes(5)
        )

        # Common Lambda execution role
        lambda_role = iam.Role(
            self,
            "AgentExecutionRole",
            assumed_by=iam.ServicePrincipal("lambda.amazonaws.com"),
            managed_policies=[
                iam.ManagedPolicy.from_aws_managed_policy_name(
                    "service-role/AWSLambdaBasicExecutionRole"
                ),
                iam.ManagedPolicy.from_aws_managed_policy_name(
                    "AWSXRayDaemonWriteAccess"
                )
            ]
        )

        # Grant permissions to access data resources
        data_stack.data_bucket.grant_read_write(lambda_role)
        data_stack.competitors_table.grant_read_write_data(lambda_role)
        data_stack.trends_table.grant_read_write_data(lambda_role)
        data_stack.insights_table.grant_read_write_data(lambda_role)
        data_stack.reports_table.grant_read_write_data(lambda_role)
        data_stack.webhooks_table.grant_read_write_data(lambda_role)

        # Grant Bedrock access for LLM
        lambda_role.add_to_policy(
            iam.PolicyStatement(
                effect=iam.Effect.ALLOW,
                actions=[
                    "bedrock:InvokeModel",
                    "bedrock:InvokeModelWithResponseStream"
                ],
                resources=["*"]
            )
        )

        # Grant Comprehend access for NLP
        lambda_role.add_to_policy(
            iam.PolicyStatement(
                effect=iam.Effect.ALLOW,
                actions=[
                    "comprehend:DetectSentiment",
                    "comprehend:DetectEntities",
                    "comprehend:DetectKeyPhrases"
                ],
                resources=["*"]
            )
        )

        # Grant Secrets Manager access
        lambda_role.add_to_policy(
            iam.PolicyStatement(
                effect=iam.Effect.ALLOW,
                actions=[
                    "secretsmanager:GetSecretValue"
                ],
                resources=[
                    f"arn:aws:secretsmanager:{self.region}:{self.account}:secret:market-intel/*"
                ]
            )
        )

        # Grant SES access for email
        lambda_role.add_to_policy(
            iam.PolicyStatement(
                effect=iam.Effect.ALLOW,
                actions=[
                    "ses:SendEmail",
                    "ses:SendRawEmail"
                ],
                resources=["*"]
            )
        )

        # Grant SQS access for DLQ
        self.dlq.grant_send_messages(lambda_role)

        # Grant SNS access for alerts
        lambda_role.add_to_policy(
            iam.PolicyStatement(
                effect=iam.Effect.ALLOW,
                actions=[
                    "sns:Publish"
                ],
                resources=[
                    f"arn:aws:sns:{self.region}:{self.account}:market-intel-*"
                ]
            )
        )

        # Common Lambda environment variables
        common_env = {
            "DATA_BUCKET": data_stack.data_bucket.bucket_name,
            "COMPETITORS_TABLE": data_stack.competitors_table.table_name,
            "TRENDS_TABLE": data_stack.trends_table.table_name,
            "INSIGHTS_TABLE": data_stack.insights_table.table_name,
            "REPORTS_TABLE": data_stack.reports_table.table_name,
            "WEBHOOKS_TABLE": data_stack.webhooks_table.table_name,
            "DLQ_URL": self.dlq.queue_url,
        }

        # Competitor Monitor Agent Lambda
        self.competitor_monitor = lambda_.Function(
            self,
            "CompetitorMonitorAgent",
            runtime=lambda_.Runtime.PYTHON_3_11,
            handler="index.handler",
            code=lambda_.Code.from_asset("../lambda/competitor_monitor"),
            role=lambda_role,
            layers=[dependencies_layer],
            timeout=Duration.minutes(15),
            memory_size=1024,
            environment=common_env,
            tracing=lambda_.Tracing.ACTIVE,
            log_retention=logs.RetentionDays.ONE_WEEK,
            dead_letter_queue=self.dlq,
            description="Monitors competitor websites and collects product data"
        )

        # Trend Analyzer Agent Lambda
        self.trend_analyzer = lambda_.Function(
            self,
            "TrendAnalyzerAgent",
            runtime=lambda_.Runtime.PYTHON_3_11,
            handler="index.handler",
            code=lambda_.Code.from_asset("../lambda/trend_analyzer"),
            role=lambda_role,
            layers=[dependencies_layer],
            timeout=Duration.minutes(15),
            memory_size=2048,
            environment=common_env,
            tracing=lambda_.Tracing.ACTIVE,
            log_retention=logs.RetentionDays.ONE_WEEK,
            dead_letter_queue=self.dlq,
            description="Analyzes market trends from social media and e-commerce data"
        )

        # Insight Generator Agent Lambda
        self.insight_generator = lambda_.Function(
            self,
            "InsightGeneratorAgent",
            runtime=lambda_.Runtime.PYTHON_3_11,
            handler="index.handler",
            code=lambda_.Code.from_asset("../lambda/insight_generator"),
            role=lambda_role,
            layers=[dependencies_layer],
            timeout=Duration.minutes(15),
            memory_size=2048,
            environment=common_env,
            tracing=lambda_.Tracing.ACTIVE,
            log_retention=logs.RetentionDays.ONE_WEEK,
            dead_letter_queue=self.dlq,
            description="Generates AI-powered insights and recommendations using LLM"
        )

        # Report Generator Agent Lambda
        self.report_generator = lambda_.Function(
            self,
            "ReportGeneratorAgent",
            runtime=lambda_.Runtime.PYTHON_3_11,
            handler="index.handler",
            code=lambda_.Code.from_asset("../lambda/report_generator"),
            role=lambda_role,
            layers=[dependencies_layer],
            timeout=Duration.minutes(10),
            memory_size=1024,
            environment=common_env,
            tracing=lambda_.Tracing.ACTIVE,
            log_retention=logs.RetentionDays.ONE_WEEK,
            dead_letter_queue=self.dlq,
            description="Generates and distributes market intelligence reports"
        )

        # API Handler Lambda (for dashboard API)
        self.api_handler = lambda_.Function(
            self,
            "ApiHandler",
            runtime=lambda_.Runtime.PYTHON_3_11,
            handler="index.handler",
            code=lambda_.Code.from_asset("../lambda/api_handler"),
            role=lambda_role,
            layers=[dependencies_layer],
            timeout=Duration.seconds(30),
            memory_size=512,
            environment=common_env,
            tracing=lambda_.Tracing.ACTIVE,
            log_retention=logs.RetentionDays.ONE_WEEK,
            dead_letter_queue=self.dlq,
            description="Handles API Gateway requests for dashboard"
        )

        # Data Retention Lambda (for GDPR compliance)
        self.data_retention = lambda_.Function(
            self,
            "DataRetentionAgent",
            runtime=lambda_.Runtime.PYTHON_3_11,
            handler="index.lambda_handler",
            code=lambda_.Code.from_asset("../lambda/data_retention"),
            role=lambda_role,
            layers=[dependencies_layer],
            timeout=Duration.minutes(15),
            memory_size=512,
            environment={
                **common_env,
                "DYNAMODB_TABLE_NAME": data_stack.competitors_table.table_name,
                "S3_BUCKET_NAME": data_stack.data_bucket.bucket_name,
                "RETENTION_DAYS": "730",  # 24 months
                "DRY_RUN": "false"
            },
            tracing=lambda_.Tracing.ACTIVE,
            log_retention=logs.RetentionDays.ONE_MONTH,
            dead_letter_queue=self.dlq,
            description="Enforces data retention policies by deleting data older than 24 months"
        )
