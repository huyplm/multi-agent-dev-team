# Undo / redo — `sample_app/tasks.py`

Add a class `TaskHistory` that records changes to a task list so they can
be undone and redone.

1. `TaskHistory(tasks)` works on the list it is given, in place (it must
   not copy it). Changes made by calling the plain functions (`add_task`,
   `complete_task`) directly are not recorded.
2. `history.add(title)` behaves exactly like `add_task(tasks, title)`
   (same id rule, returns the new `Task`) and records the action.
3. `history.complete(task_id)` behaves exactly like
   `complete_task(tasks, task_id)` and returns the same value. The action
   is recorded ONLY if it changed something: a task with that id existed
   and was not already done.
4. `history.undo()` reverts the most recent recorded action that has not
   been undone yet and returns `True`. If there is nothing to undo it
   returns `False` and changes nothing.
   - Undoing an add removes that task from the list.
   - Undoing a complete sets that task's `done` back to `False`.
5. `history.redo()` re-applies the most recently undone action and returns
   `True`. If there is nothing to redo it returns `False` and changes
   nothing.
   - Redoing an add appends the same `Task` object (same id) back to the
     end of the list.
   - Redoing a complete sets that task's `done` to `True` again.
6. Recording a new action (an `add`, or a `complete` that changed
   something) clears everything that could have been redone.

Do not break existing behaviour (`add_task`, `list_tasks`,
`complete_task` keep working as before).
