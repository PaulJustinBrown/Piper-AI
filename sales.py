"""Local sales workflow. No outbound calls or delivery."""
from contextlib import closing
from datetime import datetime, timedelta, timezone
from pathlib import Path
import os
import sqlite3

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from typing import Literal

router = APIRouter()
CARDS = {
    "CRM sync": ("Connect your CRM", "Northline supports HubSpot and Salesforce. An administrator connects the CRM and maps lead and meeting fields.", "Which CRM does your team use?"),
    "Lead routing": ("Give each lead an owner", "Northline uses region and account ownership to route inbound leads. Unmatched leads enter a shared queue.", "Do you assign leads by geography or account?"),
    "Security": ("Control access", "Northline supports role-based access and encryption in transit. Enterprise adds single sign-on.", "Does your team require SSO?"),
    "General tour": ("From question to meeting", "Northline helps sales teams route inbound leads, sync CRM records and collect meeting requests.", "What would you like to improve first?"),
    "Pricing": ("Compare plans", "Starter is $49 per user per month. Team is $79 per user per month and adds territory routing. Enterprise pricing requires a quote.", "How many seats do you need?")
}

def database():
    return sqlite3.connect(os.getenv("RELAY_DB", str(Path(__file__).with_name("requests.sqlite3"))))

def slots():
    today = datetime.now(timezone.utc).date()
    return [f"{day}T{hour}:00:00Z" for n in range(1,8)
            if (day := today + timedelta(days=n)).weekday() < 5 for hour in (15,18)]

def initialize(db):
    db.execute("""CREATE TABLE IF NOT EXISTS bookings(
        slot TEXT PRIMARY KEY, created TEXT DEFAULT CURRENT_TIMESTAMP,
        name TEXT, email TEXT, size TEXT, need TEXT, route TEXT,
        summary TEXT, followup TEXT, consent INTEGER)""")

@router.get("/api/slots")
def available():
    with closing(database()) as db, db:
        initialize(db)
        taken = {row[0] for row in db.execute("SELECT slot FROM bookings")}
    return [slot for slot in slots() if slot not in taken]

class Booking(BaseModel):
    name: str = Field(min_length=1,max_length=80)
    email: str = Field(max_length=180,pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    size: Literal["1–10","11–50","51–200","201+"]
    need: Literal["CRM sync","Lead routing","Security","General tour"]
    time: str
    consent: bool
    topics: list[Literal["CRM sync","Lead routing","Security","General tour","Pricing"]] = Field(default_factory=list,max_length=5)

@router.post("/api/requests",status_code=201)
def book(lead:Booking):
    if not lead.name.strip() or not lead.consent or lead.time not in slots():
        raise HTTPException(422,"Choose a valid time and consent to local storage.")
    route = "Enterprise" if lead.size in ("51–200","201+") else "Growth"
    if lead.need=="Security":
        route="Solutions"
    topics = ", ".join(dict.fromkeys(lead.topics)) or lead.need
    summary = f"{lead.size} seats. Priority: {lead.need}. Explored: {topics}. Owner: {route}."
    followup = f"Hi {lead.name.strip()}, thanks for your interest in Northline. We’ll focus on {lead.need.lower()} during your demo on {lead.time[:10]} at {lead.time[11:16]} UTC."
    try:
        with closing(database()) as db, db:
            initialize(db)
            db.execute("""INSERT INTO bookings
                (slot,name,email,size,need,route,summary,followup,consent)
                VALUES(?,?,?,?,?,?,?,?,?)""",(lead.time,lead.name.strip(),lead.email.lower(),
                lead.size,lead.need,route,summary,followup,1))
    except sqlite3.IntegrityError:
        raise HTTPException(409,"Slot taken. Please choose another.")
    return {"status":"reserved locally","route":route,"summary":summary,"followup":followup}

@router.get("/api/cards")
def cards():
    return CARDS
