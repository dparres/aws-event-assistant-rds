import os

import boto3
from httpx_aws_auth import AwsCredentials, AwsSigV4Auth


def get_aws_auth():
    """Helper to get fresh IAM credentials from the compute environment."""
    region = os.environ.get("AWS_REGION", "eu-central-1")
    session = boto3.Session(region_name=region)

    creds = session.get_credentials().get_frozen_credentials()

    aws_creds = AwsCredentials(
        access_key=creds.access_key,
        secret_key=creds.secret_key,
        session_token=creds.token,  # Use 'session_token' for IAM roles
    )

    awssigv4 = AwsSigV4Auth(
        credentials=aws_creds,
        region=region,
        service="bedrock-agentcore",
    )

    return awssigv4


# Initialize immediately when the module loads
AWSSIGV4 = get_aws_auth()
CURRENT_REGION = os.environ.get("AWS_REGION", "eu-central-1")

# Nova 2 Lite Model ID
NOVA_2_MODEL_ID = "eu.amazon.nova-2-lite-v1:0"

# Nova Pro Model ID
NOVA_PRO_MODEL_ID = "eu.amazon.nova-pro-v1:0"

# AgentCore Gateway URL
GATEWAY_URL = os.environ.get("AGENT_GATEWAY_URL")
