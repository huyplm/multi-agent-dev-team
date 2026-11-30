# Add task priorities — `sample_app/tasks.py`

1. `Task` gains a `priority` field: a string that is one of `"low"`,
   `"medium"` or `"high"`. Default `"medium"`.
2. `add_task(tasks, title, priority="medium")` accepts an optional priority.
   If the priority is not one of the three allowed values, it raises
   `ValueError` and does not add anything to the list.
3. Add `tasks_by_priority(tasks)` returning the incomplete tasks ordered
   `"high"` first, then `"medium"`, then `"low"`. Tasks with the same
   priority keep their original order from the list. It must not modify
   the list it is given.

Do not break existing behaviour (`add_task`, `list_tasks`,
`complete_task` keep working as before).
