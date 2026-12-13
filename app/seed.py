"""Демонстрационные данные ProjectSprint Mobile.

    flask seed          # заполнить пустую базу
    flask seed --reset  # очистить все таблицы и заполнить заново

Пароль у всех тестовых пользователей: politech123 (вход под руководителем: ivan / politech123).
"""
import random
from datetime import date, datetime, time, timedelta

import click

from .extensions import db
from .models import (
    APP_TZ, BoardColumn, Chat, ChatMember, CompetencyTopic, Message, Project, ProjectStage, Recommendation, Report,
    Task, TaskComment, Technology, User, WorkLog, today,
)

PASSWORD = "politech123"

PEOPLE = [
    # login, имя, отдел, роль в команде, группа, роль доступа
    ("ivan", "Иван Иванов", "Аналитика", "Тим-лидер", "930-250", "leader"),
    ("roman", "Роман Волков", "Бэкенд", "", "930-251", "student"),
    ("andrey", "Андрей Лебедев", "Дизайн", "", "930-250", "student"),
    ("elizaveta", "Елизавета Мельникова", "Аналитика", "", "930-252", "student"),
    ("alisa", "Алиса Устинова", "Фронтенд", "", "930-250", "student"),
    ("mark", "Марк Фёдорович", "Преподаватель", "", "", "leader"),
    ("artemiy", "Артемий Александрович", "Преподаватель", "", "", "leader"),
    ("olga", "Ольга Смирнова", "СММ", "", "930-251", "student"),
    ("dmitry", "Дмитрий Козлов", "Девопс", "", "930-253", "student"),
]

TECHS = [("python", "Python"), ("html", "HTML"), ("css", "CSS"), ("js", "JavaScript"), ("java", "Java"),
         ("php", "PHP"), ("csharp", "C#"), ("figma", "Дизайн"), ("excel", "Excel"), ("word", "Word")]

DEMO_END = date(2026, 12, 30)
PROJECT_TEXT = ("Помочь студенческой команде довести проект до защиты. На доске видны сроки и ответственные, "
                "а в карточках задач хранятся обсуждения и отчёты.")
STAGES = [("Сценарии и макеты", 100), ("Доска и дедлайны", 100), ("Чаты и вложения", 90),
          ("Права куратора", 65), ("Статистика команды", 60), ("Проверка на телефонах", 35),
          ("Подготовка к защите", 20)]

# Раздел, задача, прогресс, исполнитель, срок в днях от сегодня, описание, тег.
TASKS = [
    ("progress", "Проверить доску на телефоне", 75, "alisa", 2,
     "Проверить перенос карточек и длинные названия на экранах шириной от 320 пикселей.", "Дизайн"),
    ("progress", "Настроить права куратора", 65, "roman", 3,
     "Проверить, что куратор управляет задачами своей команды и не может менять чужие проекты.", "Python"),
    ("progress", "Сверить часы на графике", 60, "elizaveta", 1,
     "Сравнить сумму за неделю с журналом команды. Проверить смену даты в полночь.", "Статистика"),
    ("plans", "Провести репетицию защиты", 0, "ivan", 7,
     "Показать путь от создания проекта до готового отчёта. Уложиться в пять минут.", "Отчёты"),
    ("done", "Подключить доску к API", 100, "roman", -6,
     "Сохранять исполнителя, сроки и прогресс при переносе задачи между разделами.", "Программирование"),
    ("done", "Добавить загрузку отчётов", 100, "alisa", -4,
     "Прикрепить PDF к выполненной задаче и проверить скачивание после повторного входа.", "Отчёты"),
    ("done", "Составить паспорт проекта", 100, "ivan", -36,
     "Описать проблему, аудиторию и результат, который команда покажет на защите.", "Анализ"),
    ("done", "Распределить роли", 100, "elizaveta", -34,
     "Согласовать ответственных за макеты, клиент, API и сборку приложения.", "Анализ"),
    ("done", "Согласовать макеты чата", 100, "andrey", -24,
     "Показать длинные сообщения, вложения и поиск в светлой и тёмной темах.", "Дизайн"),
    ("done", "Собрать стенд в Docker", 100, "dmitry", -20,
     "Запустить интерфейс, API и PostgreSQL одной командой и проверить сохранение данных.", "Программирование"),
    ("done", "Подключить поиск по переписке", 100, "roman", -10,
     "Искать сообщения в истории выбранного чата, включая предыдущие страницы.", "Python"),
    ("done", "Подготовить сценарий показа", 100, "olga", -2,
     "Описать, что показывают студент и руководитель на каждом шаге демонстрации.", "Отчёты"),
]


