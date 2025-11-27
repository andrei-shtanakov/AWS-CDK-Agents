#!/bin/bash
# Script to create AWS Secrets Manager secrets for Market Intelligence Platform

set -e

REGION="${AWS_REGION:-eu-central-1}"

echo "=== Creating AWS Secrets Manager Secrets ==="
echo "Region: $REGION"
echo ""

# Check if secrets.json exists
if [ ! -f "secrets.json" ]; then
    echo "Error: secrets.json not found"
    echo "Please copy secrets-template.json to secrets.json and fill in your credentials"
    exit 1
fi

echo "Creating secret: market-intel/api-keys"
aws secretsmanager create-secret \
    --name market-intel/api-keys \
    --description "API keys for external data sources" \
    --secret-string file://secrets.json \
    --region $REGION \
    2>/dev/null || echo "Secret already exists, updating..."

if [ $? -ne 0 ]; then
    echo "Updating existing secret: market-intel/api-keys"
    aws secretsmanager update-secret \
        --secret-id market-intel/api-keys \
        --secret-string file://secrets.json \
        --region $REGION
fi

echo "Creating secret: market-intel/email-config"
aws secretsmanager create-secret \
    --name market-intel/email-config \
    --description "Email configuration for SES" \
    --secret-string '{
      "sender_email": "reports@buildlearn.com",
      "recipient_emails": ["pm@buildlearn.com", "strategy@buildlearn.com"]
    }' \
    --region $REGION \
    2>/dev/null || {
        echo "Secret already exists, updating..."
        aws secretsmanager update-secret \
            --secret-id market-intel/email-config \
            --secret-string '{
              "sender_email": "reports@buildlearn.com",
              "recipient_emails": ["pm@buildlearn.com", "strategy@buildlearn.com"]
            }' \
            --region $REGION
    }

echo "Creating secret: market-intel/scraping-config"
aws secretsmanager create-secret \
    --name market-intel/scraping-config \
    --description "Web scraping configuration" \
    --secret-string '{
      "user_agent": "BuildLearn-Research-Bot/1.0",
      "rate_limit_seconds": 2,
      "max_retries": 3,
      "timeout_seconds": 30,
      "competitor_urls": [
        "https://www.lego.com",
        "https://www.playmobil.com"
      ]
    }' \
    --region $REGION \
    2>/dev/null || {
        echo "Secret already exists, updating..."
        aws secretsmanager update-secret \
            --secret-id market-intel/scraping-config \
            --secret-string '{
              "user_agent": "BuildLearn-Research-Bot/1.0",
              "rate_limit_seconds": 2,
              "max_retries": 3,
              "timeout_seconds": 30,
              "competitor_urls": [
                "https://www.lego.com",
                "https://www.playmobil.com"
              ]
            }' \
            --region $REGION
    }

echo ""
echo "=== Secrets Created Successfully ==="
echo ""
echo "Verify secrets with:"
echo "  aws secretsmanager list-secrets --region $REGION"
echo ""
echo "Get secret value with:"
echo "  aws secretsmanager get-secret-value --secret-id market-intel/api-keys --region $REGION"
