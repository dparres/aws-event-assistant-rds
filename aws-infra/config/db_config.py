from dataclasses import dataclass
import aws_cdk as cdk

@dataclass(frozen=True)
class AuroraConfig:
    cluster_identifier: str = "event-assistant-db"
    engine_version: str = "16.4"  # PostgreSQL 16
    min_capacity: float = 0.5    # Minimum ACU
    max_capacity: float = 2.0    # Maximum ACU
    database_name: str = "EventAssistantDB"
    backup_retention_days: int = 7
    removal_policy: cdk.RemovalPolicy = cdk.RemovalPolicy.DESTROY  # Change to RETAIN for Prod

DB_CONFIG = AuroraConfig()
