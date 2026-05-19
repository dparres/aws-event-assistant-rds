import aws_cdk as cdk
import aws_cdk.aws_bedrock_agentcore_alpha as agentcore
from aws_cdk import aws_iam as iam
from aws_cdk import aws_logs as logs
from constructs import Construct


class AgentRuntimeStack(cdk.Stack):
    def __init__(
        self, scope: Construct, construct_id: str, repository, lambda_stack, **kwargs: object
    ) -> None:
        super().__init__(scope, construct_id, **kwargs)

        # --- Tool Setup (Existing Lambda + Gateway) ---

        # Create the AgentCore Gateway
        self.gateway = agentcore.Gateway(
            self,
            "EventAssistantGateway",
            gateway_name="event-assistant-gateway",
            authorizer_configuration=agentcore.GatewayAuthorizer.using_aws_iam(),
            description="Search the internal products database for product information.",
        )
 
        external_fn = lambda_stack.handler
        self.gateway.add_lambda_target(
            "ExternalLambdaTarget",
            gateway_target_name="external-lambda-target",
            description="External Lambda target from a separate stack.",
            lambda_function=external_fn,
            tool_schema=agentcore.ToolSchema.from_inline(
                [
                    {
                        "name": "query_product_database",
                        "description": "Searches the internal database for products by display_name or legal_name.",
                        "inputSchema": agentcore.SchemaDefinition(
                            type=agentcore.SchemaDefinitionType.OBJECT,
                            properties={
                                "product_names": agentcore.SchemaDefinition(
                                        type=agentcore.SchemaDefinitionType.ARRAY,
                                        description="A list of product names to search in database (e.g., ['milk', 'eggs'])",
                                        # Define the type of items inside the array
                                        items=agentcore.SchemaDefinition(
                                            type=agentcore.SchemaDefinitionType.STRING
                                    )
                                )
                            },
                            required=["product_names"],
                        ),
                    }
                ]
            ),
        )

        # Output the Gateway URL
        cdk.CfnOutput(self, "GatewayUrl", value=self.gateway.gateway_url)

        # --- Agents Setup (Bedrock Runtimes) ---

        # Define event-assistant agent
        prefix = "EventAssistant"  # "EventAssistantAgent"

        # Define a common policy for Bedrock model invocation that ALL agents will need
        bedrock_policy = iam.PolicyStatement(
            effect=iam.Effect.ALLOW,
            actions=["bedrock:InvokeModel", "bedrock:InvokeModelWithResponseStream"],
            resources=[
                # Allows the Inference Profile in your region
                f"arn:aws:bedrock:{self.region}:{self.account}:inference-profile/*",
                # Allows the base Nova models in ANY region
                "arn:aws:bedrock:*::foundation-model/amazon.nova-*",
                # Allows the base Anthropic models in ANY region
                "arn:aws:bedrock:*::foundation-model/anthropic.*",
            ],
        )

        self.runtimes = {}

        runtime_name = f"{prefix.lower()}_agent"

        # /aws/vendedlogs/ prefix is required: AWS automatically manages the
        # resource policy for this prefix, allowing the vended-logs delivery
        # service to write without a manually created resource policy.
        log_group = logs.LogGroup(
            self,
            f"{prefix}RuntimeLogGroup",
            log_group_name=f"/aws/vendedlogs/bedrock-agentcore/runtimes/{runtime_name}",
            retention=logs.RetentionDays.ONE_WEEK,
            removal_policy=cdk.RemovalPolicy.DESTROY,
        )

        # Prepare environment variables
        env_vars = {"AWS_REGION": self.region, "PYTHONUNBUFFERED": "1"}

        # Add Gateway URL ONLY for the Nutritionist Agent
        env_vars["AGENT_GATEWAY_URL"] = self.gateway.gateway_url

        # Create the AgentCore Runtime
        runtime = agentcore.Runtime(
            self,
            f"{prefix}Runtime",
            runtime_name=runtime_name,
            agent_runtime_artifact=agentcore.AgentRuntimeArtifact.from_ecr_repository(
                repository, "latest"
            ),
            environment_variables=env_vars,
        )

        # ── Vended logs delivery pipeline ───────────────────────────────
        # AgentCore Runtimes emit application logs via the CloudWatch
        # vended-logs mechanism.  The runtime's IAM role does NOT write
        # directly; the CloudWatch Logs delivery service does, so
        # grant_write() on the runtime role is intentionally not used here.
        #
        # Three resources are required per runtime:
        #   1. DeliverySource  – identifies the producer (runtime ARN)
        #   2. DeliveryDestination – identifies the consumer (log group ARN)
        #   3. Delivery – wires source → destination

        delivery_source = logs.CfnDeliverySource(
            self,
            f"{prefix}RuntimeDeliverySource",
            name=f"{runtime_name}-logs-source",
            log_type="APPLICATION_LOGS",
            resource_arn=runtime.agent_runtime_arn,
        )

        delivery_destination = logs.CfnDeliveryDestination(
            self,
            f"{prefix}RuntimeDeliveryDestination",
            name=f"{runtime_name}-logs-destination",
            destination_resource_arn=log_group.log_group_arn,
            delivery_destination_type="CWL",
        )

        cfn_delivery = logs.CfnDelivery(
            self,
            f"{prefix}RuntimeDelivery",
            delivery_source_name=delivery_source.name,
            delivery_destination_arn=delivery_destination.attr_arn,
        )
        # delivery_source.name is a plain string, not a token, so
        # CloudFormation cannot infer ordering — make dependencies explicit.
        cfn_delivery.add_dependency(delivery_source)
        cfn_delivery.add_dependency(delivery_destination)

        # Grant permissions to invoke the Gateway and its tools
        runtime.add_to_role_policy(
            iam.PolicyStatement(
                actions=["bedrock-agentcore:InvokeGateway"],
                resources=[self.gateway.gateway_arn],
            )
        )

        # Allow invoking any tool under the gateway
        runtime.add_to_role_policy(
            iam.PolicyStatement(
                actions=["bedrock:InvokeInlineAgent"],
                resources=[
                    self.gateway.gateway_arn,
                    f"{self.gateway.gateway_arn}/*",
                ],
            )
        )

        self.gateway.grant_invoke(runtime)

        # Apply Model Permissions to ALL agents
        runtime.add_to_role_policy(bedrock_policy)

        self.runtimes[prefix] = runtime
        cdk.CfnOutput(self, f"{prefix}RuntimeArn", value=runtime.agent_runtime_arn)

        # To make it easy to find, output the ARN of the policy or the Runtime
        cdk.CfnOutput(
            self,
            f"{prefix}InvokePermission",
            value=f"Grant bedrock-agentcore:InvokeAgentRuntime on {runtime.agent_runtime_arn}*",
        )
