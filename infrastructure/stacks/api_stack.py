"""
API Stack - API Gateway REST API for dashboard access
"""
from aws_cdk import (
    Stack,
    aws_apigateway as apigw,
    aws_iam as iam,
)
from constructs import Construct
from .data_stack import DataStack
from .compute_stack import ComputeStack


class ApiStack(Stack):
    """
    REST API for dashboard to query research data
    """

    def __init__(
        self,
        scope: Construct,
        construct_id: str,
        data_stack: DataStack,
        compute_stack: ComputeStack,
        **kwargs
    ) -> None:
        super().__init__(scope, construct_id, **kwargs)

        # Create REST API
        self.api = apigw.RestApi(
            self,
            "MarketIntelApi",
            rest_api_name="Market Intelligence API",
            description="REST API for market intelligence dashboard",
            deploy_options=apigw.StageOptions(
                stage_name="prod",
                throttling_rate_limit=100,
                throttling_burst_limit=200,
                tracing_enabled=True,
                logging_level=apigw.MethodLoggingLevel.INFO,
                data_trace_enabled=True,
                metrics_enabled=True
            ),
            default_cors_preflight_options=apigw.CorsOptions(
                allow_origins=apigw.Cors.ALL_ORIGINS,
                allow_methods=apigw.Cors.ALL_METHODS,
                allow_headers=["Content-Type", "Authorization", "X-Api-Key"]
            ),
            cloud_watch_role=True
        )

        # API Key for authentication
        api_key = self.api.add_api_key(
            "ApiKey",
            api_key_name="DashboardApiKey"
        )

        # Usage plan
        usage_plan = self.api.add_usage_plan(
            "UsagePlan",
            name="StandardUsagePlan",
            throttle=apigw.ThrottleSettings(
                rate_limit=100,
                burst_limit=200
            ),
            quota=apigw.QuotaSettings(
                limit=10000,
                period=apigw.Period.DAY
            )
        )

        usage_plan.add_api_key(api_key)
        usage_plan.add_api_stage(
            stage=self.api.deployment_stage
        )

        # Lambda integration
        lambda_integration = apigw.LambdaIntegration(
            compute_stack.api_handler,
            proxy=True,
            allow_test_invoke=True
        )

        # Request validator for input validation
        request_validator = self.api.add_request_validator(
            "RequestValidator",
            validate_request_body=True,
            validate_request_parameters=True
        )

        # API Resources and Methods

        # /api
        api_resource = self.api.root.add_resource("api")

        # /api/competitors
        competitors_resource = api_resource.add_resource("competitors")
        competitors_resource.add_method(
            "GET",
            lambda_integration,
            api_key_required=True,
            authorization_type=apigw.AuthorizationType.NONE,
            request_validator=request_validator
        )

        # /api/competitors/{id}
        competitor_id_resource = competitors_resource.add_resource("{id}")
        competitor_id_resource.add_method(
            "GET",
            lambda_integration,
            api_key_required=True,
            authorization_type=apigw.AuthorizationType.NONE,
            request_parameters={
                'method.request.path.id': True
            }
        )

        # /api/competitors/{id}/history
        competitor_history_resource = competitor_id_resource.add_resource("history")
        competitor_history_resource.add_method(
            "GET",
            lambda_integration,
            api_key_required=True,
            authorization_type=apigw.AuthorizationType.NONE,
            request_parameters={
                'method.request.path.id': True
            }
        )

        # /api/trends
        trends_resource = api_resource.add_resource("trends")
        trends_resource.add_method(
            "GET",
            lambda_integration,
            api_key_required=True,
            authorization_type=apigw.AuthorizationType.NONE,
            request_validator=request_validator
        )

        # /api/trends/{id}
        trend_id_resource = trends_resource.add_resource("{id}")
        trend_id_resource.add_method(
            "GET",
            lambda_integration,
            api_key_required=True,
            authorization_type=apigw.AuthorizationType.NONE,
            request_parameters={
                'method.request.path.id': True
            }
        )

        # /api/insights
        insights_resource = api_resource.add_resource("insights")
        insights_resource.add_method(
            "GET",
            lambda_integration,
            api_key_required=True,
            authorization_type=apigw.AuthorizationType.NONE,
            request_validator=request_validator
        )

        # /api/insights/{id}
        insight_id_resource = insights_resource.add_resource("{id}")
        insight_id_resource.add_method(
            "GET",
            lambda_integration,
            api_key_required=True,
            authorization_type=apigw.AuthorizationType.NONE,
            request_parameters={
                'method.request.path.id': True
            }
        )

        # /api/reports
        reports_resource = api_resource.add_resource("reports")
        reports_resource.add_method(
            "GET",
            lambda_integration,
            api_key_required=True,
            authorization_type=apigw.AuthorizationType.NONE,
            request_validator=request_validator
        )

        # /api/reports/generate
        generate_report_resource = reports_resource.add_resource("generate")
        generate_report_resource.add_method(
            "POST",
            lambda_integration,
            api_key_required=True,
            authorization_type=apigw.AuthorizationType.NONE,
            request_validator=request_validator
        )

        # /api/metrics
        metrics_resource = api_resource.add_resource("metrics")
        metrics_resource.add_method(
            "GET",
            lambda_integration,
            api_key_required=True,
            authorization_type=apigw.AuthorizationType.NONE,
            request_validator=request_validator
        )

        # /api/export
        export_resource = api_resource.add_resource("export")
        
        # /api/export/csv
        export_csv_resource = export_resource.add_resource("csv")
        export_csv_resource.add_method(
            "POST",
            lambda_integration,
            api_key_required=True,
            authorization_type=apigw.AuthorizationType.NONE,
            request_validator=request_validator
        )
        
        # /api/export/json
        export_json_resource = export_resource.add_resource("json")
        export_json_resource.add_method(
            "POST",
            lambda_integration,
            api_key_required=True,
            authorization_type=apigw.AuthorizationType.NONE,
            request_validator=request_validator
        )
        
        # /api/export/parquet
        export_parquet_resource = export_resource.add_resource("parquet")
        export_parquet_resource.add_method(
            "POST",
            lambda_integration,
            api_key_required=True,
            authorization_type=apigw.AuthorizationType.NONE,
            request_validator=request_validator
        )

        # /api/webhooks
        webhooks_resource = api_resource.add_resource("webhooks")
        
        # /api/webhooks (GET - list webhooks, POST - register webhook)
        webhooks_resource.add_method(
            "GET",
            lambda_integration,
            api_key_required=True,
            authorization_type=apigw.AuthorizationType.NONE,
            request_validator=request_validator
        )
        
        webhooks_resource.add_method(
            "POST",
            lambda_integration,
            api_key_required=True,
            authorization_type=apigw.AuthorizationType.NONE,
            request_validator=request_validator
        )
        
        # /api/webhooks/{id} (GET - get webhook, DELETE - delete webhook)
        webhook_id_resource = webhooks_resource.add_resource("{id}")
        webhook_id_resource.add_method(
            "GET",
            lambda_integration,
            api_key_required=True,
            authorization_type=apigw.AuthorizationType.NONE,
            request_parameters={
                'method.request.path.id': True
            }
        )
        
        webhook_id_resource.add_method(
            "DELETE",
            lambda_integration,
            api_key_required=True,
            authorization_type=apigw.AuthorizationType.NONE,
            request_parameters={
                'method.request.path.id': True
            }
        )

        # Store API endpoint for outputs
        self.api_endpoint = self.api.url
