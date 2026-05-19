import json
import logging
import re

from mcp.client.streamable_http import streamablehttp_client
from strands import Agent
from strands.models import BedrockModel
from strands.tools.mcp.mcp_client import MCPClient
from tenacity import (
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

from src.agent.prompts import EVENT_ASSISTANT_SYSTEM_PROMPT
from src.config import AWSSIGV4, GATEWAY_URL, NOVA_2_MODEL_ID

logger = logging.getLogger(__name__)


class JSONParsingError(Exception):
    """Raised when the agent fails to return valid JSON."""

    pass


def parse_agent_response(response) -> dict:
    """Extracts text content and parses JSON from agent response."""
    # Handle Strands response object or string
    response_text = getattr(response, "content", str(response))

    # Extract JSON via regex
    match = re.search(r"(\{.*\})", response_text, re.DOTALL)
    if not match:
        raise JSONParsingError("No JSON block found in response.")

    json_str = match.group(1).strip()
    try:
        data = json.loads(json_str)
        data["_raw_text"] = response_text
        return data
    except json.JSONDecodeError:
        # Retry with a simple single-quote fix
        try:
            fixed_json = json_str.replace("'", '"')
            data = json.loads(fixed_json)
            data["_raw_text"] = response_text
            return data
        except Exception:
            raise JSONParsingError("Failed to decode JSON block.")


'''@retry(
    retry=retry_if_exception_type((JSONParsingError, Exception)),
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=1, min=1, max=4),
    before_sleep=lambda rs: logger.warning(
        f"Retrying Event Assistant Agent... Attempt {rs.attempt_number}"
    ),
)'''

async def call_event_assistant_agent(
    prompt: str, model_id: str = NOVA_2_MODEL_ID
) -> dict:
    """Invokes the event assistant agent and ensures valid JSON is returned."""
    transport_factory = lambda: streamablehttp_client(
        url=GATEWAY_URL.rstrip("/"), auth=AWSSIGV4
    )

    with MCPClient(transport_factory) as client:
        tools = client.list_tools_sync()
        nova_model = BedrockModel(
            model_id=model_id,
            streaming=False,
            inference_config={
                "maxTokens": 5000, # Valor máximo según especificaciones de Nova Pro
                # "temperature": 0.1  # Menos alucinación y más concisión
            }
        )

        event_assistant_agent = Agent(
            model=nova_model,
            tools=tools,
            system_prompt=EVENT_ASSISTANT_SYSTEM_PROMPT,
        )

        # Using invoke_async to stay consistent with FastAPI async def
        response = await event_assistant_agent.invoke_async(prompt)
        # return parse_agent_response(response)
        return response
