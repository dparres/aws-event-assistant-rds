from fastapi import APIRouter, HTTPException

from src.agent.core import call_event_assistant_agent
from src.schemas import InvocationRequest

router = APIRouter()


@router.post("/invocations")
async def invoke(request: InvocationRequest):

    # Identify input source
    prompt = (
        request.output
        or (request.input.get("prompt") if request.input else None)
        or request.inputText
    )

    if not prompt:
        raise HTTPException(status_code=400, detail="Missing prompt or input data")

    # Call Agent
    model_id = request.model_id or (
        request.input.get("model_id") if request.input else None
    )

    try:
        # Run Agent
        result_json = (
            await call_event_assistant_agent(prompt, model_id)
            if model_id
            else await call_event_assistant_agent(prompt)
        )

        return result_json

    except Exception as e:
        '''raise HTTPException(
            status_code=500, detail=f"Event-Assistant Agent failed: {str(e)}"
        )'''
        return {"error": f"Event-Assistant Agent failed: {str(e)}"}


@router.get("/ping")
async def ping():
    return {"status": "healthy"}
