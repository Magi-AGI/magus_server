from __future__ import annotations

import json
from typing import List

import os
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware

from .engine import MagusEngine, Goal, Modulator, Candidate, ScoreItem
from .schemas import (
    DecisionRequest,
    DecisionResponse,
    ScoreItemModel,
    HealthResponse,
)


APP_VERSION = "0.1.0"

app = FastAPI(title="MAGUS Decision Server", version=APP_VERSION)

# Allow broad CORS for development. Tighten in production.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Single shared engine instance (pure-Python by default)
USE_METTA = os.getenv("MAGUS_USE_METTA", "0") == "1"
ENGINE = MagusEngine(use_metta=USE_METTA)


@app.get("/healthz", response_model=HealthResponse)
def healthz() -> HealthResponse:
    return HealthResponse(status="ok", version=APP_VERSION, mettaEnabled=ENGINE.use_metta)


@app.post("/api/v1/decision", response_model=DecisionResponse)
def decide(body: DecisionRequest) -> DecisionResponse:
    goals: List[Goal] = [Goal(g.name, g.priority, g.weight) for g in body.goals]
    modulators: List[Modulator] = []
    if body.modulators:
        modulators = [Modulator(m.name, m.value) for m in body.modulators]

    candidates: List[Candidate] = []
    for c in body.candidates:
        candidates.append(
            Candidate(
                name=c.name,
                expected_utility=c.expectedUtility,
                goal_satisfactions=c.goalSatisfactions,
            )
        )

    scores, best = ENGINE.score_candidates(
        candidates=candidates,
        goals=goals,
        modulators=modulators,
        timestamp=body.timestamp,
    )

    return DecisionResponse(
        scores=[ScoreItemModel(name=s.name, score=s.score) for s in scores],
        best=ScoreItemModel(name=best.name, score=best.score),
    )


@app.websocket("/ws/decision")
async def ws_decide(ws: WebSocket):
    await ws.accept()
    try:
        while True:
            raw = await ws.receive_text()
            try:
                payload = json.loads(raw)
                req = DecisionRequest.model_validate(payload)
            except Exception as e:
                await ws.send_text(json.dumps({"error": f"invalid_request: {e}"}))
                continue

            goals: List[Goal] = [Goal(g.name, g.priority, g.weight) for g in req.goals]
            modulators: List[Modulator] = []
            if req.modulators:
                modulators = [Modulator(m.name, m.value) for m in req.modulators]

            candidates: List[Candidate] = []
            for c in req.candidates:
                candidates.append(
                    Candidate(
                        name=c.name,
                        expected_utility=c.expectedUtility,
                        goal_satisfactions=c.goalSatisfactions,
                    )
                )

            scores, best = ENGINE.score_candidates(
                candidates=candidates,
                goals=goals,
                modulators=modulators,
                timestamp=req.timestamp,
            )

            resp = DecisionResponse(
                scores=[ScoreItemModel(name=s.name, score=s.score) for s in scores],
                best=ScoreItemModel(name=best.name, score=best.score),
            )

            await ws.send_text(resp.model_dump_json())
    except WebSocketDisconnect:
        # Client disconnected; nothing to do.
        return


# Local dev entry point: `uvicorn neoterics.magus_server.main:app --reload`
