"""
Configuración de ECS Fargate para el servicio UI del Asistente de Eventos.
"""
from dataclasses import dataclass
import aws_cdk as cdk

@dataclass(frozen=True)
class EcsServiceConfig:
    """Configuración inmutable para el servicio ECS Fargate de la UI."""

    # --- Identificación ---
    cluster_name: str = "event-assistant-ui-cluster"
    service_name: str = "event-assistant-ui-service"

    # --- Sizing de la Tarea ---
    cpu: int = 512
    memory_mib: int = 1024 

    # --- Puertos ---
    container_port: int = 8080
    host_port: int = 8080 # En Fargate deben ser iguales

    # --- Escalado ---
    desired_count: int = 1

    # --- Mantenimiento y Logs ---
    log_retention_days: int = 7
    removal_policy: cdk.RemovalPolicy = cdk.RemovalPolicy.DESTROY

    # --- ECR ---
    image_tag: str = "latest"

UI_ECS_CONFIG = EcsServiceConfig()
