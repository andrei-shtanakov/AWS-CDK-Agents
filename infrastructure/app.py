#!/usr/bin/env python3
"""
AWS CDK App Entry Point for AI Market Research Platform
"""
import aws_cdk as cdk
from stacks.data_stack import DataStack
from stacks.compute_stack import ComputeStack
from stacks.orchestration_stack import OrchestrationStack
from stacks.api_stack import ApiStack
from stacks.monitoring_stack import MonitoringStack

app = cdk.App()

# Environment configuration
env = cdk.Environment(
    account=app.node.try_get_context("account"),
    region=app.node.try_get_context("region") or "eu-central-1"
)

# Stack naming
stack_prefix = app.node.try_get_context("stack_prefix") or "MarketIntel"

# Data Stack - DynamoDB tables and S3 buckets
data_stack = DataStack(
    app,
    f"{stack_prefix}-DataStack",
    env=env,
    description="Data storage layer for market intelligence platform"
)

# Compute Stack - Lambda functions for AI agents
compute_stack = ComputeStack(
    app,
    f"{stack_prefix}-ComputeStack",
    data_stack=data_stack,
    env=env,
    description="Compute layer with Lambda functions for AI agents"
)

# Orchestration Stack - Step Functions workflows
orchestration_stack = OrchestrationStack(
    app,
    f"{stack_prefix}-OrchestrationStack",
    compute_stack=compute_stack,
    env=env,
    description="Workflow orchestration with Step Functions"
)

# API Stack - API Gateway and endpoints
api_stack = ApiStack(
    app,
    f"{stack_prefix}-ApiStack",
    data_stack=data_stack,
    compute_stack=compute_stack,
    env=env,
    description="REST API for dashboard access"
)

# Monitoring Stack - CloudWatch dashboards, alarms, and X-Ray
monitoring_stack = MonitoringStack(
    app,
    f"{stack_prefix}-MonitoringStack",
    compute_stack=compute_stack,
    orchestration_stack=orchestration_stack,
    api_stack=api_stack,
    env=env,
    description="Monitoring, logging, and alerting infrastructure"
)

app.synth()
