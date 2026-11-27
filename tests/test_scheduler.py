from datetime import date, timedelta

from pbutler import db, scheduler


def test_plan_anchored_on_due_date(conn, profile):
    scheduler.generate_plan(conn, "u1")
    tasks = db.open_tasks(conn, "u1")
    titles = {t["title"] for t in tasks}
    # at 26w: NT and anomaly-scan windows passed; OGTT / fetal movement / 36w remain
    assert not any("NT" in t for t in titles)
    assert any("糖耐" in t for t in titles)
    due = date.fromisoformat(profile["due_date"])
    ogtt = [t for t in tasks if "糖耐" in t["title"]][0]
    assert ogtt["due_date"] == (due - timedelta(weeks=12)).isoformat()


def test_tick_notifies_due_and_respects_cap(conn, profile):
    scheduler.generate_plan(conn, "u1")
    # force three tasks due tomorrow
    tasks = db.open_tasks(conn, "u1")
    tomorrow = (date.today() + timedelta(days=1)).isoformat()
    for t in tasks[:3]:
        conn.execute("UPDATE task SET due_date=? WHERE id=?", (tomorrow, t["id"]))
    conn.commit()
    notes = scheduler.tick(conn)
    assert len(notes) == 3  # weekly cap
    assert all(n["channel"] == "wechat_subscribe_message" for n in notes)
    # second tick same day: already notified, nothing new
    assert scheduler.tick(conn) == []


def test_urgent_bypasses_cap(conn, profile):
    tomorrow = (date.today() + timedelta(days=1)).isoformat()
    for i in range(3):
        db.add_task(conn, "u1", "custom", f"普通提醒{i}", tomorrow)
    db.add_task(conn, "u1", "urgent_review", "SBP 危急值立即就医", tomorrow, "state")
    notes = scheduler.tick(conn)
    assert len(notes) == 4
    assert any(n["urgent"] for n in notes)