def _demo_hours(users, tasks, start: date) -> None:
    weights = {"ivan": 0.65, "roman": 0.8, "andrey": 0.5, "elizaveta": 0.45, "alisa": 0.75,
               "olga": 0.25, "dmitry": 0.35}
    for offset in range((DEMO_END - start).days + 1):
        day = start + timedelta(days=offset)
        rnd = random.Random(day.toordinal())
        workers = [w for w, weight in weights.items() if rnd.random() < weight * (0.6 if day.weekday() >= 5 else 1)]
        for login in workers or [rnd.choice(list(weights))]:
            uid = users[login].id
            active = [t for t in tasks if t.assignee_id == uid and t.start <= day <= t.end]
            db.session.add(WorkLog(user_id=uid, task_id=rnd.choice(active).id if active else None, day=day,
                                   hours=rnd.randint(2, 9) / 2, comment="Демо ProjectSprint"))


def _at(days_ago: int, hh: int, mm: int) -> datetime:
    return datetime.combine(today() - timedelta(days=days_ago), time(hh, mm), tzinfo=APP_TZ)


def seed_all() -> None:
    now = today()

    # --- справочники
    for tid, name in TECHS:
        db.session.add(Technology(id=tid, name=name))
    cols = {
        "progress": BoardColumn(key="progress", title="В процессе", color="#e63246", position=0),
        "plans": BoardColumn(key="plans", title="В планах", color="#b04bfe", position=1),
        "done": BoardColumn(key="done", title="Готовые", color="#4646f4", position=2, is_done=True),
    }
    db.session.add_all(cols.values())

    # --- пользователи
    users: dict[str, User] = {}
    for login, name, dept, team_role, group, role in PEOPLE:
        u = User(login=login, email=f"{login}@politech.test", name=name, full_name=name, department=dept,
                 team_role=team_role, group=group, role=role,
                 position="Преподаватель" if dept == "Преподаватель" else "Участник")
        u.set_password(PASSWORD)
        users[login] = u
        db.session.add(u)
    ivan = users["ivan"]
    ivan.full_name, ivan.email, ivan.phone = "Иван Иванов Иванович", "vania@mail.com", "+7 975 057 55 66"
    ivan.telegram, ivan.vk, ivan.sex = "@ivan_super", "Иван Иванов", "Мужской"
    ivan.birth = datetime(2007, 1, 1).date()
    ivan.faculty, ivan.course = "Транспортный факультет", 1
    ivan.direction = "01.03.02 Прикладная математика и информатика"
    db.session.flush()

    # --- проекты
    def project(title, leader, days_left, progress, status, members, start_ago, **kw):
        p = Project(title=title, leader_id=users[leader].id, progress=progress, status=status,
                    start=now - timedelta(days=start_ago), created_at=_at(start_ago, 9, 0),
                    end=now + timedelta(days=days_left) if status == "progress" else now - timedelta(days=140),
                    goal=PROJECT_TEXT, members=[users[m] for m in members], tasks=[], **kw)
        db.session.add(p)
        return p

    everyone = [p[0] for p in PEOPLE]
    students = [p[0] for p in PEOPLE if p[5] == "student" or p[0] == "ivan"]
    p1 = project("ProjectSprint Mobile", "ivan", 8, 67, "progress", everyone, 105,
                 curator_id=users["elizaveta"].id,
                 relevance="К защите команде нужно собрать работы всех участников и показать вклад каждого.",
                 problem="Задачи теряются в переписке, а сроки и отчёты приходится сверять вручную.",
                 result="Мобильная доска задач с чатом, дедлайнами и отчётами по работе команды.")
    p1.stages = [ProjectStage(name=n, percent=v, position=i) for i, (n, v) in enumerate(STAGES)]
    p2 = project("Календарь защит", "olga", 12, 62, "progress", ["elizaveta", "ivan", "roman", "olga"], 125)
    p2.goal = "Собрать расписание защит и предупредить команды о переносах."
    campus = project("Умный кампус", "roman", 12, 64, "progress", ["roman", "dmitry", "alisa"], 120)
    campus.goal = "Помочь студентам найти свободную аудиторию между парами."
    pilot = project("Прототип доски", "ivan", 0, 100, "done", students, 200)
    pilot.goal = "Проверить на прототипе, удобно ли студентам распределять задачи с телефона."
    transport = project("Транспорт 2.0", "andrey", 0, 100, "done", ["andrey", "alisa", "olga"], 180)
    transport.goal = "Показать ближайшие остановки и маршруты до кампуса."
    db.session.flush()

    tasks = []
    for i, (col, title, progress, who, end_in, description, tag) in enumerate(TASKS):
        end = now + timedelta(days=end_in)
        duration = {"progress": 10, "plans": 3, "done": 4}[col]
        if col == "done" and end_in >= -4:
            duration = 2
        start = end - timedelta(days=duration)
        t = Task(column=cols[col], title=title, description=description, notes=description, progress=progress,
                 assignee_id=users[who].id, author_id=ivan.id, project_id=p1.id, start=start,
                 end=end, tags=[tag], position=i, created_at=_at(max(1, (now - start).days), 10, 0))
        if col == "done":
            t.completed_at = datetime.combine(end, time(18, 0), tzinfo=APP_TZ)
        tasks.append(t)
        db.session.add(t)
    db.session.flush()

    for days_ago, who, text in [(6, "andrey", "Проверь, как переносится заголовок в две строки."),
                                (5, "alisa", "На узком экране кнопка закрывала счётчик. Поправила отступы."),
                                (3, "ivan", "Как перенести задачу без перетаскивания?"),
                                (1, "alisa", "Открой меню карточки и выбери нужный раздел.")]:
        db.session.add(TaskComment(task_id=tasks[0].id, author_id=users[who].id, text=text,
                                   created_at=_at(days_ago, 12, 0)))

    _demo_hours(users, tasks, min(now, DEMO_END) - timedelta(days=139))

    # --- компетенции
    def topics(login, tech, items):
        for title, status, notes in items:
            db.session.add(CompetencyTopic(user_id=users[login].id, tech_id=tech, title=title, status=status,
                                           notes=notes))

    topics("ivan", "python", [
        ("Введение в Python", "done", "Введение в язык Python предполагает последовательное освоение базовых "
                                      "конструкций. Переменная служит именованной областью для хранения данных "
                                      "определённого типа. Оператор присваивания фиксирует значение в памяти."),
        ("Числа и операторы", "done", "Арифметика, целые и вещественные числа, приоритет операций."),
        ("Строки и списки", "done", ""), ("Функции", "done", ""), ("Классы и объекты", "done", ""),
        ("Модули и пакеты", "done", ""), ("Исключения", "done", ""),
        ("Работа с API", "progress", "HTTP-запросы, библиотека requests, разбор JSON."),
    ])
    topics("ivan", "html", [("Семантическая вёрстка", "done", ""), ("Формы и валидация", "progress", "")])

    def generated(login, tech, percent, n=8):
        done = round(percent / 100 * n)
        topics(login, tech, [(f"Тема {i + 1}", "done" if i < done else "progress", "") for i in range(n)])

    for login, tech, pct in [("alisa", "python", 100), ("alisa", "js", 75), ("elizaveta", "python", 100),
                             ("elizaveta", "html", 50), ("roman", "python", 88), ("roman", "html", 50),
                             ("andrey", "figma", 88), ("andrey", "css", 63), ("dmitry", "python", 63),
                             ("dmitry", "js", 38), ("olga", "word", 75)]:
        generated(login, tech, pct)

    for days_ago, who, text, label, read in [
        (1, "mark", "Прочитай данную статью", "wwwpytot.ru", False),
        (14, "artemiy", "Ознакомься с файлом", "Основы Python", True),
        (22, "artemiy", "Посмотри лекцию про API", "Лекция 4", True),
    ]:
        db.session.add(Recommendation(author_id=users[who].id, recipient_id=ivan.id, text=text, link_label=label,
                                      link_href="#", is_read=read, created_at=_at(days_ago, 9, 0)))

    # --- отчёты
    for t, notes in [(tasks[9], "После перезапуска контейнеров задачи и вложения сохранились."),
                     (tasks[6], "Паспорт согласован с руководителем."),
                     (tasks[7], "Роли распределены, команда укомплектована.")]:
        db.session.add(Report(author_id=t.assignee_id, task_id=t.id, title=t.title, notes=notes,
                              created_at=t.completed_at + timedelta(hours=1)))

    # --- чаты
    def chat(title, members, is_group, msgs, unread=0, project_id=None):
        c = Chat(title=title if is_group else "", is_group=is_group, created_by=ivan.id, project_id=project_id,
                 created_at=msgs[0][1] - timedelta(days=1))
        c.members = [ChatMember(user_id=users[m].id) for m in dict.fromkeys(["ivan", *members])]
        db.session.add(c)
        db.session.flush()
        created = []
        for who, at, text in msgs:
            m = Message(chat_id=c.id, author_id=users[who].id, text=text, created_at=at)
            db.session.add(m)
            created.append(m)
        db.session.flush()
        for member in c.members:
            member.last_read_id = created[-1].id
        # непрочитанные для Ивана — последние `unread` сообщений
        mine = next(m for m in c.members if m.user_id == ivan.id)
        mine.last_read_id = created[-unread - 1].id if unread < len(created) else 0
        return c

    conv = [
        ("alisa", _at(0, 10, 10), "Кто сможет проверить доску на iPhone?"),
        ("roman", _at(0, 10, 11), "Я посмотрю. Что проверить в первую очередь?"),
        ("alisa", _at(0, 10, 12), "Открой длинную задачу и перенеси её в готовые через меню."),
        ("roman", _at(0, 10, 13), "Получилось. Прогресс поменялся на 100%."),
        ("ivan", _at(0, 10, 15), "Приложи скриншот к отчёту, покажем на защите."),
        ("roman", _at(0, 10, 16), "Готово, добавил оба экрана."),
    ]
    chat(p1.title, everyone, True, conv, unread=2, project_id=p1.id)
    chat("", ["roman"], False, [("ivan", _at(0, 10, 19), "Скинешь конспект?"),
                                ("roman", _at(0, 10, 21), "Хорошо, приду домой и скину в личку")], unread=1)
    chat("", ["elizaveta"], False, [("elizaveta", _at(0, 9, 47), "Отчёт загрузила в папку")])
    chat("Команда дизайна", ["andrey", "alisa", "olga", "elizaveta"], True,
         [("andrey", _at(0, 9, 5), "Начинаю экраны профиля"), ("alisa", _at(0, 9, 8), "Жду!"),
          ("andrey", _at(0, 9, 12), "Макеты профиля готовы")], unread=3)
    chat("", ["andrey"], False, [("andrey", _at(1, 18, 0), "Посмотри правки в Figma")])
    chat("", ["mark"], False, [("mark", _at(1, 16, 30), "Жду отчёт до пятницы")], unread=1)
    chat("", ["alisa"], False, [("ivan", _at(3, 12, 0), "Держи макеты"), ("alisa", _at(3, 12, 5), "Спасибо!")])
    chat("Бэкенд", ["roman", "dmitry", "alisa"], True, [("roman", _at(3, 11, 0), "Миграции накатил")])
    chat("", ["olga"], False, [("olga", _at(4, 14, 0), "Пост опубликован")])
    chat("", ["dmitry"], False, [("dmitry", _at(5, 20, 0), "Сервер перезапущен")])

    db.session.commit()


