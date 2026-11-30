import datetime
from sample_app.tasks import Task, add_task, list_tasks, complete_task, overdue_tasks


def test_task_has_optional_due_date():
    t1 = Task(id=1, title="no due")
    assert t1.due_date is None

    t2 = Task(id=2, title="with due", due_date=datetime.date(2024, 1, 1))
    assert t2.due_date == datetime.date(2024, 1, 1)


def test_add_task_without_due_date():
    tasks = []
    task = add_task(tasks, "task without due")
    assert task.due_date is None
    assert len(tasks) == 1


def test_add_task_with_due_date():
    tasks = []
    due = datetime.date(2024, 12, 31)
    task = add_task(tasks, "task with due", due_date=due)
    assert task.due_date == due
    assert len(tasks) == 1


def test_list_tasks_unchanged():
    tasks = []
    add_task(tasks, "a")
    add_task(tasks, "b")
    listed = list_tasks(tasks)
    assert listed == tasks
    assert listed is not tasks  # returns a copy


def test_complete_task_unchanged():
    tasks = []
    t = add_task(tasks, "to complete")
    result = complete_task(tasks, t.id)
    assert result is t
    assert t.done is True
    assert complete_task(tasks, 999) is None


def test_overdue_tasks_no_due_date():
    tasks = []
    add_task(tasks, "no due")
    today = datetime.date(2024, 6, 15)
    assert overdue_tasks(tasks, today) == []


def test_overdue_tasks_due_today_not_included():
    tasks = []
    add_task(tasks, "due today", due_date=datetime.date(2024, 6, 15))
    today = datetime.date(2024, 6, 15)
    assert overdue_tasks(tasks, today) == []


def test_overdue_tasks_due_future_not_included():
    tasks = []
    add_task(tasks, "future", due_date=datetime.date(2024, 12, 31))
    today = datetime.date(2024, 6, 15)
    assert overdue_tasks(tasks, today) == []


def test_overdue_tasks_due_past_included():
    tasks = []
    t1 = add_task(tasks, "overdue 1", due_date=datetime.date(2024, 1, 1))
    t2 = add_task(tasks, "overdue 2", due_date=datetime.date(2024, 6, 1))
    today = datetime.date(2024, 6, 15)
    overdue = overdue_tasks(tasks, today)
    assert overdue == [t1, t2]  # sorted by due_date ascending


def test_overdue_tasks_done_excluded():
    tasks = []
    t1 = add_task(tasks, "overdue but done", due_date=datetime.date(2024, 1, 1))
    t2 = add_task(tasks, "overdue not done", due_date=datetime.date(2024, 1, 2))
    complete_task(tasks, t1.id)
    today = datetime.date(2024, 6, 15)
    overdue = overdue_tasks(tasks, today)
    assert overdue == [t2]


def test_overdue_tasks_sorted_by_due_date():
    tasks = []
    add_task(tasks, "later", due_date=datetime.date(2024, 6, 10))
    add_task(tasks, "earlier", due_date=datetime.date(2024, 1, 1))
    add_task(tasks, "middle", due_date=datetime.date(2024, 3, 15))
    today = datetime.date(2024, 6, 15)
    overdue = overdue_tasks(tasks, today)
    assert [t.due_date for t in overdue] == [
        datetime.date(2024, 1, 1),
        datetime.date(2024, 3, 15),
        datetime.date(2024, 6, 10),
    ]


def test_overdue_tasks_mixed_due_and_none():
    tasks = []
    add_task(tasks, "no due")
    add_task(tasks, "overdue", due_date=datetime.date(2024, 1, 1))
    add_task(tasks, "future", due_date=datetime.date(2024, 12, 31))
    today = datetime.date(2024, 6, 15)
    overdue = overdue_tasks(tasks, today)
    assert len(overdue) == 1
    assert overdue[0].title == "overdue"
