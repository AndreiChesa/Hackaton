from datetime import date

from app.config import settings
from app.quests import CATALOG, INTERESTS, build_pool, compute_milestone, compute_streak

KEY = {"X-API-Key": "test-key"}
ALEX = {**KEY, "X-User-Id": "alex"}
DAY = date(2026, 12, 12)
GYM = {"type": "gym", "name": "Sala", "lat": 44.4268, "lon": 26.1025, "radius_m": 100}
PARK = {"type": "park", "name": "Parcul", "lat": 44.43, "lon": 26.10, "radius_m": 150}
MANY = ["gym", "running", "reading", "coding", "instrument"]


def onboard(client, interests, locations=(), milestone=15):
    body = {"interest_ids": interests, "key_locations": list(locations), "milestone_days": milestone}
    r = client.put("/api/me/onboarding", headers=ALEX, json=body)
    assert r.status_code == 200, r.text
    return r.json()


# --- generator -------------------------------------------------------------------------

def test_pool_and_offer_sizes_come_from_config(monkeypatch):
    pool = build_pool("alex", DAY, MANY, [GYM, PARK])
    assert len(pool) == settings.daily_pool_size
    monkeypatch.setattr(settings, "daily_pool_size", 5)
    assert len(build_pool("alex", DAY, MANY, [GYM, PARK])) == 5


def test_offer_has_exactly_one_comfort_zone_task_with_bonus():
    for day in (date(2026, 12, d) for d in range(1, 29)):
        offer = build_pool("alex", day, MANY, [GYM, PARK])[: settings.offered_task_count]
        comfort = [m for m in offer if m["type"] == "comfort_zone"]
        assert len(offer) == settings.offered_task_count
        assert len(comfort) == 1
        assert comfort[0]["points"] == settings.base_task_points + settings.comfort_zone_bonus_points


def test_generator_is_deterministic_per_user_and_day():
    def strip(pool):
        return [{k: v for k, v in m.items() if k != "created_at"} for m in pool]

    assert strip(build_pool("alex", DAY, MANY, [GYM])) == strip(build_pool("alex", DAY, MANY, [GYM]))


def test_physical_tasks_need_a_matching_key_location():
    pool = build_pool("alex", DAY, ["gym", "running"], [GYM])  # no park
    assert all(m["verification"] == "self_report" or m["location_name"] == "Sala" for m in pool)


def test_catalog_is_consistent():
    for t in CATALOG["tasks"]:
        assert t["interest"] is None or t["interest"] in INTERESTS
        if t["verification"] == "gps":  # a physical task needs a place type to send the user to
            assert t["interest"] and INTERESTS[t["interest"]]["location_type"]
    assert any(t["interest"] is None and t["comfort_zone"] for t in CATALOG["tasks"])


# --- streak and milestone --------------------------------------------------------------

def test_missed_day_pauses_streak_without_breaking_it():
    mon, tue, thu, fri = (date(2026, 12, d) for d in (7, 8, 10, 11))
    paused = compute_streak([mon, tue], today=thu)  # Wednesday missed
    assert (paused.current_days, paused.paused) == (2, True)
    resumed = compute_streak([mon, tue, thu], today=fri)
    assert (resumed.current_days, resumed.paused) == (3, False)


def test_milestone_counts_active_days_since_start_and_is_reached():
    user = {"milestone_days": 15, "milestone_started_on": "2026-12-01"}
    days = [date(2026, 11, 30)] + [date(2026, 12, d) for d in range(1, 16)]  # 30 Nov is before start
    m = compute_milestone(user, days)
    assert (m.completed_days, m.reached) == (15, True)
    assert compute_milestone(user, days[:10]).reached is False


# --- API -------------------------------------------------------------------------------

def test_demo_users_and_unknown_user(client):
    users = client.get("/api/users", headers=KEY).json()["users"]
    assert [u["id"] for u in users] == ["alex", "mama", "radu"]
    r = client.get("/api/me", headers={**KEY, "X-User-Id": "nobody"})
    assert r.status_code == 400 and r.json()["detail"]["code"] == "unknown_user"


def test_onboarding_rejects_unknown_choices(client):
    body = {"interest_ids": ["gym"], "key_locations": [], "milestone_days": 20}
    r = client.put("/api/me/onboarding", headers=ALEX, json=body)
    assert r.status_code == 400 and r.json()["detail"]["code"] == "invalid_choice"


def test_quests_need_onboarding_first(client):
    r = client.get("/api/quests/today", headers=ALEX)
    assert r.status_code == 409 and r.json()["detail"]["code"] == "not_onboarded"


def test_select_and_complete_updates_points_streak_and_milestone(client):
    onboard(client, ["coding", "instrument"])
    quests = client.get("/api/quests/today", headers=ALEX).json()
    assert quests == client.get("/api/quests/today", headers=ALEX).json()  # refetch is stable
    mission = quests["missions"][0]

    r = client.post(f"/api/missions/{mission['id']}/complete", headers=ALEX)
    assert r.json()["detail"]["code"] == "mission_not_active"  # not selected yet

    client.post("/api/quests/today/select", headers=ALEX, json={"mission_id": mission["id"]})
    done = client.post(f"/api/missions/{mission['id']}/complete", headers=ALEX).json()
    assert done["status"] == "completed" and done["points_awarded"] == mission["points"]
    assert done["streak"]["current_days"] == 1
    assert done["milestone"]["completed_days"] == 1

    me = client.get("/api/me", headers=ALEX).json()
    assert me["points"] == mission["points"] and me["onboarded"]


def test_daily_cap_rejects_extra_personal_completion(client, monkeypatch):
    monkeypatch.setattr(settings, "max_tasks_per_day", 1)
    onboard(client, ["coding", "instrument"])
    first, second = client.get("/api/quests/today", headers=ALEX).json()["missions"][:2]
    for m in (first, second):
        client.post("/api/quests/today/select", headers=ALEX, json={"mission_id": m["id"]})
    assert client.post(f"/api/missions/{first['id']}/complete", headers=ALEX).json()["status"] == "completed"
    r = client.post(f"/api/missions/{second['id']}/complete", headers=ALEX).json()
    assert r["status"] == "rejected" and r["reason"]["code"] == "daily_limit_reached"


def test_physical_task_is_refused_by_complete(client):
    onboard(client, ["gym", "running", "reading"], [GYM, PARK])
    missions = client.get("/api/missions", headers=ALEX).json()["missions"]
    physical = next(m for m in missions if m["verification"] == "gps")
    client.post("/api/quests/today/select", headers=ALEX, json={"mission_id": physical["id"]})
    r = client.post(f"/api/missions/{physical['id']}/complete", headers=ALEX)
    assert r.status_code == 409 and r.json()["detail"]["code"] == "gps_required"