def reset_all() -> None:
    tables = ", ".join(f'"{t.name}"' for t in db.metadata.sorted_tables)
    db.session.execute(db.text(f"TRUNCATE {tables} RESTART IDENTITY CASCADE"))
    db.session.commit()


def extend_demo_hours() -> int:
    """Продлить только исходное демо. Не менять проекты, задачи и часы пользователей."""
    project = db.session.scalar(db.select(Project).where(
        Project.title == "ProjectSprint", Project.status == "progress",
        Project.goal.startswith("Создание приложения для управления студенческими проектами."),
    ).with_for_update())
    if not project:
        return 0
    users = {u.login: u for u in project.members}
    if set(users) != {row[0] for row in PEOPLE} or any(
        u.email != f"{login}@politech.test" for login, u in users.items() if login != "ivan"
    ):
        return 0
    last = db.session.scalar(db.select(db.func.max(WorkLog.day)).where(
        WorkLog.user_id.in_([u.id for u in users.values()])))
    if not last or last >= DEMO_END:
        return 0
    tasks = db.session.scalars(db.select(Task).where(
        Task.project_id == project.id, Task.start.is_not(None), Task.end.is_not(None))).all()
    _demo_hours(users, tasks, last + timedelta(days=1))
    db.session.commit()
    return (DEMO_END - last).days


def register_cli(app) -> None:
    @app.cli.command("extend-demo-hours")
    def extend_command():
        """Дополнить журнал исходного демопроекта до 30 декабря 2026 года."""
        days = extend_demo_hours()
        if days:
            click.echo(f"Добавлены демонстрационные часы за {days} дн.")

    @app.cli.command("seed")
    @click.option("--reset", is_flag=True, help="Очистить все таблицы перед заполнением")
    @click.option("--if-empty", is_flag=True, help="Пропустить, если в базе уже есть пользователи")
    def seed_command(reset: bool, if_empty: bool):
        """Заполнить базу тестовыми данными."""
        if reset and if_empty:
            raise click.UsageError("Выберите один из параметров: --reset или --if-empty")
        if reset:
            reset_all()
        elif db.session.scalar(db.select(db.func.count(User.id))):
            if if_empty:
                return
            raise click.ClickException("База уже заполнена. Используйте: flask seed --reset")
        seed_all()
        click.echo(f"Готово. Вход: ivan / {PASSWORD} (руководитель), alisa / {PASSWORD} (студент)")
