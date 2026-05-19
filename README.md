# Event.Assistant

## GitHub and AWS IAM Setup
Before running the code, you need to establish trust between GitHub and AWS.

### 1. GitHub Secrets

In your GitHub Repository, go to Settings > Secrets and variables > Actions > Repository secrets and add:

`AWS_ACCOUNT_ID`: Your 12-digit AWS Account ID.

### 2. Create the IAM Deployment Role

You need a role that GitHub can assume via OIDC. Run this via AWS CLI or create it in the Console:

2.1. Select trusted entity:

- Trusted entity type: Web identity.
- Identity provider: `token.actions.githubusercontent.com`
- Audience: `sts.amazonaws.com`
- GitHub organization: `GenerativeAIHubSPAI`
- GitHub repository: `Event.Assistant`

2.2. Add permissions

- Select: `AdministratorAccess`

2.3. Name, review, and create:

- Role name: `event-assistant-infra-role`
- Description: Admin role to deploy AWS infrastructure for the Event-Assistant POC.


## Deploy AWS Infra

Run the [AWS Infraestructure — Event Assistant CDK Deploy](https://github.com/GenerativeAIHubSPAI/Event.Assistant/actions/workflows/infra-deploy.yml) workflow.
- What it does: Provisions the VPC, Aurora Serverless v2 Cluster, RDS Proxy, and the Search Lambda function.


## Ingest Catalog Data

Run the [Data — Sync Catalog to Database](https://github.com/GenerativeAIHubSPAI/Event.Assistant/actions/workflows/catalog-sync.yml) workflow.
- What it does: Downloads the [datania/mercadona-catalog](https://huggingface.co/datasets/datania/mercadona-catalog) from HuggingFace, parses the JSON files via ``scripts/sync_catalog.py``, and performs a bulk upload to Aurora.

To verify data ingestion without leaving GitHub, run the [Data — Query Products Table](https://github.com/GenerativeAIHubSPAI/Event.Assistant/actions/workflows/db-query.yml) workflow.
- Output: It will print a formatted table showing 10 sample products and the total row count in the Actions log using `script/query_products.py` file.


## Update Lambda Logic (Optional)
If you modify the search logic, run the [AWS Lambda — Update Code](https://github.com/GenerativeAIHubSPAI/Event.Assistant/actions/workflows/lambda-update.yml) workflow.
- What it does: Packages ``aws-infra/src/lambda/handler.py`` with its dependencies (psycopg, tabulate) and patches the Lambda function without a full CDK redeploy.
