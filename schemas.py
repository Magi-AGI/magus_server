from __future__ import annotations

from typing import Dict, List, Optional
from pydantic import BaseModel, Field, field_validator


class GoalModel(BaseModel):
    name: str
    priority: float = Field(ge=0.0, le=1.0)
    weight: float = Field(ge=0.0, le=1.0)


class ModulatorModel(BaseModel):
    name: str
    value: float = Field(ge=0.0, le=1.0)


class CandidateModel(BaseModel):
    name: str
    expectedUtility: Optional[float] = Field(default=None)
    goalSatisfactions: Optional[Dict[str, float]] = None

    @field_validator("goalSatisfactions")
    @classmethod
    def _validate_goal_satisfactions(cls, v: Optional[Dict[str, float]]):
        if v is None:
            return v
        for k, val in v.items():
            if not isinstance(val, (int, float)):
                raise ValueError(f"goalSatisfactions['{k}'] must be a number")
            if not (0.0 <= float(val) <= 1.0):
                raise ValueError(f"goalSatisfactions['{k}'] must be in [0,1]")
        return v


class DecisionRequest(BaseModel):
    agentId: Optional[str] = None
    timestamp: Optional[float] = None
    goals: List[GoalModel]
    candidates: List[CandidateModel]
    modulators: Optional[List[ModulatorModel]] = None


class ScoreItemModel(BaseModel):
    name: str
    score: float


class DecisionResponse(BaseModel):
    scores: List[ScoreItemModel]
    best: ScoreItemModel


class HealthResponse(BaseModel):
    status: str
    version: str
    mettaEnabled: bool
