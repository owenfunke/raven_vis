from typing import Any, Literal

from pydantic import BaseModel, Field


class RetrosynthesisRequest(BaseModel):
    message: str = Field(min_length=1, max_length=1200)
    max_steps: int = Field(default=6, ge=1, le=20)
    molecule: str | None = Field(default=None, max_length=512)
    objective: str | None = Field(default=None, max_length=500)


class MoleculeNode(BaseModel):
    name: str
    count: int = Field(ge=1)
    smiles: str | None = None
    score: float | None = None
    role: Literal["reactant", "product", "catalyst", "byproduct", "excess"] | None = None


class RetrosynthesisStep(BaseModel):
    step: int = Field(ge=1)
    molecules: list[MoleculeNode]
    description: str | None = None


class RetrosynthesisResponse(BaseModel):
    molecule: str
    steps: list[RetrosynthesisStep]
    raw: dict[str, Any]
    source: str = "ssh-raven-runner"


class HealthResponse(BaseModel):
    status: str
    app: str
