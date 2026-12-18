from unittest import TestCase
from unittest.mock import patch
from tempfile import TemporaryDirectory
from fastapi.testclient import TestClient
import sqlite3
import os
import httpx
from app import app

class Demo(TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.db=tmp.name+"/test.sqlite3"
        env=patch.dict(os.environ,RELAY_DB=self.db,LLM_API_KEY="")
        env.start()
        self.addCleanup(env.stop)
        self.client=TestClient(app)
        self.lead=dict(name="Alex",email="alex@example.com",size="51–200",
                       need="CRM sync",time=self.client.get("/api/slots").json()[0],consent=True)

    def test_ui(self):
        for path in ["/","/style.css","/app.js"]:
            self.assertEqual(self.client.get(path).status_code,200)
        self.assertEqual(self.client.get("/requests.sqlite3").status_code,404)

    def test_pricing(self):
        response=self.client.post("/api/chat",json={"message":"How much does it cost?"})
        self.assertIn("$49",response.json()["answer"])

    def test_unknown(self):
        response=self.client.post("/api/chat",json={"message":"Can it make pizza?"})
        self.assertIn("verified",response.json()["answer"])

    def test_fallback(self):
        with patch.dict(os.environ,LLM_API_KEY="fake",LLM_MODEL="fake"),patch("app.httpx.AsyncClient") as client:
            client.return_value.__aenter__.return_value.post.side_effect=httpx.ReadTimeout("timeout")
            response=self.client.post("/api/chat",json={"message":"CRM"})
            self.assertEqual(response.json()["mode"],"local")

    def test_routing(self):
        for size,need,route in [("1–10","CRM sync","Growth"),("201+","CRM sync","Enterprise"),
                                ("201+","Security","Solutions")]:
            response=self.client.post("/api/requests",json=dict(self.lead,size=size,need=need,time=self.client.get("/api/slots").json()[0]))
            self.assertEqual(response.json()["route"],route)
        with sqlite3.connect(self.db) as db:
            self.assertEqual(db.execute("SELECT count(*) FROM bookings").fetchone()[0],3)

    def test_validation(self):
        for change in [dict(consent=False),dict(email="broken"),dict(time="  "),dict(size="0")]:
            self.assertEqual(self.client.post("/api/requests",json={**self.lead,**change}).status_code,422)

    def test_conflict(self):
        first=self.client.post("/api/requests",json=self.lead)
        self.assertEqual(first.status_code,201)
        self.assertIn("CRM sync", first.json()["summary"])
        self.assertIn("Alex", first.json()["followup"])
        self.assertNotIn(self.lead["time"], self.client.get("/api/slots").json())
        self.assertEqual(self.client.post("/api/requests",json=self.lead).status_code,409)

    def test_followup(self):
        response=self.client.post("/api/chat",json={"history":["How much?"],"message":"Tell me more"})
        self.assertIn("$49", response.json()["answer"])

    def test_cards(self):
        cards=self.client.get("/api/cards").json()
        self.assertEqual(len(cards),5)
        self.assertTrue(all(len(card)==3 for card in cards.values()))

    def test_model(self):
        with patch.dict(os.environ,LLM_API_KEY="test",LLM_MODEL="test"),patch("app.httpx.AsyncClient") as client:
            client.return_value.__aenter__.return_value.post.return_value=httpx.Response(
                200,request=httpx.Request("POST","https://example.org"),
                json={"choices":[{"message":{"content":"HubSpot is supported."}}]})
            response=self.client.post("/api/chat",json={"message":"CRM"})
            self.assertEqual(response.json()["mode"],"model")
