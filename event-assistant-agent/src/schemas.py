from typing import Any, Dict, Optional

from pydantic import BaseModel

from src.config import NOVA_2_MODEL_ID


class InvocationRequest(BaseModel):
    inputText: Optional[str] = None
    input: Optional[Dict[str, Any]] = None
    model_id: Optional[str] = NOVA_2_MODEL_ID
    output: Optional[Dict[str, Any]] = None
