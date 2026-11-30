# Demo task (fixed) — MVP step 1

Add due-date support to `sample_app/tasks.py`:

1. `Task` gains an optional `due_date` field (`datetime.date` or `None`,
   default `None`).
2. `add_task(tasks, title, due_date=None)` accepts an optional due date.
3. Add `overdue_tasks(tasks, today)` returning incomplete tasks whose
   `due_date` is before `today`, sorted by `due_date` ascending.

Do not break existing behaviour (`add_task`, `list_tasks`,
`complete_task` keep working as before).
