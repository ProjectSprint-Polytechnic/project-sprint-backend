def test_reports_follow_the_done_column_after_reopening_a_task(client, student):
    task = client.post(
        "/api/tasks", headers=student, json={"title": "Подготовить отчёт", "column": "progress", "progress": 100}
    ).json
    task_url = f"/api/tasks/{task['id']}"
    payload = {"taskId": task["id"], "notes": "Работа выполнена"}

    assert client.post("/api/reports", headers=student, json=payload).status_code == 422

    assert client.patch(task_url, headers=student, json={"column": "done"}).status_code == 200
    created = client.post("/api/reports", headers=student, json=payload)
    assert created.status_code == 201

    reopened = client.patch(task_url, headers=student, json={"column": "progress"})
    assert reopened.json["progress"] == 100
    assert reopened.json["completedAt"] is None
    assert client.post("/api/reports", headers=student, json=payload).status_code == 422
    assert client.get(f"/api/reports/{created.json['id']}", headers=student).status_code == 200
