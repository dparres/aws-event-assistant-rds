import aws_cdk as cdk
from aws_cdk import (
    aws_ecs as ecs,
    aws_ec2 as ec2,
    aws_iam as iam,
    aws_logs as logs,
    aws_secretsmanager as secretsmanager
)
from constructs import Construct
from config.ecs_config import UI_ECS_CONFIG

class UIEcsStack(cdk.Stack):
    def __init__(
        self, 
        scope: Construct, 
        construct_id: str, 
        vpc: ec2.IVpc, 
        repository, # ecr.IRepository
        agent_runtime_arn: str,
        db_secret: secretsmanager.ISecret,
        db_security_group: ec2.ISecurityGroup,
        **kwargs
    ) -> None:
        super().__init__(scope, construct_id, **kwargs)

        # 1. Grupo de Logs
        log_group = logs.LogGroup(
            self, "UILogGroup",
            log_group_name=f"/aws/ecs/{UI_ECS_CONFIG.service_name}",
            retention=logs.RetentionDays.ONE_WEEK,
            removal_policy=UI_ECS_CONFIG.removal_policy
        )

        # 2. Roles de IAM
        execution_role = iam.Role(
            self, "UIExecutionRole",
            assumed_by=iam.ServicePrincipal("ecs-tasks.amazonaws.com"),
            managed_policies=[
                iam.ManagedPolicy.from_aws_managed_policy_name("service-role/AmazonECSTaskExecutionRolePolicy")
            ]
        )
        repository.grant_pull(execution_role)

        task_role = iam.Role(
            self, "UITaskRole",
            assumed_by=iam.ServicePrincipal("ecs-tasks.amazonaws.com"),
            description="Role for the Streamlit app to invoke Bedrock"
        )
        
        task_role.add_to_policy(
            iam.PolicyStatement(
                actions=["bedrock-agentcore:InvokeAgentRuntime"],
                resources=[f"{agent_runtime_arn}*"]
            )
        )

        # Secret Manager Permission (To fetch DB credentials)
        db_secret.grant_read(task_role)

        # 3. Cluster ECS
        cluster = ecs.Cluster(
            self, "UICluster",
            vpc=vpc,
            cluster_name=UI_ECS_CONFIG.cluster_name
        )

        # 4. Task Definition (Definición de la tarea)
        task_definition = ecs.FargateTaskDefinition(
            self, "UITaskDef",
            cpu=UI_ECS_CONFIG.cpu,
            memory_limit_mib=UI_ECS_CONFIG.memory_mib,
            runtime_platform=ecs.RuntimePlatform(
                operating_system_family=ecs.OperatingSystemFamily.LINUX,
                cpu_architecture=ecs.CpuArchitecture.ARM64,
            ),
            execution_role=execution_role,
            task_role=task_role,
        )

        # Añadir el contenedor a la tarea
        container = task_definition.add_container(
            "UIContainer",
            image=ecs.ContainerImage.from_ecr_repository(repository, UI_ECS_CONFIG.image_tag),
            logging=ecs.LogDrivers.aws_logs(
                stream_prefix="event-assistant-ui",
                log_group=log_group
            ),
            environment={
                "AGENT_RUNTIME_ARN": agent_runtime_arn,
                "AWS_REGION": self.region,
                "PYTHONUNBUFFERED": "1",
                "DB_SECRET_NAME": db_secret.secret_name
            }
        )

        container.add_port_mappings(
            ecs.PortMapping(
                container_port=UI_ECS_CONFIG.container_port,
                host_port=UI_ECS_CONFIG.host_port,
                protocol=ecs.Protocol.TCP
            )
        )

        # 5. Servicio Fargate (Lanzamiento en Subnet Pública con IP)
        self.service = ecs.FargateService(
            self, "UIService",
            cluster=cluster,
            task_definition=task_definition,
            desired_count=UI_ECS_CONFIG.desired_count,
            assign_public_ip=True,
            vpc_subnets=ec2.SubnetSelection(subnet_type=ec2.SubnetType.PUBLIC),
            service_name=UI_ECS_CONFIG.service_name
        )

        # 6. Seguridad: Abrir puerto 8080 para acceso directo por IP
        self.service.connections.allow_from_any_ipv4(
            ec2.Port.tcp(UI_ECS_CONFIG.container_port),
            description="Allow direct access to Streamlit"
        )

        # Allow the ECS service to connect TO the DB security group
        self.service.connections.allow_to(
            db_security_group,
            ec2.Port.tcp(5432),
            description="UI to Aurora"
        )

        # NEW: Export the security group so we can link it to the DB
        self.ecs_sg = self.service.connections.security_groups[0]

        # Outputs para facilitar la vida en la consola
        cdk.CfnOutput(self, "ClusterName", value=cluster.cluster_name)
        cdk.CfnOutput(self, "ServiceName", value=self.service.service_name)
