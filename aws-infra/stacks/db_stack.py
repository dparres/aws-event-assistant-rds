from aws_cdk import (
    Stack,
    aws_ec2 as ec2,
    aws_rds as rds,
    CfnOutput
)
from constructs import Construct
from config.db_config import DB_CONFIG

class DatabaseStack(Stack):
    def __init__(
        self, 
        scope: Construct, 
        construct_id: str, 
        vpc: ec2.IVpc, 
        lambda_sg: ec2.ISecurityGroup,
        **kwargs
    ) -> None:
        super().__init__(scope, construct_id, **kwargs)

        # 1. Aurora Serverless v2 Cluster
        self.cluster = rds.DatabaseCluster(
            self, "EventAssistantCluster",
            engine=rds.DatabaseClusterEngine.aurora_postgres(
                version=rds.AuroraPostgresEngineVersion.VER_16_4
            ),
            writer=rds.ClusterInstance.serverless_v2(
                "writer",
                publicly_accessible=True 
            ),
            serverless_v2_min_capacity=DB_CONFIG.min_capacity,
            serverless_v2_max_capacity=DB_CONFIG.max_capacity,
            vpc=vpc,
            vpc_subnets=ec2.SubnetSelection(subnet_type=ec2.SubnetType.PUBLIC),
            # ADD THIS LINE:
            subnet_group=rds.SubnetGroup(
                self, "EventAssistantPublicSubnetGroup",
                vpc=vpc,
                description="Public subnet group for catalog sync",
                vpc_subnets=ec2.SubnetSelection(subnet_type=ec2.SubnetType.PUBLIC)
            ),
            default_database_name=DB_CONFIG.database_name,
            removal_policy=DB_CONFIG.removal_policy,
        )

        # 2. Security Rules
        # MODIFICATION: Allow Inbound traffic from anywhere on port 5432
        self.cluster.connections.allow_from_any_ipv4(
            ec2.Port.tcp(5432),
            description="Allow public access for catalog sync script"
        )

        # Existing rule for Lambda SG via Proxy
        self.proxy = self.cluster.add_proxy(
            "EventAssistantProxy",
            vpc=vpc,
            secrets=[self.cluster.secret],
            debug_logging=True,
            vpc_subnets=ec2.SubnetSelection(subnet_type=ec2.SubnetType.PRIVATE_WITH_EGRESS),
        )
        self.proxy.connections.allow_from(lambda_sg, ec2.Port.tcp(5432))

        CfnOutput(self, "ProxyEndpoint", value=self.proxy.endpoint)
        CfnOutput(self, "SecretArn", value=self.cluster.secret.secret_arn)
        # Add output for the Cluster Writer Endpoint for your script
        CfnOutput(self, "DbClusterEndpoint", value=self.cluster.cluster_endpoint.hostname)
