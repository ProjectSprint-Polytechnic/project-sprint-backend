"""Проекты. Экран #/projects: доска проектов, «Подробнее», добавление и редактирование."""
from flask import request

from ..extensions import db
from ..models import Chat, ChatMember, Project, ProjectStage, User
from ..utils import (
    ApiError, auth_required, body, current_user, get_or_404, leader_required, manages_project, opt_str,
    parse_date, parse_int, parse_user_id, req_str, search_term, str_list,
)
from . import api_bp


def _apply(project: Project, data: dict) -> None:
    if "curatorId" in data:
        if not current_user().is_leader:
            raise ApiError("Назначить или снять куратора может только руководитель", 403)
        uid = parse_user_id(data["curatorId"], "curatorId")
        if uid is not None:
            # Lock the assignee so two simultaneous assignments get a useful conflict response.
            curator = db.session.scalar(db.select(User).where(User.id == uid).with_for_update())
            if curator.is_leader:
                raise ApiError("У руководителя уже есть доступ ко всем проектам", 422)
            other = db.session.scalar(db.select(Project.id).where(Project.curator_id == uid, Project.id != project.id))
            if other is not None:
                raise ApiError("Этот участник уже курирует другой проект", 409)
        project.curator_id = uid
    if "title" in data:
        project.title = req_str(data, "title", "Название проекта")
    for key in ("goal", "relevance", "problem", "result"):
        if key in data:
            setattr(project, key, opt_str(data, key, ""))
    if "tasks" in data:
        project.tasks = str_list(data["tasks"], "tasks")
    if "leader" in data:
        leader_id = parse_user_id(data["leader"], "leader")
        if leader_id != project.leader_id and not current_user().is_leader:
            raise ApiError("Сменить тимлида может только руководитель", 403)
        project.leader_id = leader_id
    if "start" in data:
        project.start = parse_date(data["start"], "start")
    if "end" in data:
        project.end = parse_date(data["end"], "end")
    if project.start and project.end and project.end < project.start:
        raise ApiError("Дата окончания раньше даты начала", 422, {"end": "Раньше даты начала"})
    if "progress" in data:
        project.progress = parse_int(data["progress"], "progress", 0, 100)
    if "status" in data:
        if data["status"] not in ("progress", "done"):
            raise ApiError("status: progress или done", 422, {"status": "Неверный статус"})
        project.status = data["status"]
        if project.status == "done":
            project.progress = 100
    if "members" in data:
        ids = data["members"]
        if not isinstance(ids, list):
            raise ApiError("members — список id пользователей", 422, {"members": "Ожидается список"})
        users = db.session.scalars(db.select(User).where(User.id.in_([parse_int(i, "members") for i in ids]))).all()
        if len(users) != len(set(ids)):
            raise ApiError("Не все участники найдены", 422, {"members": "Неизвестный пользователь"})
        project.members = list(users)
    for uid in (project.leader_id, project.curator_id):
        if uid and all(u.id != uid for u in project.members):
            project.members.append(db.session.get(User, uid))
    if "curatorId" in data and project.curator_id:
        for chat in db.session.scalars(db.select(Chat).where(Chat.project_id == project.id)):
            if not any(member.user_id == project.curator_id for member in chat.members):
                chat.members.append(ChatMember(user_id=project.curator_id))
    if "stages" in data:
        stages = data["stages"]
        if not isinstance(stages, list):
            raise ApiError("stages — список {name, percent}", 422)
        project.stages = [
            ProjectStage(name=req_str(s, "name", "Этап"), percent=parse_int(s.get("percent", 0), "percent", 0, 100),
                         position=i)
            for i, s in enumerate(stages) if isinstance(s, dict)
        ]


@api_bp.get("/projects")
@auth_required
def list_projects():
    """?status=progress|done, ?q=, ?mine=1 (где я участник). Список — краткий формат, детали в GET /projects/<id>."""
    stmt = db.select(Project).order_by(Project.created_at.desc(), Project.id.desc())
    if request.args.get("status") in ("progress", "done"):
        stmt = stmt.where(Project.status == request.args["status"])
    projects = db.session.scalars(stmt).all()
    if request.args.get("mine") == "1":
        uid = current_user().id
        projects = [p for p in projects if any(u.id == uid for u in p.members)]
    q = search_term()
    if q:
        projects = [p for p in projects if q in f"{p.title} {p.goal}".lower()]
    full = request.args.get("full") == "1"
    return [p.to_dict(full=full) for p in projects]


@api_bp.get("/projects/<int:project_id>")
@auth_required
def get_project(project_id: int):
    return get_or_404(Project, project_id, "Проект").to_dict()


@api_bp.post("/projects")
@leader_required
def create_project():
    """{title, goal?, relevance?, problem?, tasks?: [str], result?, members?: [id], leader?, start?, end?, stages?}"""
    data = body()
    project = Project(title="", status="progress", progress=0, tasks=[], leader_id=current_user().id, members=[])
    db.session.add(project)
    _apply(project, {"title": data.get("title"), **data})
    db.session.commit()
    return project.to_dict(), 201


@api_bp.patch("/projects/<int:project_id>")
@auth_required
def update_project(project_id: int):
    project, user = get_or_404(Project, project_id, "Проект"), current_user()
    if not (manages_project(user, project.id) or project.leader_id == user.id):
        raise ApiError("Редактировать проект могут руководитель, куратор и тимлид", 403)
    _apply(project, body())
    db.session.commit()
    return project.to_dict()


@api_bp.delete("/projects/<int:project_id>")
@auth_required
def delete_project(project_id: int):
    project = get_or_404(Project, project_id, "Проект")
    if not manages_project(current_user(), project.id):
        raise ApiError("Удалить проект может руководитель или куратор", 403)
    db.session.delete(project)
    db.session.commit()
    return "", 204
