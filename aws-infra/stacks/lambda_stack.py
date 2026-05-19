from aws_cdk import (
    Stack,
    aws_lambda as _lambda,
    aws_ec2 as ec2,
    aws_rds as rds,
    aws_secretsmanager as secretsmanager,
    Duration
)
# Use the Alpha module for automated dependency bundling
from aws_cdk.aws_lambda_python_alpha import PythonFunction
from constructs import Construct


class LambdaDbStack(Stack):
    def __init__(
        self, 
        scope: Construct, 
        construct_id: str, 
        vpc: ec2.IVpc, 
        lambda_sg: ec2.ISecurityGroup,
        proxy: rds.IDatabaseProxy,
        db_secret: secretsmanager.ISecret,
        **kwargs
    ) -> None:
        super().__init__(scope, construct_id, **kwargs)

        # The Lambda Function using PythonFunction for auto-bundling
        self.handler = PythonFunction(
            self, "EventQueryHandler",
            function_name="event-assistant-query-handler",
            entry="src/lambda",           # Path to folder containing handler.py and requirements.txt
            index="handler.py",           # The file containing the code
            handler="lambda_handler",     # The function name inside handler.py
            runtime=_lambda.Runtime.PYTHON_3_12,
            vpc=vpc,
            vpc_subnets=ec2.SubnetSelection(
                subnet_type=ec2.SubnetType.PRIVATE_WITH_EGRESS
            ),
            security_groups=[lambda_sg],
            timeout=Duration.seconds(30),
            environment={
                "DB_PROXY_ENDPOINT": proxy.endpoint,
                "DB_SECRET_ARN": db_secret.secret_arn,
                "DB_NAME": "EventAssistantDB"
            }
        )

        # Grant Lambda access to the Secret
        db_secret.grant_read(self.handler)
        
        # Grant Lambda connection access to the Proxy
        # Note: 'postgres' is the default username expected for connection pooling logic
        proxy.grant_connect(self.handler, "postgres")
