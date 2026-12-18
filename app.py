"""Piper AI • local sales assistant demo."""
import os
import re
from sales import router
from pathlib import Path

import httpx
from fastapi import FastAPI, HTTPException, Request
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

ROOT = Path(__file__).parent
app = FastAPI(title="Piper AI", version="0.2.0")
app.include_router(router)
# Fictional product facts. Keys are also the retrieval vocabulary.
FACTS = {
    "pricing price cost plans budget monthly much seats starter": "Northline Starter costs $49 per user per month. Team costs $79 per user per month and adds territory routing. Enterprise is quoted separately.",
    "crm integration integrations connect hubspot salesforce sync": "Northline syncs lead details and meeting requests to HubSpot and Salesforce. An administrator connects the CRM and maps the fields.",
    "security privacy access secure data encryption sso login": "Northline supports role-based access and encryption in transit. SSO is available on Enterprise. Ask the team about other security requirements.",
    "routing route territory assignment leads": "Northline assigns inbound leads by region and account owner. Unmatched leads go to a shared queue.",
    "trial demo meeting book schedule walkthrough": "Choose a time under Reserve a demo. Slots are reserved only in this local demo calendar.",
}
INTRO = "Northline helps sales teams route inbound leads, sync CRM records and collect meeting requests."
UNKNOWN = "I don’t have a verified answer for that. I can help with pricing, CRM integrations, routing or security."

class Chat(BaseModel):
    message: str = Field(min_length=1, max_length=600)

    history: list[str] = Field(default_factory=list, max_length=4)

@app.middleware("http")
async def local_only(request: Request, call_next):
    if request.headers.get("host","").split(":")[0] not in {"localhost","127.0.0.1","testserver"}:
        return http_error()
    if request.method == "POST" and (request.headers.get("sec-fetch-site") == "cross-site"
            or request.headers.get("content-type","").split(";")[0] != "application/json"):
        return http_error()
    return await call_next(request)

def http_error():
    from fastapi.responses import JSONResponse
    return JSONResponse({"detail":"Local JSON requests only"}, status_code=403)

def retrieve(message):
    terms = set(re.findall("[a-z]+", message.lower()))
    matches = sorted(FACTS, key=lambda k: len(terms.intersection(k.split())), reverse=True)
    return [FACTS[k] for k in matches if terms.intersection(k.split())][:2]

@app.post("/api/chat")
async def chat(body: Chat):
    if any(len(turn)>600 for turn in body.history):
        raise HTTPException(422, "History too long.")
    facts = retrieve(body.message)
    if not facts and re.search(r"\b(that|it|those|again|more|they|expand|example)\b",body.message,re.I):
        facts = next((retrieve(q) for q in reversed(body.history) if retrieve(q)), [])
    context = "\n".join(body.history + [body.message])
    if not facts:
        overview = re.search(r"\b(hello|hi|overview|northline|features)\b|what do you do",body.message,re.I)
        return {"answer": INTRO if overview else UNKNOWN, "mode":"local"}
    key = os.getenv("LLM_API_KEY")
    model = os.getenv("LLM_MODEL")
    if key and model:
        try:
            async with httpx.AsyncClient(timeout=10) as client:
                result = await client.post(os.getenv("LLM_URL","https://api.openai.com/v1/chat/completions"),
                    headers={"Authorization": "Bearer "+key},
                    json={"model":model,"messages":[
                        {"role":"system","content":"Answer briefly from these fictional product facts only. Never claim to book or perform actions. If insufficient, say you don't know.\n"+"\n".join(facts)},
                        {"role":"user","content":context}]})
                result.raise_for_status()
                answer = result.json()["choices"][0]["message"]["content"]
                if isinstance(answer,str) and answer.strip():
                    return {"answer":answer,"mode":"model"}
        except (ImportError, httpx.HTTPError, ValueError, KeyError, IndexError, TypeError):
            pass
    return {"answer":" ".join(facts),"mode":"local"}

app.mount("/", StaticFiles(directory=ROOT/"web",html=True), name="ui")
