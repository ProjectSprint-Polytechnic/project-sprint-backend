"""Загрузка и скачивание файлов + форма «Помощь».

Как прикрепить файл к отчёту/задаче/сообщению:
  1) POST /api/files (multipart/form-data, поле file) → {id, name, url}
  2) передать id в поле files при создании: POST /api/reports {taskId, notes, files: [id]}
"""
import mimetypes
import os
import uuid

from flask import current_app, request, send_from_directory

from ..extensions import db
from ..models import Attachment, ChatMember, CompetencyTopic, HelpRequest, Message, Recommendation, Report, Task, User
from ..utils import ApiError, attach_files, auth_required, body, current_user, get_or_404, manages_project, req_str
from . import api_bp

BLOCKED_EXT = {".exe", ".bat", ".cmd", ".sh", ".js", ".msi", ".com", ".scr", ".html", ".htm", ".svg"}
AVATAR_MIME_TYPES = {
    "image/avif", "image/bmp", "image/gif", "image/jpeg", "image/png", "image/vnd.microsoft.icon",
    "image/webp", "image/x-icon",
}
INLINE_MIME_TYPES = AVATAR_MIME_TYPES | {"application/pdf"}


def file_mime(filename: str) -> str:
    return mimetypes.guess_type(filename)[0] or "application/octet-stream"


def _can_read(att: Attachment, user: User) -> bool:
    target_id = att.target_id
    if not att.target_type:
        return att.owner_id == user.id
    if att.target_type == "avatar":
        profile = db.session.get(User, target_id) if target_id is not None else None
        return att.owner_id == user.id or bool(profile and profile.avatar_id == att.id)
    if target_id is None:
        return False
    if att.target_type == "task":
        return db.session.get(Task, target_id) is not None
    if att.target_type == "message":
        message = db.session.get(Message, target_id)
        return bool(message and db.session.scalar(db.select(ChatMember.id).where(
            ChatMember.chat_id == message.chat_id, ChatMember.user_id == user.id,
        )))
    if att.target_type == "report":
        report = db.session.get(Report, target_id)
        return bool(report and (report.author_id == user.id
                                or manages_project(user, report.task and report.task.project_id)))
    if att.target_type == "topic":
        topic = db.session.get(CompetencyTopic, target_id)
        return bool(topic and (topic.user_id == user.id or user.is_leader))
    if att.target_type == "recommendation":
        recommendation = db.session.get(Recommendation, target_id)
        return bool(recommendation and (user.id in (recommendation.author_id, recommendation.recipient_id)
                                        or user.is_leader))
    if att.target_type == "help":
        help_request = db.session.get(HelpRequest, target_id)
        return bool(help_request and (help_request.user_id == user.id or user.is_leader))
    return False


def _upload_name(storage) -> str:
    original = (storage.filename or "file").replace("\\", "/").rsplit("/", 1)[-1][:255] or "file"
    ext = os.path.splitext(original)[1].strip().lower()
    if ext in BLOCKED_EXT:
        raise ApiError(f"Файлы {ext} загружать нельзя", 422, {"file": "Недопустимый тип файла"})
    return original


def _save(storage, original: str, owner_id: int, new_paths: list[str]) -> Attachment:
    stored = uuid.uuid4().hex
    path = os.path.join(current_app.config["UPLOAD_FOLDER"], stored)
    new_paths.append(path)
    storage.save(path)
    mime = file_mime(original)
    att = Attachment(owner_id=owner_id, filename=original, stored_name=stored, mime=mime, size=os.path.getsize(path))
    db.session.add(att)
    return att


@api_bp.post("/files")
@auth_required
def upload():
    """multipart/form-data: поле file (один) или files (несколько). Ответ — объект или список."""
    user = current_user()
    many = request.files.getlist("files")
    one = request.files.get("file")
    if not many and not one:
        raise ApiError("Файл не передан (поле file)", 422, {"file": "Выберите файл"})
    uploads = [(file, _upload_name(file)) for file in (many or [one])]
    new_paths = []
    try:
        saved = [_save(file, name, user.id, new_paths) for file, name in uploads]
        db.session.commit()
    except Exception:
        db.session.rollback()
        for path in new_paths:
            try:
                os.remove(path)
            except FileNotFoundError:
                pass
            except OSError:
                current_app.logger.exception("Could not remove an incomplete upload")
        raise
    result = [a.to_dict() for a in saved]
    return (result if many else result[0]), 201


@api_bp.get("/files/<int:file_id>")
@auth_required
def download(file_id: int):
    """Скачать доступное вложение. ?inline=1 — открыть растровое изображение или PDF."""
    att = get_or_404(Attachment, file_id, "Файл")
    if not _can_read(att, current_user()):
        raise ApiError("Файл не найден", 404)
    mime = file_mime(att.filename)
    inline = request.args.get("inline") == "1" and mime in INLINE_MIME_TYPES
    response = send_from_directory(current_app.config["UPLOAD_FOLDER"], att.stored_name,
                                   mimetype=mime if inline else "application/octet-stream",
                                   as_attachment=not inline, download_name=att.filename)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Cache-Control"] = "private, no-store"
    return response


@api_bp.delete("/files/<int:file_id>")
@auth_required
def delete_file(file_id: int):
    att, user = get_or_404(Attachment, file_id, "Файл"), current_user()
    if not _can_read(att, user):
        raise ApiError("Файл не найден", 404)
    if att.owner_id != user.id and not user.is_leader:
        task = db.session.get(Task, att.target_id) if att.target_type == "task" else None
        if not task or not manages_project(user, task.project_id):
            raise ApiError("Удалить можно только свой файл", 403)
    remove_file(att)
    db.session.commit()
    return "", 204


def remove_file(att: Attachment) -> None:
    try:
        os.remove(os.path.join(current_app.config["UPLOAD_FOLDER"], att.stored_name))
    except FileNotFoundError:
        pass
    db.session.delete(att)


def purge(target_type: str, target_id: int) -> None:
    """Удаляет файлы, привязанные к удаляемой сущности."""
    for att in db.session.scalars(db.select(Attachment).where(
            Attachment.target_type == target_type, Attachment.target_id == target_id)).all():
        remove_file(att)


# ======================================================================= Помощь

@api_bp.post("/help")
@auth_required
def create_help():
    """Окно «Помощь»: {text, files?: [id]} → «Уже решаем вашу проблему!»"""
    data, user = body(), current_user()
    req = HelpRequest(user_id=user.id, text=req_str(data, "text", "Опишите проблему", max_len=10000))
    db.session.add(req)
    db.session.flush()
    attach_files(data.get("files"), user, "help", req.id)
    db.session.commit()
    return req.to_dict(), 201


@api_bp.get("/help")
@auth_required
def list_help():
    """Руководитель видит все обращения, остальные — свои."""
    user = current_user()
    stmt = db.select(HelpRequest).order_by(HelpRequest.id.desc())
    if not user.is_leader:
        stmt = stmt.where(HelpRequest.user_id == user.id)
    return [h.to_dict() for h in db.session.scalars(stmt)]


@api_bp.patch("/help/<int:req_id>")
@auth_required
def update_help(req_id: int):
    user = current_user()
    if not user.is_leader:
        raise ApiError("Доступно только руководителю", 403)
    req, data = get_or_404(HelpRequest, req_id, "Обращение"), body()
    if data.get("status") not in ("new", "in_work", "closed"):
        raise ApiError("status: new, in_work или closed", 422, {"status": "Неверный статус"})
    req.status = data["status"]
    db.session.commit()
    return req.to_dict()
