#!/bin/bash
#
# Complete cleanup script for AI Market Intelligence Platform
# Removes all AWS resources including retained S3 buckets and DynamoDB tables
#
# Usage: ./cleanup.sh [--force]
#   --force  Skip confirmation prompts
#

set -e

FORCE=false
if [ "$1" == "--force" ]; then
    FORCE=true
fi

REGION="${AWS_REGION:-eu-central-1}"
STACK_PREFIX="MarketIntel"

echo "========================================"
echo "AI Market Intelligence Platform Cleanup"
echo "========================================"
echo ""
echo "Region: $REGION"
echo ""

# Confirmation prompt
if [ "$FORCE" != true ]; then
    echo "WARNING: This will permanently delete ALL resources and data!"
    echo ""
    read -p "Are you sure you want to continue? (yes/no): " confirm
    if [ "$confirm" != "yes" ]; then
        echo "Cleanup cancelled."
        exit 0
    fi
    echo ""
fi

# Step 1: Destroy CDK stacks
echo "[1/4] Destroying CDK stacks..."
echo "----------------------------------------"

if command -v cdk &> /dev/null; then
    cdk destroy --all --force 2>/dev/null || echo "CDK destroy completed (some stacks may not exist)"
else
    echo "CDK CLI not found, skipping CDK destroy"
fi

echo ""

# Step 2: Empty and delete S3 buckets
echo "[2/4] Cleaning up S3 buckets..."
echo "----------------------------------------"

BUCKETS=$(aws s3 ls --region "$REGION" 2>/dev/null | grep -i "marketintel" | awk '{print $3}' || true)

if [ -n "$BUCKETS" ]; then
    for BUCKET in $BUCKETS; do
        echo "  Emptying bucket: $BUCKET"
        aws s3 rm "s3://$BUCKET" --recursive --region "$REGION" 2>/dev/null || true

        echo "  Deleting bucket: $BUCKET"
        aws s3 rb "s3://$BUCKET" --region "$REGION" 2>/dev/null || true
    done
else
    echo "  No S3 buckets found"
fi

echo ""

# Step 3: Delete DynamoDB tables
echo "[3/4] Deleting DynamoDB tables..."
echo "----------------------------------------"

TABLES=$(aws dynamodb list-tables --region "$REGION" --query "TableNames[?starts_with(@, \`$STACK_PREFIX\`)]" --output text 2>/dev/null || true)

if [ -n "$TABLES" ]; then
    for TABLE in $TABLES; do
        echo "  Deleting table: $TABLE"
        aws dynamodb delete-table --table-name "$TABLE" --region "$REGION" 2>/dev/null || true
    done

    echo "  Waiting for tables to be deleted..."
    for TABLE in $TABLES; do
        aws dynamodb wait table-not-exists --table-name "$TABLE" --region "$REGION" 2>/dev/null || true
    done
else
    echo "  No DynamoDB tables found"
fi

echo ""

# Step 4: Clean up CloudWatch Log Groups (optional leftovers)
echo "[4/4] Cleaning up CloudWatch Log Groups..."
echo "----------------------------------------"

LOG_GROUPS=$(aws logs describe-log-groups --region "$REGION" --log-group-name-prefix "/aws/lambda/$STACK_PREFIX" --query 'logGroups[*].logGroupName' --output text 2>/dev/null || true)

if [ -n "$LOG_GROUPS" ]; then
    for LOG_GROUP in $LOG_GROUPS; do
        echo "  Deleting log group: $LOG_GROUP"
        aws logs delete-log-group --log-group-name "$LOG_GROUP" --region "$REGION" 2>/dev/null || true
    done
else
    echo "  No log groups found"
fi

echo ""
echo "========================================"
echo "Cleanup complete!"
echo "========================================"
echo ""
echo "Verify in AWS Console that all resources are removed:"
echo "  - CloudFormation: https://$REGION.console.aws.amazon.com/cloudformation"
echo "  - S3: https://s3.console.aws.amazon.com/s3"
echo "  - DynamoDB: https://$REGION.console.aws.amazon.com/dynamodb"
echo ""
