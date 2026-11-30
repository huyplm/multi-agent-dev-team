# Bug fix: task ids must stay unique — `sample_app/tasks.py`

Users report duplicate task ids after removing tasks.

Required behaviour:

1. Every task in the list has a unique `id`.
2. `add_task(tasks, title)` gives the new task the id `max(existing ids) + 1`,
   or `1` when the list is empty.
3. `remove_task(tasks, task_id)` removes the task with that id from the list
   and returns it. If no task has that id, it returns `None` and leaves the
   list unchanged.

Do not break existing behaviour (`add_task`, `list_tasks`, `complete_task`,
`remove_task` keep their signatures and current correct behaviour).
