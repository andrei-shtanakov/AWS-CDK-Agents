"""
Orchestration Stack - Step Functions workflows for coordinating AI agents
"""
from aws_cdk import (
    Stack,
    Duration,
    aws_stepfunctions as sfn,
    aws_stepfunctions_tasks as tasks,
    aws_events as events,
    aws_events_targets as targets,
    aws_iam as iam,
    aws_logs as logs,
)
from constructs import Construct
from .compute_stack import ComputeStack


class OrchestrationStack(Stack):
    """
    Workflow orchestration with Step Functions and EventBridge schedules
    """

    def __init__(
        self,
        scope: Construct,
        construct_id: str,
        compute_stack: ComputeStack,
        **kwargs
    ) -> None:
        super().__init__(scope, construct_id, **kwargs)

        # Create CloudWatch Log Group for Step Functions
        workflow_log_group = logs.LogGroup(
            self,
            "WorkflowLogGroup",
            retention=logs.RetentionDays.ONE_WEEK,
            log_group_name="/aws/stepfunctions/market-intelligence"
        )

        # ===== Daily Competitor Monitoring Workflow =====
        
        # Monitor competitors with retry logic
        monitor_task = tasks.LambdaInvoke(
            self,
            "MonitorCompetitors",
            lambda_function=compute_stack.competitor_monitor,
            payload=sfn.TaskInput.from_object({
                "workflow_type": "daily_monitoring",
                "execution_id": sfn.JsonPath.string_at("$$.Execution.Name"),
                "timestamp": sfn.JsonPath.string_at("$$.State.EnteredTime")
            }),
            output_path="$.Payload",
            retry_on_service_exceptions=True,
        )
        
        # Add custom retry policy for transient errors
        monitor_task.add_retry(
            errors=["States.TaskFailed", "States.Timeout"],
            interval=Duration.seconds(2),
            max_attempts=3,
            backoff_rate=2.0
        )
        
        # Add catch for permanent failures
        monitor_failed = sfn.Fail(
            self,
            "MonitoringFailed",
            cause="Competitor monitoring failed after retries",
            error="MonitoringError"
        )
        
        monitor_task.add_catch(
            monitor_failed,
            errors=["States.ALL"],
            result_path="$.error"
        )
        
        # Success state
        monitor_success = sfn.Succeed(
            self,
            "MonitoringSuccess",
            comment="Competitor monitoring completed successfully"
        )
        
        monitor_task.next(monitor_success)

        monitor_workflow = sfn.StateMachine(
            self,
            "DailyMonitoringWorkflow",
            definition_body=sfn.DefinitionBody.from_chainable(monitor_task),
            timeout=Duration.minutes(30),
            tracing_enabled=True,
            logs=sfn.LogOptions(
                destination=workflow_log_group,
                level=sfn.LogLevel.ALL,
                include_execution_data=True
            )
        )

        # ===== Weekly Trend Analysis Workflow =====
        
        # Analyze trends with retry logic
        analyze_trends_task = tasks.LambdaInvoke(
            self,
            "AnalyzeTrends",
            lambda_function=compute_stack.trend_analyzer,
            payload=sfn.TaskInput.from_object({
                "workflow_type": "weekly_analysis",
                "execution_id": sfn.JsonPath.string_at("$$.Execution.Name"),
                "timestamp": sfn.JsonPath.string_at("$$.State.EnteredTime")
            }),
            output_path="$.Payload",
            retry_on_service_exceptions=True,
        )
        
        analyze_trends_task.add_retry(
            errors=["States.TaskFailed", "States.Timeout"],
            interval=Duration.seconds(2),
            max_attempts=3,
            backoff_rate=2.0
        )
        
        # Generate insights with retry logic
        generate_insights_task = tasks.LambdaInvoke(
            self,
            "GenerateInsights",
            lambda_function=compute_stack.insight_generator,
            payload=sfn.TaskInput.from_object({
                "workflow_type": "weekly_analysis",
                "execution_id": sfn.JsonPath.string_at("$$.Execution.Name"),
                "timestamp": sfn.JsonPath.string_at("$$.State.EnteredTime"),
                "trend_data": sfn.JsonPath.object_at("$.trends")
            }),
            output_path="$.Payload",
            retry_on_service_exceptions=True,
        )
        
        generate_insights_task.add_retry(
            errors=["States.TaskFailed", "States.Timeout"],
            interval=Duration.seconds(5),
            max_attempts=3,
            backoff_rate=2.0
        )
        
        # Check if insights were generated successfully
        check_insights = sfn.Choice(
            self,
            "CheckInsightsGenerated"
        )
        
        insights_success = sfn.Succeed(
            self,
            "WeeklyAnalysisSuccess",
            comment="Weekly analysis completed successfully"
        )
        
        insights_failed = sfn.Fail(
            self,
            "InsightsGenerationFailed",
            cause="Failed to generate insights",
            error="InsightsError"
        )
        
        # Catch errors in trend analysis
        trends_failed = sfn.Fail(
            self,
            "TrendAnalysisFailed",
            cause="Trend analysis failed after retries",
            error="TrendAnalysisError"
        )
        
        analyze_trends_task.add_catch(
            trends_failed,
            errors=["States.ALL"],
            result_path="$.error"
        )
        
        generate_insights_task.add_catch(
            insights_failed,
            errors=["States.ALL"],
            result_path="$.error"
        )
        
        # Build workflow chain
        weekly_workflow_definition = (
            analyze_trends_task
            .next(generate_insights_task)
            .next(check_insights
                .when(
                    sfn.Condition.is_present("$.insights"),
                    insights_success
                )
                .otherwise(insights_failed)
            )
        )

        weekly_workflow = sfn.StateMachine(
            self,
            "WeeklyAnalysisWorkflow",
            definition_body=sfn.DefinitionBody.from_chainable(weekly_workflow_definition),
            timeout=Duration.minutes(45),
            tracing_enabled=True,
            logs=sfn.LogOptions(
                destination=workflow_log_group,
                level=sfn.LogLevel.ALL,
                include_execution_data=True
            )
        )

        # ===== Monthly Reporting Workflow =====
        
        # Generate report with retry logic
        generate_report_task = tasks.LambdaInvoke(
            self,
            "GenerateReport",
            lambda_function=compute_stack.report_generator,
            payload=sfn.TaskInput.from_object({
                "workflow_type": "monthly_reporting",
                "report_type": "monthly",
                "execution_id": sfn.JsonPath.string_at("$$.Execution.Name"),
                "timestamp": sfn.JsonPath.string_at("$$.State.EnteredTime")
            }),
            output_path="$.Payload",
            retry_on_service_exceptions=True,
        )
        
        generate_report_task.add_retry(
            errors=["States.TaskFailed", "States.Timeout"],
            interval=Duration.seconds(3),
            max_attempts=3,
            backoff_rate=2.0
        )
        
        # Check report generation status
        check_report = sfn.Choice(
            self,
            "CheckReportGenerated"
        )
        
        report_success = sfn.Succeed(
            self,
            "ReportingSuccess",
            comment="Monthly report generated and distributed successfully"
        )
        
        report_failed = sfn.Fail(
            self,
            "ReportGenerationFailed",
            cause="Report generation failed after retries",
            error="ReportError"
        )
        
        generate_report_task.add_catch(
            report_failed,
            errors=["States.ALL"],
            result_path="$.error"
        )
        
        # Build workflow chain
        monthly_workflow_definition = (
            generate_report_task
            .next(check_report
                .when(
                    sfn.Condition.string_equals("$.status", "success"),
                    report_success
                )
                .otherwise(report_failed)
            )
        )

        monthly_workflow = sfn.StateMachine(
            self,
            "MonthlyReportingWorkflow",
            definition_body=sfn.DefinitionBody.from_chainable(monthly_workflow_definition),
            timeout=Duration.minutes(20),
            tracing_enabled=True,
            logs=sfn.LogOptions(
                destination=workflow_log_group,
                level=sfn.LogLevel.ALL,
                include_execution_data=True
            )
        )

        # ===== EventBridge Rules for Scheduling =====

        # Daily monitoring at 2 AM UTC
        daily_schedule = events.Rule(
            self,
            "DailyMonitoringSchedule",
            schedule=events.Schedule.cron(
                minute="0",
                hour="2",
                month="*",
                week_day="*",
                year="*"
            ),
            description="Triggers daily competitor monitoring workflow",
            enabled=True
        )
        daily_schedule.add_target(targets.SfnStateMachine(monitor_workflow))

        # Weekly analysis on Mondays at 3 AM UTC
        weekly_schedule = events.Rule(
            self,
            "WeeklyAnalysisSchedule",
            schedule=events.Schedule.cron(
                minute="0",
                hour="3",
                month="*",
                week_day="MON",
                year="*"
            ),
            description="Triggers weekly trend analysis and insight generation workflow",
            enabled=True
        )
        weekly_schedule.add_target(targets.SfnStateMachine(weekly_workflow))

        # Monthly reporting on 1st of month at 4 AM UTC
        monthly_schedule = events.Rule(
            self,
            "MonthlyReportingSchedule",
            schedule=events.Schedule.cron(
                minute="0",
                hour="4",
                day="1",
                month="*",
                year="*"
            ),
            description="Triggers monthly report generation and distribution workflow",
            enabled=True
        )
        monthly_schedule.add_target(targets.SfnStateMachine(monthly_workflow))

        # ===== Data Retention Schedule =====
        
        # Daily data retention at 1 AM UTC (before monitoring)
        data_retention_schedule = events.Rule(
            self,
            "DataRetentionSchedule",
            schedule=events.Schedule.cron(
                minute="0",
                hour="1",
                month="*",
                week_day="*",
                year="*"
            ),
            description="Triggers daily data retention enforcement (deletes data older than 24 months)",
            enabled=True
        )
        data_retention_schedule.add_target(
            targets.LambdaFunction(compute_stack.data_retention)
        )

        # Store workflow references for monitoring
        self.monitor_workflow = monitor_workflow
        self.weekly_workflow = weekly_workflow
        self.monthly_workflow = monthly_workflow
        self.daily_schedule = daily_schedule
        self.weekly_schedule = weekly_schedule
        self.monthly_schedule = monthly_schedule
        self.data_retention_schedule = data_retention_schedule
