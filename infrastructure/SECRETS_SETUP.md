# AWS Secrets Manager Setup

This guide explains how to configure secrets for the AI Market Research Platform.

## Required Secrets

The platform requires the following secrets to be configured in AWS Secrets Manager:

### 1. API Keys for External Data Sources

**Secret Name**: `market-intel/api-keys`

**Purpose**: Store API credentials for social media and data sources

**Format**:
```json
{
  "twitter_api_key": "your_twitter_api_key",
  "twitter_api_secret": "your_twitter_api_secret",
  "twitter_bearer_token": "your_twitter_bearer_token",
  "instagram_access_token": "your_instagram_access_token",
  "facebook_access_token": "your_facebook_access_token"
}
```

**Create Command**:
```bash
aws secretsmanager create-secret \
    --name market-intel/api-keys \
    --description "API keys for external data sources" \
    --secret-string '{
      "twitter_api_key": "YOUR_KEY",
      "twitter_api_secret": "YOUR_SECRET",
      "twitter_bearer_token": "YOUR_TOKEN",
      "instagram_access_token": "YOUR_TOKEN",
      "facebook_access_token": "YOUR_TOKEN"
    }' \
    --region eu-central-1
```

### 2. Email Configuration

**Secret Name**: `market-intel/email-config`

**Purpose**: Store email addresses for report distribution

**Format**:
```json
{
  "sender_email": "reports@buildlearn.com",
  "recipient_emails": [
    "pm@buildlearn.com",
    "strategy@buildlearn.com"
  ]
}
```

**Create Command**:
```bash
aws secretsmanager create-secret \
    --name market-intel/email-config \
    --description "Email configuration for SES" \
    --secret-string '{
      "sender_email": "reports@buildlearn.com",
      "recipient_emails": ["pm@buildlearn.com", "strategy@buildlearn.com"]
    }' \
    --region eu-central-1
```

### 3. Web Scraping Configuration

**Secret Name**: `market-intel/scraping-config`

**Purpose**: Store web scraping parameters

**Format**:
```json
{
  "user_agent": "BuildLearn-Research-Bot/1.0",
  "rate_limit_seconds": 2,
  "max_retries": 3,
  "timeout_seconds": 30,
  "competitor_urls": [
    "https://www.lego.com",
    "https://www.playmobil.com"
  ]
}
```

**Create Command**:
```bash
aws secretsmanager create-secret \
    --name market-intel/scraping-config \
    --description "Web scraping configuration" \
    --secret-string '{
      "user_agent": "BuildLearn-Research-Bot/1.0",
      "rate_limit_seconds": 2,
      "max_retries": 3,
      "timeout_seconds": 30,
      "competitor_urls": ["https://www.lego.com", "https://www.playmobil.com"]
    }' \
    --region eu-central-1
```

## Setup Steps

### Step 1: Prepare Credentials

1. Obtain API credentials from:
   - Twitter Developer Portal: https://developer.twitter.com/
   - Instagram Graph API: https://developers.facebook.com/docs/instagram-api/
   - Facebook Graph API: https://developers.facebook.com/

2. Copy `secrets-template.json` to `secrets.json`:
   ```bash
   cp secrets-template.json secrets.json
   ```

3. Edit `secrets.json` with your actual credentials

### Step 2: Create Secrets

Run the create commands above, or use a script:

```bash
# Create all secrets at once
./create-secrets.sh
```

### Step 3: Verify Secrets

```bash
# List all secrets
aws secretsmanager list-secrets --region eu-central-1

# Get a specific secret (without value)
aws secretsmanager describe-secret \
    --secret-id market-intel/api-keys \
    --region eu-central-1

# Get secret value (for testing)
aws secretsmanager get-secret-value \
    --secret-id market-intel/api-keys \
    --region eu-central-1
```

## Updating Secrets

To update an existing secret:

```bash
aws secretsmanager update-secret \
    --secret-id market-intel/api-keys \
    --secret-string '{
      "twitter_api_key": "NEW_KEY",
      ...
    }' \
    --region eu-central-1
```

## Security Best Practices

1. **Never commit secrets to version control**
   - Add `secrets.json` to `.gitignore`
   - Use `secrets-template.json` as a template only

2. **Use IAM policies to restrict access**
   - Only Lambda execution roles should have access
   - Use least-privilege principle

3. **Enable secret rotation** (for production):
   ```bash
   aws secretsmanager rotate-secret \
       --secret-id market-intel/api-keys \
       --rotation-lambda-arn arn:aws:lambda:...
   ```

4. **Enable CloudTrail logging**
   - Monitor secret access
   - Set up alerts for unauthorized access

5. **Use encryption**
   - Secrets Manager encrypts at rest by default
   - Use customer-managed KMS keys for additional control

## Accessing Secrets in Lambda

Lambda functions can access secrets using boto3:

```python
import boto3
import json

def get_secret(secret_name):
    client = boto3.client('secretsmanager', region_name='eu-central-1')
    response = client.get_secret_value(SecretId=secret_name)
    return json.loads(response['SecretString'])

# Usage
api_keys = get_secret('market-intel/api-keys')
twitter_key = api_keys['twitter_api_key']
```

## Cost

AWS Secrets Manager pricing:
- $0.40 per secret per month
- $0.05 per 10,000 API calls

For 3 secrets: ~$1.20/month

## Troubleshooting

### Secret Not Found
```
Error: ResourceNotFoundException
```
**Solution**: Verify secret name and region

### Access Denied
```
Error: AccessDeniedException
```
**Solution**: Check IAM permissions for Lambda execution role

### Invalid JSON
```
Error: InvalidRequestException
```
**Solution**: Validate JSON format using `jq` or online validator

## References

- [AWS Secrets Manager Documentation](https://docs.aws.amazon.com/secretsmanager/)
- [Best Practices for Secrets Manager](https://docs.aws.amazon.com/secretsmanager/latest/userguide/best-practices.html)
- [Lambda and Secrets Manager](https://docs.aws.amazon.com/secretsmanager/latest/userguide/retrieving-secrets_lambda.html)
