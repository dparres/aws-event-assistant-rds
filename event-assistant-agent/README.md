# Nutritionist Agent
A professional culinary health expert powered by Amazon Nova and Strands Agents. This service performs deep nutritional analysis on recipes by querying food databases via MCP (Model Context Protocol) and returning structured, Step Function-ready data.

## 🏗 Project Structure
```text
.
├── src
│   ├── agent          # AI Logic (Core initialization and System Prompts)
│   ├── api            # FastAPI routes and health endpoints
│   ├── config.py      # AWS Auth (SigV4) and Environment configuration
│   ├── main.py        # Application entry point
│   └── schemas.py     # Pydantic models for Bedrock/Step Function compat
├── Dockerfile         # High-performance uv-based container build
└── pyproject.toml     # Dependency management with strict versioning
```

## 🚀 Getting Started
### Prerequisites
- Python 3.12+
-uv installed locally
-AWS Credentials with access to Amazon Bedrock (specifically Nova-2-Lite)
-Agent Gateway URL for MCP tool access

### Local Development
1. Sync dependencies:
```bash
uv sync
```

2. Set Environment Variables:
```bash
export AGENT_GATEWAY_URL="your-gateway-url"
export AWS_REGION="eu-central-1"
```

3Run the application:
```bash
python -m src.main
```

### Docker Deployment
Build and run using the optimized uv multi-stage build:
```bash
docker build -t nutritionist-agent .
docker run -p 8080:8080 \
  -e AWS_REGION=eu-central-1 \
  -e AGENT_GATEWAY_URL=http://your-gateway \
  nutritionist-agent
```

## API Reference

POST /invocations
Invoke the agent to analyze a recipe. The endpoint is designed to be flexible, accepting either raw text or structured output from a previous "Instructor Agent" step.

Request Body (Standard):

```json
{
  "inputText": "Nutritional analysis for 100g of Atlantic Salmon."
}
```

Request Body (Step Function / Pipeline):

```json
{
  "output": {
    "recipe_title": "Grilled Salmon",
    "ingredients_list": ["100g Salmon", "1 tsp Olive Oil"],
    "instructions": "Grill for 5 minutes per side."
  }
}
```

Response:

```json
{
  "output": {
    "recipe_title": "Grilled Salmon",
    "nutrition_summary": {
      "total_calories": 240,
      "breakdown": [
        {
          "item": "Atlantic Salmon",
          "calories": 208,
          "protein": 20,
          "notes": "Rich in Omega-3"
        }
      ]
    },
    "final_message": "A heart-healthy choice! 🐟"
  },
  "agent_name": "nutritionist_agent",
  "feedback": "Nutrition analysis complete."
}
```

GET /ping
Health check endpoint.

```json
{ "status": "healthy" }
```

## 🛠 Tech Stack
- Framework: FastAPI
-Orchestration: Strands Agents
-LLM: Amazon Nova-2-Lite (via Bedrock)
-Tools: MCP (Model Context Protocol) via mcp-proxy-for-aws
-Auth: AWS SigV4 (via httpx-aws-auth)
-Package Manager: uv

## ⚖️ Operational Rules
The agent follows strict constraints defined in prompts.py:
- Zero Verbosity: No "Chain of Thought" in the final output.
- JSON Only: Guaranteed valid JSON response using regex extraction and single-to-double quote correction logic.
- Generic Fallback: Defaults to USDA standard serving sizes (100g) if quantities are missing.
