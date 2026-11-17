def test_chat_history_and_forward_pages_preserve_all_messages(client, student, login):
    created = client.post("/api/chats", headers=student, json={"person": 9})
    assert created.status_code == 201
    chat_id = created.json["id"]
    messages_path = f"/api/chats/{chat_id}/messages"
    recipient = login("dmitry")

    def page(headers, **query):
        response = client.get(messages_path, headers=headers, query_string={"limit": 2, **query})
        assert response.status_code == 200
        return [message["id"] for message in response.json]

    def unread():
        response = client.get(f"/api/chats/{chat_id}", headers=recipient)
        assert response.status_code == 200
        return response.json["unread"]

    assert page(recipient) == []
    sent = []
    for number in range(5):
        response = client.post(messages_path, headers=student, json={"text": f"Сообщение {number}"})
        assert response.status_code == 201
        sent.append(response.json["id"])
    assert unread() == 5

    assert page(recipient, after=0) == sent[:2]
    assert unread() == 3
    assert page(recipient, after=sent[1]) == sent[2:4]
    assert page(recipient, after=sent[3]) == sent[4:]
    assert page(recipient, after=sent[4]) == []
    assert unread() == 0

    assert page(recipient) == sent[3:]
    assert page(recipient, before=sent[3]) == sent[1:3]
    assert page(recipient, before=sent[1]) == sent[:1]
    assert unread() == 0
