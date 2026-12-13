from typing import Any

from pydantic import BaseModel, ConfigDict


class ModelMetadata(BaseModel):

    model_config = ConfigDict(
        arbitrary_types_allowed=True
    )

    name: str

    version: str

    model_type: str

    accuracy: float

    checkpoint_path: str

    loaded: bool

    model: Any = None

    processor: Any = None