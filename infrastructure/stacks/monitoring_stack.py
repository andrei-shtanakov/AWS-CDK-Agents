"""
Monitoring Stack - CloudWatch dashboards, alarms, and X-Ray tracing
"""
from aws_cdk import (
    Stack,
    Duration,
    aws_cloudwatch as cloudwatch,
    aws_cloudwatch_actions as cw_actions,
    aws_sns as sns,
    aws_sns_subscriptions as subscriptions,
    aws_logs as logs,
    aws_budgets as budgets,
)
from constructs import Construct
from .compute_stack import ComputeStack
from .orchestration_stack import OrchestrationStack
from .api_stack import ApiStack


class MonitoringStack(Stack):
    """
    Monitoring, logging, and alerting infrastructure
    """

    def __init__(
        self,
        scope: Construct,
        construct_id: str,
        compute_stack: ComputeStack,
        orchestration_stack: OrchestrationStack,
        api_stack: ApiStack,
        **kwargs
    ) -> None:
        super().__init__(scope, construct_id, **kwargs)

        # SNS Topic for alerts
        alert_topic = sns.Topic(
            self,
            "AlertTopic",
            display_name="Market Intelligence Alerts",
            topic_name="market-intel-alerts"
        )

        # Add email subscription (configure via console or parameter)
        # alert_topic.add_subscription(
        #     subscriptions.EmailSubscription("ops@buildlearn.com")
        # )

        # CloudWatch Log Groups (already created by Lambda, but we define retention)
        # These are created automatically by the Lambda functions with retention set

        # Custom Metric Namespace
        metric_namespace = "MarketIntelligence"

        # Custom metrics for agent success rates
        def create_agent_success_metric(agent_name: str):
            return cloudwatch.Metric(
                namespace=metric_namespace,
                metric_name="AgentSuccess",
                dimensions_map={"AgentName": agent_name},
                statistic="Sum",
                period=Duration.minutes(5)
            )
        
        def create_agent_failure_metric(agent_name: str):
            return cloudwatch.Metric(
                namespace=metric_namespace,
                metric_name="AgentFailure",
                dimensions_map={"AgentName": agent_name},
                statistic="Sum",
                period=Duration.minutes(5)
            )
        
        def create_agent_execution_time_metric(agent_name: str):
            return cloudwatch.Metric(
                namespace=metric_namespace,
                metric_name="AgentExecutionTime",
                dimensions_map={"AgentName": agent_name},
                statistic="Average",
                period=Duration.minutes(5)
            )

        # CloudWatch Dashboard
        dashboard = cloudwatch.Dashboard(
            self,
            "OperationalDashboard",
            dashboard_name="MarketIntelligence-Operations"
        )

        # Lambda Metrics Widgets
        dashboard.add_widgets(
            cloudwatch.GraphWidget(
                title="Competitor Monitor - Invocations",
                left=[
                    compute_stack.competitor_monitor.metric_invocations(),
                    compute_stack.competitor_monitor.metric_errors(),
                ],
                width=12
            ),
            cloudwatch.GraphWidget(
                title="Competitor Monitor - Duration",
                left=[
                    compute_stack.competitor_monitor.metric_duration(),
                ],
                width=12
            )
        )

        dashboard.add_widgets(
            cloudwatch.GraphWidget(
                title="Trend Analyzer - Invocations",
                left=[
                    compute_stack.trend_analyzer.metric_invocations(),
                    compute_stack.trend_analyzer.metric_errors(),
                ],
                width=12
            ),
            cloudwatch.GraphWidget(
                title="Insight Generator - Invocations",
                left=[
                    compute_stack.insight_generator.metric_invocations(),
                    compute_stack.insight_generator.metric_errors(),
                ],
                width=12
            )
        )

        dashboard.add_widgets(
            cloudwatch.GraphWidget(
                title="API Handler - Invocations",
                left=[
                    compute_stack.api_handler.metric_invocations(),
                    compute_stack.api_handler.metric_errors(),
                ],
                width=12
            ),
            cloudwatch.GraphWidget(
                title="API Gateway - Requests",
                left=[
                    api_stack.api.metric_count(),
                    api_stack.api.metric_client_error(),
                    api_stack.api.metric_server_error(),
                ],
                width=12
            )
        )

        # Add custom metrics widgets
        dashboard.add_widgets(
            cloudwatch.GraphWidget(
                title="Agent Success Rates",
                left=[
                    create_agent_success_metric("CompetitorMonitor"),
                    create_agent_success_metric("TrendAnalyzer"),
                    create_agent_success_metric("InsightGenerator"),
                    create_agent_success_metric("ReportGenerator"),
                ],
                width=12
            ),
            cloudwatch.GraphWidget(
                title="Agent Execution Times",
                left=[
                    create_agent_execution_time_metric("CompetitorMonitor"),
                    create_agent_execution_time_metric("TrendAnalyzer"),
                    create_agent_execution_time_metric("InsightGenerator"),
                    create_agent_execution_time_metric("ReportGenerator"),
                ],
                width=12
            )
        )

        # Add DLQ metrics
        dashboard.add_widgets(
            cloudwatch.GraphWidget(
                title="Dead Letter Queue - Messages",
                left=[
                    compute_stack.dlq.metric_approximate_number_of_messages_visible(),
                ],
                width=24
            )
        )

        # Alarms

        # Competitor Monitor failure alarm
        competitor_monitor_alarm = cloudwatch.Alarm(
            self,
            "CompetitorMonitorFailureAlarm",
            metric=compute_stack.competitor_monitor.metric_errors(
                statistic="Sum",
                period=Duration.minutes(5)
            ),
            threshold=3,
            evaluation_periods=1,
            comparison_operator=cloudwatch.ComparisonOperator.GREATER_THAN_OR_EQUAL_TO_THRESHOLD,
            alarm_description="Competitor Monitor Lambda has failed 3+ times in 5 minutes",
            alarm_name="MarketIntel-CompetitorMonitor-Failures",
            treat_missing_data=cloudwatch.TreatMissingData.NOT_BREACHING
        )
        competitor_monitor_alarm.add_alarm_action(cw_actions.SnsAction(alert_topic))

        # Trend Analyzer failure alarm
        trend_analyzer_alarm = cloudwatch.Alarm(
            self,
            "TrendAnalyzerFailureAlarm",
            metric=compute_stack.trend_analyzer.metric_errors(
                statistic="Sum",
                period=Duration.minutes(5)
            ),
            threshold=3,
            evaluation_periods=1,
            comparison_operator=cloudwatch.ComparisonOperator.GREATER_THAN_OR_EQUAL_TO_THRESHOLD,
            alarm_description="Trend Analyzer Lambda has failed 3+ times in 5 minutes",
            alarm_name="MarketIntel-TrendAnalyzer-Failures",
            treat_missing_data=cloudwatch.TreatMissingData.NOT_BREACHING
        )
        trend_analyzer_alarm.add_alarm_action(cw_actions.SnsAction(alert_topic))

        # Insight Generator failure alarm
        insight_generator_alarm = cloudwatch.Alarm(
            self,
            "InsightGeneratorFailureAlarm",
            metric=compute_stack.insight_generator.metric_errors(
                statistic="Sum",
                period=Duration.minutes(5)
            ),
            threshold=3,
            evaluation_periods=1,
            comparison_operator=cloudwatch.ComparisonOperator.GREATER_THAN_OR_EQUAL_TO_THRESHOLD,
            alarm_description="Insight Generator Lambda has failed 3+ times in 5 minutes",
            alarm_name="MarketIntel-InsightGenerator-Failures",
            treat_missing_data=cloudwatch.TreatMissingData.NOT_BREACHING
        )
        insight_generator_alarm.add_alarm_action(cw_actions.SnsAction(alert_topic))

        # API error rate alarm
        api_error_alarm = cloudwatch.Alarm(
            self,
            "ApiErrorRateAlarm",
            metric=api_stack.api.metric_server_error(
                statistic="Sum",
                period=Duration.minutes(5)
            ),
            threshold=10,
            evaluation_periods=2,
            comparison_operator=cloudwatch.ComparisonOperator.GREATER_THAN_OR_EQUAL_TO_THRESHOLD,
            alarm_description="API Gateway has 10+ server errors in 5 minutes",
            alarm_name="MarketIntel-API-ServerErrors",
            treat_missing_data=cloudwatch.TreatMissingData.NOT_BREACHING
        )
        api_error_alarm.add_alarm_action(cw_actions.SnsAction(alert_topic))

        # Step Functions execution failure alarm
        workflow_failure_alarm = cloudwatch.Alarm(
            self,
            "WorkflowFailureAlarm",
            metric=orchestration_stack.monitor_workflow.metric_failed(
                statistic="Sum",
                period=Duration.hours(1)
            ),
            threshold=1,
            evaluation_periods=1,
            comparison_operator=cloudwatch.ComparisonOperator.GREATER_THAN_OR_EQUAL_TO_THRESHOLD,
            alarm_description="Step Functions workflow has failed",
            alarm_name="MarketIntel-Workflow-Failures",
            treat_missing_data=cloudwatch.TreatMissingData.NOT_BREACHING
        )
        workflow_failure_alarm.add_alarm_action(cw_actions.SnsAction(alert_topic))

        # DLQ message alarm
        dlq_alarm = cloudwatch.Alarm(
            self,
            "DLQMessageAlarm",
            metric=compute_stack.dlq.metric_approximate_number_of_messages_visible(
                statistic="Average",
                period=Duration.minutes(5)
            ),
            threshold=10,
            evaluation_periods=1,
            comparison_operator=cloudwatch.ComparisonOperator.GREATER_THAN_OR_EQUAL_TO_THRESHOLD,
            alarm_description="Dead Letter Queue has 10+ messages",
            alarm_name="MarketIntel-DLQ-Messages",
            treat_missing_data=cloudwatch.TreatMissingData.NOT_BREACHING
        )
        dlq_alarm.add_alarm_action(cw_actions.SnsAction(alert_topic))

        # Agent success rate alarms
        for agent_name in ["CompetitorMonitor", "TrendAnalyzer", "InsightGenerator", "ReportGenerator"]:
            # Calculate success rate using math expression
            success_metric = create_agent_success_metric(agent_name)
            failure_metric = create_agent_failure_metric(agent_name)
            
            # Create alarm for low success rate (< 90%)
            # Note: This is a simplified version. In production, use metric math for accurate rate
            failure_alarm = cloudwatch.Alarm(
                self,
                f"{agent_name}SuccessRateAlarm",
                metric=failure_metric,
                threshold=5,
                evaluation_periods=2,
                comparison_operator=cloudwatch.ComparisonOperator.GREATER_THAN_OR_EQUAL_TO_THRESHOLD,
                alarm_description=f"{agent_name} has high failure rate (5+ failures in 10 minutes)",
                alarm_name=f"MarketIntel-{agent_name}-HighFailureRate",
                treat_missing_data=cloudwatch.TreatMissingData.NOT_BREACHING
            )
            failure_alarm.add_alarm_action(cw_actions.SnsAction(alert_topic))

        # Data freshness alarms
        data_freshness_alarm = cloudwatch.Alarm(
            self,
            "DataFreshnessAlarm",
            metric=cloudwatch.Metric(
                namespace=metric_namespace,
                metric_name="DataFreshness",
                dimensions_map={"DataType": "competitors"},
                statistic="Maximum",
                period=Duration.hours(1)
            ),
            threshold=36,  # Alert if data is older than 36 hours
            evaluation_periods=1,
            comparison_operator=cloudwatch.ComparisonOperator.GREATER_THAN_THRESHOLD,
            alarm_description="Competitor data is stale (> 36 hours old)",
            alarm_name="MarketIntel-DataFreshness-Competitors",
            treat_missing_data=cloudwatch.TreatMissingData.BREACHING
        )
        data_freshness_alarm.add_alarm_action(cw_actions.SnsAction(alert_topic))

        # API latency alarm
        api_latency_alarm = cloudwatch.Alarm(
            self,
            "ApiLatencyAlarm",
            metric=cloudwatch.Metric(
                namespace=metric_namespace,
                metric_name="ApiLatency",
                statistic="p95",
                period=Duration.minutes(5)
            ),
            threshold=500,  # Alert if p95 latency > 500ms
            evaluation_periods=2,
            comparison_operator=cloudwatch.ComparisonOperator.GREATER_THAN_THRESHOLD,
            alarm_description="API p95 latency exceeds 500ms",
            alarm_name="MarketIntel-API-HighLatency",
            treat_missing_data=cloudwatch.TreatMissingData.NOT_BREACHING
        )
        api_latency_alarm.add_alarm_action(cw_actions.SnsAction(alert_topic))

        # Cost budget alarm
        # Note: Budgets are account-level resources, so we use a unique name
        budget = budgets.CfnBudget(
            self,
            "CostBudget",
            budget=budgets.CfnBudget.BudgetDataProperty(
                budget_name="MarketIntelligence-Monthly",
                budget_type="COST",
                time_unit="MONTHLY",
                budget_limit=budgets.CfnBudget.SpendProperty(
                    amount=500,  # $500 monthly budget
                    unit="USD"
                )
            ),
            notifications_with_subscribers=[
                budgets.CfnBudget.NotificationWithSubscribersProperty(
                    notification=budgets.CfnBudget.NotificationProperty(
                        notification_type="ACTUAL",
                        comparison_operator="GREATER_THAN",
                        threshold=80,  # Alert at 80% of budget
                        threshold_type="PERCENTAGE"
                    ),
                    subscribers=[
                        budgets.CfnBudget.SubscriberProperty(
                            subscription_type="SNS",
                            address=alert_topic.topic_arn
                        )
                    ]
                ),
                budgets.CfnBudget.NotificationWithSubscribersProperty(
                    notification=budgets.CfnBudget.NotificationProperty(
                        notification_type="FORECASTED",
                        comparison_operator="GREATER_THAN",
                        threshold=100,  # Alert if forecasted to exceed budget
                        threshold_type="PERCENTAGE"
                    ),
                    subscribers=[
                        budgets.CfnBudget.SubscriberProperty(
                            subscription_type="SNS",
                            address=alert_topic.topic_arn
                        )
                    ]
                )
            ]
        )

        # Store references
        self.alert_topic = alert_topic
        self.dashboard = dashboard
