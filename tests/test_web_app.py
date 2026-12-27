import tempfile
import unittest

from fastapi.testclient import TestClient
from web_app import create_app


class WebAppTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.client = TestClient(create_app(self.temp.name, demo=False))
        self.client.__enter__()
        self.addCleanup(self.client.__exit__, None, None, None)

    def test_create_search_revise_export_delete(self):
        c = self.client.post("/api/conversations", json={"title": "Project notes"})
        self.assertEqual(c.status_code, 201)
        route = "/api/conversations/" + c.json()["id"]
        m = self.client.post(route + "/messages", json={"role": "user", "content": "XML study"})
        self.assertEqual(m.status_code, 201)
        mid = m.json()["messages"][0]["message_id"]
        revived = self.client.post(route + "/messages/" + mid + "/revise", json={"content": "SQLite study"})
        self.assertEqual(revived.status_code, 200)
        self.assertEqual(len(revived.json()["messages"]), 2)
        self.assertEqual(revived.json()["active_history"][0]["content"], "SQLite study")
        for keyword in ["XML", "SQLite", "Project", "X", "missing"]:
            result = self.client.get("/api/search", params={"q": keyword, "mode": "compare"})
            self.assertEqual(result.status_code, 200)
            self.assertTrue(result.json()["consistent"])
            self.assertEqual(len(result.json()["results"]), 0 if keyword == "missing" else 1)
        for mode in ["indexed", "scan"]:
            self.assertIn(mode, self.client.get("/api/search", params={"q": "study", "mode": mode}).json()["timings_ms"])
        self.assertEqual(self.client.patch(route, json={"title": "Renamed"}).json()["title"], "Renamed")
        self.assertTrue(self.client.patch(route + "/pin", json={"pinned": True}).json()["pinned"])
        self.assertIn(b"XML study", self.client.get(route + "/export").content)
        self.assertEqual(self.client.delete(route).status_code, 204)
        self.assertEqual(self.client.get(route).status_code, 404)
        self.assertEqual(self.client.get("/api/conversations").json(), [])

    def test_static_and_validation(self):
        self.assertEqual(self.client.get("/").status_code, 200)
        self.assertEqual(self.client.get("/static/app.js").status_code, 200)
        self.assertEqual(self.client.post("/api/conversations", json={"title": " "}).status_code, 400)
        self.assertEqual(self.client.get("/api/search", params={"q": " "}).status_code, 400)
        self.assertEqual(self.client.get("/api/conversations/not-an-id").status_code, 400)
        self.assertEqual(self.client.get("/api/conversations/" + "a" * 32).status_code, 404)


if __name__ == "__main__":
    unittest.main()
