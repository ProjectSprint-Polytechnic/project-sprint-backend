from datetime import datetime, time, timedelta

from app.extensions import db
from app.models import APP_TZ, Task, WorkLog
from app.seed import DEMO_END


def test_stats_stop_at_local_today_across_periods(app, client, leader, monkeypatch):
    now = DEMO_END - timedelta(days=10)
    monkeypatch.setattr("app.api.stats.today", lambda: now)
    monkeypatch.setattr("app.api.tasks.today", lambda: now)

    def stats():
        return [client.get("/api/stats?period=" + period, headers=leader).json for period in ("week", "month", "all")]

    before = stats()
    assert all(s["asOf"] == now.isoformat() and s["activityLabels"][-1] == "20.12" for s in before)
    tomorrow = now + timedelta(days=1)
    with app.app_context():
        db.session.add(WorkLog(day=tomorrow, user_id=1, hours=23))
        db.session.add(Task(title="Завтра", column_id=1, created_at=datetime.combine(tomorrow, time.min, tzinfo=APP_TZ)))
        db.session.commit()
    assert stats() == before
    assert all(row["date"] <= now.isoformat() for row in client.get("/api/worklogs", headers=leader).json)
    monkeypatch.setattr("app.api.stats.today", lambda: tomorrow)
    assert stats()[-1]["hours"] >= before[-1]["hours"] + 23


def test_demo_includes_december_30_and_does_not_cap_real_activity(app, client, leader, monkeypatch):
    with app.app_context():
        assert db.session.scalar(db.select(db.func.max(WorkLog.day))) == DEMO_END
    monkeypatch.setattr("app.api.stats.today", lambda: DEMO_END)
    week = client.get("/api/stats?period=week", headers=leader).json
    assert week["activity"][-1] > 0 and week["workHours"][-1]["date"] == "2026-12-30"
    after = DEMO_END + timedelta(days=1)
    monkeypatch.setattr("app.api.stats.today", lambda: after)
    assert client.post("/api/worklogs", headers=leader, json={"date": after.isoformat(), "hours": 3}).status_code == 201
    assert client.get("/api/stats?period=week", headers=leader).json["activity"][-1] == 3


def test_extension_only_touches_the_original_demo_and_runs_once(app, client):
    from app.models import Project
    from app.seed import extend_demo_hours

    with app.app_context():
        cutoff = DEMO_END - timedelta(days=4)
        db.session.execute(db.delete(WorkLog).where(WorkLog.day > cutoff))
        project = db.session.get(Project, 1)
        project.title = "ProjectSprint"
        db.session.commit()
        assert extend_demo_hours() == 0
        project.goal = "Создание приложения для управления студенческими проектами. Канбан-доска проекта"
        db.session.commit()
        assert extend_demo_hours() == 4
        count = db.session.scalar(db.select(db.func.count(WorkLog.id)))
        assert extend_demo_hours() == 0
        assert db.session.scalar(db.select(db.func.count(WorkLog.id))) == count
        assert db.session.scalar(db.select(db.func.max(WorkLog.day))) == DEMO_END
