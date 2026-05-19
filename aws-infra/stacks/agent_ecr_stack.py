import aws_cdk as cdk
from aws_cdk import aws_ecr as ecr
from constructs import Construct

from config import (
    EVENT_ASSISTANT_AGENT_ECR_CONFIG,
    EVENT_ASSISTANT_UI_ECR_CONFIG
)

class RegistryStack(cdk.Stack):
    def __init__(self, scope: Construct, construct_id: str, **kwargs: object) -> None:
        super().__init__(scope, construct_id, **kwargs)

        self.repositories: dict[str, ecr.IRepository] = {}

        # Función auxiliar para crear repositorios de forma consistente
        def create_repo(logical_id, cfg):
            repo = ecr.Repository(
                self,
                f"{logical_id}Repository",
                repository_name=cfg.repository_name,
                image_scan_on_push=cfg.scan_on_push,
                image_tag_mutability=(
                    ecr.TagMutability.IMMUTABLE if cfg.tag_immutability 
                    else ecr.TagMutability.MUTABLE
                ),
                removal_policy=(
                    cdk.RemovalPolicy.DESTROY if cfg.removal_policy == "DESTROY" 
                    else cdk.RemovalPolicy.RETAIN
                ),
                lifecycle_rules=[
                    ecr.LifecycleRule(
                        description="Expire untagged images after 1 day",
                        tag_status=ecr.TagStatus.UNTAGGED,
                        max_image_age=cdk.Duration.days(1),
                    )
                ]
            )
            return repo

        # Crear Repositorio del Agente
        self.agent_repo = create_repo("EventAssistantAgent", EVENT_ASSISTANT_AGENT_ECR_CONFIG)
        self.repositories[EVENT_ASSISTANT_AGENT_ECR_CONFIG.repository_name] = self.agent_repo

        # Crear Repositorio de la UI (Streamlit)
        self.ui_repo = create_repo("EventAssistantUI", EVENT_ASSISTANT_UI_ECR_CONFIG)
        self.repositories[EVENT_ASSISTANT_UI_ECR_CONFIG.repository_name] = self.ui_repo

        # Outputs para facilitar el Push desde la terminal
        cdk.CfnOutput(self, "AgentRepoUri", value=self.agent_repo.repository_uri)
        cdk.CfnOutput(self, "UIRepoUri", value=self.ui_repo.repository_uri)
