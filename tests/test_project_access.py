import io

from app.extensions import db
from app.models import Attachment


def test_only_leaders_can_assign_a_single_scoped_curator(client, student, leader, login):
    # The existing team lead can edit the project but cannot appoint a curator.
    team_lead = login("roman")
    url = "/api/projects/3"
    assert client.patch(url, headers=team_lead, json={"curatorId": 2}).status_code == 403
    assert client.patch(url, headers=leader, json={"curatorId": 1}).status_code == 422
    chat = client.post("/api/chats", headers=leader, json={"projectId": 3}).json
    updated = client.patch(url, headers=leader, json={"curatorId": 5, "members": [2]}).json
    assert updated["curatorId"] == 5 and 5 in updated["memberIds"]
    assert client.get(f"/api/chats/{chat['id']}", headers=student).status_code == 200
    assert client.patch("/api/projects/2", headers=leader, json={"curatorId": 5}).status_code == 409
    assert client.get("/api/me", headers=student).json["accountRole"] == "student"
    assert client.patch(url, headers=student, json={"goal": "Новая цель"}).status_code == 200
    assert client.patch(url, headers=student, json={"curatorId": 3}).status_code == 403
    assert client.patch(url, headers=student, json={"leader": 5}).status_code == 403
    assert client.post("/api/projects", headers=student, json={"title": "Проект"}).status_code == 403
    assert client.patch("/api/users/5/role", headers=student, json={"role": "leader"}).status_code == 403
    assert client.delete("/api/projects/2", headers=student).status_code == 403
    assert client.patch(url, headers=leader, json={"curatorId": None}).status_code == 200
    assert client.delete(url, headers=student).status_code == 403
    assert client.patch(url, headers=student, json={"title": "Изменение"}).status_code == 403


def test_curator_manages_only_scoped_tasks_columns_and_reports(client, leader, login):
    curator = login("elizaveta")
    def create(project_id):
        return client.post("/api/tasks", headers=leader, json={
            "title": "Сверить список", "column": "plans", "projectId": project_id,
        }).json["id"]

    task, other, shared = create(1), create(2), create(None)
    for task_id in (other, shared):
        assert client.delete(f"/api/tasks/{task_id}", headers=curator).status_code == 403
        assert client.patch(f"/api/tasks/{task_id}", headers=curator, json={"projectId": 1}).status_code == 403
    assert client.patch(f"/api/tasks/{task}", headers=curator, json={"projectId": 2}).status_code == 403
    assert client.patch(f"/api/tasks/{task}", headers=curator, json={"assignee": 5}).status_code == 200
    for project_id in (None, 2):
        assert client.post("/api/columns", headers=curator, json={
            "title": "Чужой раздел", "projectId": project_id}).status_code == 403
    column = client.post("/api/columns", headers=curator, json={"title": "Проверка", "projectId": 1}).json
    assert column["projectId"] == 1
    section = f"/api/columns/{column['id']}"
    assert client.patch(f"/api/tasks/{other}", headers=leader, json={"column": column["id"]}).status_code == 422
    assert client.patch(f"/api/tasks/{task}", headers=curator, json={"column": column["id"]}).status_code == 200
    assert client.delete(section, headers=curator).status_code == 422
    assert client.delete(section + f"?moveTo={column['id']}", headers=curator).status_code == 422
    assert client.delete(section + "?moveTo=3", headers=curator).status_code == 204
    assert client.get(f"/api/tasks/{task}", headers=curator).json["progress"] == 100
    assert client.delete("/api/columns/1", headers=leader).status_code == 422

    report = client.post("/api/reports", headers=leader, json={"taskId": task}).json
    assert report in client.get("/api/reports?all=1", headers=curator).json
    assert client.get(f"/api/reports/{report['id']}", headers=curator).status_code == 200
    assert client.delete(f"/api/tasks/{task}", headers=curator).status_code == 204
    assert client.get(f"/api/reports/{report['id']}", headers=curator).status_code == 403
    assert client.get(f"/api/reports/{report['id']}", headers=leader).json["taskId"] is None
    assert client.delete("/api/projects/1", headers=curator).status_code == 204
    assert client.get("/api/tasks/2", headers=leader).json["projectId"] is None
    assert client.get("/api/chats/1", headers=leader).json["projectId"] is None


def test_moderation_checks_membership_and_removes_message_and_files(client, app, leader, student, login):
    curator = login("elizaveta")
    path = "/api/chats/1/messages"
    file = client.post("/api/files", headers=student, data={"file": (io.BytesIO(b"data"), "screen.png")}).json
    message = client.post(path, headers=student, json={"text": "К удалению", "files": [file["id"]]}).json
    url = f"{path}/{message['id']}"
    results = client.get(path, headers=curator, query_string={"q": "К УДАЛЕНИЮ"}).json
    assert [item["id"] for item in results] == [message["id"]]
    assert client.delete(url, headers=login("andrey")).status_code == 403
    assert client.delete(url.replace("/chats/1/", "/chats/2/"), headers=leader).status_code == 404
    assert client.get("/api/chats/1", headers=curator).json["unread"] == 1
    assert client.delete(url, headers=curator).status_code == 204
    chat = client.get("/api/chats/1", headers=curator).json
    assert chat["unread"] == 0 and chat["last"] != message["text"] and chat["deletionVersion"] == 1
    assert client.get(path + "?q=удалению", headers=student).json == []
    assert client.delete(url, headers=student).status_code == 404
    with app.app_context():
        assert db.session.get(Attachment, file["id"]) is None

    group = client.post("/api/chats", headers=leader, json={"isGroup": True, "members": [4, 5]}).json
    path = f"/api/chats/{group['id']}/messages"
    msg = client.post(path, headers=student, json={"text": "Новое"}).json
    url = f"{path}/{msg['id']}"
    assert client.delete(url, headers=login("mark")).status_code == 404
    assert client.delete(url, headers=curator).status_code == 403
    assert client.delete(url, headers=leader).status_code == 204
    direct = client.post("/api/chats", headers=student, json={"person": 1}).json
    path = f"/api/chats/{direct['id']}/messages"
    msg = client.post(path, headers=student, json={"text": "Для руководителя"}).json
    url = f"{path}/{msg['id']}"
    assert client.delete(url, headers=leader).status_code == 403
    assert client.delete(url, headers=student).status_code == 204
