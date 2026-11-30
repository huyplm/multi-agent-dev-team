# Quick-add parser — `sample_app/tasks.py`

Add `parse_quick_add(text)` that turns one line of user input into a dict
with exactly these keys: `"title"` (str), `"priority"` (str), `"due_date"`
(`datetime.date` or `None`) and `"tags"` (list of str).

The text is split into tokens on whitespace. Each token is handled by the
first rule below that applies:

1. **Escape.** A token that starts with a backslash `\` is a title word with
   that one leading backslash removed (`\#1` becomes the title word `#1`).
2. **Priority.** The tokens `!low`, `!medium` and `!high` (exactly these,
   case-sensitive) set the priority. If more than one priority token
   appears, raise `ValueError`. Any other token starting with `!` is a
   title word. The default priority is `"medium"`.
3. **Due date.** A token that is `@` followed by exactly `YYYY-MM-DD`
   (four digits, dash, two digits, dash, two digits, nothing else) sets the
   due date. If those digits are not a real calendar date (for example
   `@2026-02-30`), raise `ValueError`. If more than one due-date token
   appears, raise `ValueError`. Any other token starting with `@` is a
   title word. The default due date is `None`.
4. **Tag.** A token that is `#` followed by one or more characters, all of
   which are ASCII letters, digits, `-` or `_`, is a tag. Tags are stored
   in lowercase. A tag that repeats an earlier tag (ignoring case) is
   dropped, so the list keeps first-seen order with no duplicates. Any
   other token starting with `#` is a title word.
5. Every other token is a title word.

The title is the title words joined by single spaces, in their original
order. If the title is empty, raise `ValueError`.

Existing behaviour (`add_task`, `list_tasks`, `complete_task`) must not
change.
