import os
import aws_cdk as cdk
from config.tags_config import COMMON_TAGS
from stacks.network_stack import NetworkStack
from stacks.db_stack import DatabaseStack
from stacks.lambda_stack import LambdaDbStack
from stacks.agent_ecr_stack import RegistryStack
from stacks.agent_runtime_stack import AgentRuntimeStack
from stacks.ui_ecs_stack import UIEcsStack


app = cdk.App()

env = cdk.Environment(
    account=os.environ.get("CDK_DEFAULT_ACCOUNT"),
    region=os.environ.get("CDK_DEFAULT_REGION", "eu-central-1"),
)

# 1. Network (Provides VPC and Lambda Security Group)
network = NetworkStack(app, "EventAssistantNetworkStack", env=env)

# 2. Database (Provides Aurora + Proxy, linked to Lambda SG)
db = DatabaseStack(
    app, "EventAssistantDbStack", 
    vpc=network.vpc,
    lambda_sg=network.lambda_sg, # Passing the SG here
    env=env
)

# 3. Lambda
lambda_stack = LambdaDbStack(
    app, "EventAssistantLambdaStack",
    vpc=network.vpc,
    lambda_sg=network.lambda_sg,
    proxy=db.proxy,
    db_secret=db.cluster.secret,
    env=env
)

# ECR Repository for Event-Assistant Agent
registry_stack = RegistryStack(
    app,
    "EventAssistantRegistryStack",
    env=env,
    description="EventAssistant — private ECR repository for event-assistant images (eu-central-1)",
)

# EventAssistant Agent Runtime Stack (AgentCore Gateway + Runtime)
agent_runtime = AgentRuntimeStack(
    app,
    "EventAssistantAgentRuntimeStack",
    repository=registry_stack.repositories["event-assistant-agent"],
    lambda_stack=lambda_stack,
    env=env,
    description="EventAssistant — AgentCore Gateway EventAssistantGateway and EventAssistant Runtime (eu-central-1)",
)

# UI ECS Stack
# Usamos el objeto 'agent_runtime' para extraer el ARN del agente creado
ui_ecs_stack = UIEcsStack(
    app,
    "EventAssistantUIEcsStack",
    vpc=network.vpc,
    repository=registry_stack.repositories["event-assistant-ui"],
    # Accedemos al ARN del agente que guardamos en self.runtimes['EventAssistant']
    agent_runtime_arn=agent_runtime.runtimes["EventAssistant"].agent_runtime_arn,
    db_secret=db.cluster.secret,
    db_security_group=db.cluster.connections.security_groups[0],
    env=env,
    description="ECS Service for the Streamlit UI"
)


# Global Tags
for key, value in COMMON_TAGS.items():
    cdk.Tags.of(app).add(key, value)

app.synth()
