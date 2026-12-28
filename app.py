"""The HTTP surface: a small API plus one static page.

    uvicorn app:app --reload
    then open http://127.0.0.1:8000

No API keys, no external services. The deterministic agents in agents/ are the
default path; nothing here calls a model.
"""

from __future__ import annotations

import json
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel

from agents.badworker import BadWorker
from agents.impersonator import Impersonator
from agents.researcher import Researcher
from agents.sockpuppet import SockPuppet
from agents.verifier import Verifier
from agents.writer import Writer
from core import registry, trust
from core.identity import new_agent
from core.orchestrator import KillSwitchEngaged, Network
from store import Store

BASE = Path(__file__).parent
STORE_PATH = BASE / "vouch.db"

app = FastAPI(title="vouch", description="A trust layer for networks of AI agents.")

store = Store(str(STORE_PATH))
network = Network(store, str(BASE / "data" / "docs"))

_researcher = Researcher(new_agent(), network.corpus)
_writer = Writer(new_agent())
_verifier = Verifier(new_agent(), network.corpus)
network.join(_researcher, "demo", 60.0)
network.join(_writer, "demo", 55.0)
network.join(_verifier, "demo", 70.0)


class AskRequest(BaseModel):
    question: str


@app.get("/")
def index() -> FileResponse:
    return FileResponse(BASE / "static" / "index.html")


@app.get("/api/agents")
def agents() -> list[dict]:
    return [registry.card(store, row["agent_id"]) for row in store.agents()]


@app.get("/api/audit")
def audit(limit: int = 100) -> list[dict]:
    return store.audit_log(limit)


@app.get("/api/questions")
def questions() -> list[dict]:
    return json.loads((BASE / "data" / "questions.json").read_text())


@app.post("/api/ask")
def ask(request: AskRequest) -> dict:
    try:
        return network.run_task(request.question)
    except KillSwitchEngaged:
        raise HTTPException(status_code=503, detail="network halted by operator")


@app.post("/api/kill")
def kill() -> dict:
    network.kill()
    return {"halted": True}


@app.post("/api/resume")
def resume() -> dict:
    network.killed = False
    store.audit("kill_switch_released", detail="operator resumed the network")
    return {"halted": False}


@app.post("/api/attacks/{name}")
def run_attack(name: str) -> dict:
    """Run one of the three attacks live, for the demo."""
    if name == "impersonation":
        attacker = Impersonator(new_agent())
        victim = _researcher.identity.agent_id
        before = store.agent(victim)["reputation"]
        code = attacker.forge(network, victim, f"demo-{name}")
        return {"attack": name, "response": code, "blocked": code != "accepted",
                "before": before, "after": store.agent(victim)["reputation"]}

    if name == "fake-reviews":
        attacker = SockPuppet(new_agent())
        target = _writer.identity.agent_id
        outcome = attacker.run(network, target, f"demo-{name}")
        return {"attack": name, **outcome, "blocked": outcome["counted"] == 0}

    if name == "bad-work":
        worker = BadWorker(new_agent())
        worker_id = network.join(worker, "attacker", 80.0)
        result = network.run_task(
            "How many days of paid annual leave do I get in a year?",
            f"demo-{name}", force={"compose": worker_id},
        )
        return {"attack": name, "blocked": result["status"] == "rejected",
                "response": result["verdict"],
                "after": store.agent(worker_id)["reputation"]}

    raise HTTPException(status_code=404, detail="unknown attack")
