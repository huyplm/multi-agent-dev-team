# Recurring tasks — `sample_app/tasks.py`

1. `Task` gains a `repeat_days` field (`int` or `None`, default `None`).
2. `add_task(tasks, title, due_date=None, repeat_days=None)` accepts an
   optional repeat interval in days. Raise `ValueError` (and add nothing to
   the list) if `repeat_days` is given but is not an `int` that is at
   least 1 (`bool` values count as invalid), or if `repeat_days` is given
   without a `due_date`.
3. `complete_task(tasks, task_id, today=None)` gains an optional `today`
   (`datetime.date`). Calls without `today` keep working exactly as before.
   When it marks a task done and that task has `repeat_days`, it also
   appends ONE new task to the list:
   - same `title` and `repeat_days`, `done` is `False`,
   - `id` is the largest id in the list plus 1,
   - `due_date` is the earliest date `old_due + k * repeat_days` days
     (k = 1, 2, 3, ...) that is strictly after `today`. If `today` is
     `None`, it is simply `old_due + repeat_days` days.
   Completing a task that is already done changes nothing and creates no
   new task (it still returns that task). The return value is unchanged:
   the completed task, or `None` if no task has that id.

Do not break existing behaviour (`add_task`, `list_tasks`,
`complete_task` without the new arguments keep working as before).
