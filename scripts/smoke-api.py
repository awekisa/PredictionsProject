"""Exercise a disposable PredictionsAPI instance; never point this at real data."""

import json
import sys
import time
from datetime import datetime, timedelta, timezone
from urllib.error import HTTPError, URLError
from urllib.request import ProxyHandler, build_opener, Request

base = f"http://127.0.0.1:{int(sys.argv[1])}/api"
http = build_opener(ProxyHandler({}))


def request(method, path, *, data=None, token=None, expected=200):
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    body = json.dumps(data).encode() if data is not None else None
    try:
        with http.open(Request(base + path, body, headers, method=method), timeout=5) as response:
            status, payload = response.status, response.read()
    except HTTPError as error:
        status, payload = error.code, b""
    if status != expected:
        raise RuntimeError(f"{method} {path}: expected HTTP {expected}, got {status}")
    return json.loads(payload) if payload else None


for attempt in range(60):
    try:
        request("GET", "/health")
        break
    except (URLError, TimeoutError, RuntimeError):
        if attempt == 59:
            raise
        time.sleep(2)

request("GET", "/standings/global", expected=401)
credentials = {"email": "player@smoke.invalid", "password": "SyntheticPlayerPass123!"}
request("POST", "/auth/register", data={**credentials, "displayName": "Smoke Player"})
request("POST", "/auth/login", data={**credentials, "password": "IncorrectPassword123!"}, expected=401)
player = request("POST", "/auth/login", data=credentials)["token"]
admin = request("POST", "/auth/login", data={
    "email": "admin@smoke.invalid", "password": "SyntheticAdminPass123!",
})["token"]

tournament = {"name": "Synthetic runtime smoke"}
request("POST", "/admin/tournaments", data=tournament, token=player, expected=403)
tournament_id = request("POST", "/admin/tournaments", data=tournament, token=admin, expected=201)["id"]
games = f"/admin/tournaments/{tournament_id}/games"
now = datetime.now(timezone.utc)
for number in range(5):
    fixture = {
        "homeTeam": f"Home {number}", "awayTeam": f"Away {number}",
        "startTime": (now + timedelta(days=1)).isoformat(),
    }
    game_id = request("POST", games, data=fixture, token=admin, expected=201)["id"]
    request("POST", f"/games/{game_id}/predictions", data={"homeGoals": 1, "awayGoals": 0}, token=player)
    fixture["startTime"] = (now - timedelta(days=1)).isoformat()
    request("PUT", f"{games}/{game_id}", data=fixture, token=admin)
    request("PUT", f"/admin/games/{game_id}/result", data={"homeGoals": 2, "awayGoals": 1}, token=admin)

standings = f"/tournaments/{tournament_id}/standings"
row, = request("GET", standings, token=player)
assert (row["userDisplayName"], row["points"], row["bonusPoints"], row["correctOutcomes"]) == (
    "Smoke Player", 7, 2, 5,
), row
request("PUT", f"/admin/games/{game_id}/result", data={"homeGoals": 0, "awayGoals": 1}, token=admin)
row, = request("GET", standings, token=player)
assert (row["userDisplayName"], row["points"], row["bonusPoints"], row["correctOutcomes"]) == (
    "Smoke Player", 4, 0, 4,
), row
print("Health, sign-in, user/admin authorization and score correction passed.")
