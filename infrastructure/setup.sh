#!/bin/bash
# Setup script for AWS CDK infrastructure

set -e

echo "=== AI Market Research Platform - Infrastructure Setup ==="
echo ""

# Check Python version
echo "Checking Python version..."
python3 --version || { echo "Error: Python 3 is required"; exit 1; }

# Create virtual environment
echo "Creating Python virtual environment..."
python3 -m venv .venv

# Activate virtual environment
echo "Activating virtual environment..."
source .venv/bin/activate

# Install dependencies
echo "Installing Python dependencies..."
pip install --upgrade pip
pip install -r requirements.txt

# Check AWS CLI
echo "Checking AWS CLI..."
aws --version || { echo "Warning: AWS CLI not found. Please install it."; }

# Check CDK CLI
echo "Checking AWS CDK CLI..."
cdk --version || { echo "Warning: AWS CDK CLI not found. Install with: npm install -g aws-cdk"; }

echo ""
echo "=== Setup Complete ==="
echo ""
echo "Next steps:"
echo "1. Activate the virtual environment: source .venv/bin/activate"
echo "2. Configure AWS credentials: aws configure"
echo "3. Bootstrap CDK (first time): cdk bootstrap"
echo "4. Synthesize templates: cdk synth"
echo "5. Deploy infrastructure: cdk deploy --all"
echo ""
echo "For more information, see README.md"
