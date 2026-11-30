"""HIDDEN evaluation tests for bench task quick_add.

Written by an independent Claude subagent (fresh context, no tools) from
bench/prompts/quick_add.txt only: spec + public signatures. Frozen by
hidden.lock; never edit after seeing agent results.
"""
import datetime

import pytest

from sample_app.tasks import (
    Task,
    add_task,
    complete_task,
    list_tasks,
    parse_quick_add,
)


# ---------------------------------------------------------------- basics

def test_returns_exactly_the_four_keys():
    result = parse_quick_add("buy milk")
    assert set(result.keys()) == {"title", "priority", "due_date", "tags"}


def test_plain_title_defaults():
    result = parse_quick_add("buy milk")
    assert result["title"] == "buy milk"
    assert result["priority"] == "medium"
    assert result["due_date"] is None
    assert result["tags"] == []
    assert isinstance(result["tags"], list)


def test_whitespace_is_collapsed_and_trimmed():
    result = parse_quick_add("  buy \t  fresh\n milk   ")
    assert result["title"] == "buy fresh milk"


def test_full_example_interleaved_order_preserved():
    result = parse_quick_add("call #Work mom !high about @2026-03-15 the #family trip")
    assert result["title"] == "call mom about the trip"
    assert result["priority"] == "high"
    assert result["due_date"] == datetime.date(2026, 3, 15)
    assert result["tags"] == ["work", "family"]


# ---------------------------------------------------------------- rule 1: escape

def test_escape_hash():
    result = parse_quick_add(r"task \#1")
    assert result["title"] == "task #1"
    assert result["tags"] == []


def test_escape_priority_token_is_title_word():
    result = parse_quick_add(r"\!high thing")
    assert result["title"] == "!high thing"
    assert result["priority"] == "medium"


def test_escape_due_date_token_is_title_word():
    result = parse_quick_add(r"ship \@2026-01-01")
    assert result["title"] == "ship @2026-01-01"
    assert result["due_date"] is None


def test_escape_allows_duplicate_looking_priority_without_error():
    result = parse_quick_add(r"!low \!high x")
    assert result["priority"] == "low"
    assert result["title"] == "!high x"


def test_escape_invalid_date_does_not_raise():
    result = parse_quick_add(r"x \@2026-02-30")
    assert result["title"] == "x @2026-02-30"
    assert result["due_date"] is None


def test_escape_removes_only_one_backslash():
    result = parse_quick_add(r"a \\b")
    assert result["title"] == "a \\b"


def test_escape_plain_word():
    result = parse_quick_add(r"\hello world")
    assert result["title"] == "hello world"


def test_backslash_in_middle_is_kept():
    result = parse_quick_add(r"a\b c")
    assert result["title"] == r"a\b c"


# ---------------------------------------------------------------- rule 2: priority

@pytest.mark.parametrize("token,expected", [
    ("!low", "low"),
    ("!medium", "medium"),
    ("!high", "high"),
])
def test_priority_tokens(token, expected):
    result = parse_quick_add(f"do it {token}")
    assert result["priority"] == expected
    assert result["title"] == "do it"


def test_priority_token_at_start():
    result = parse_quick_add("!low water plants")
    assert result["priority"] == "low"
    assert result["title"] == "water plants"


@pytest.mark.parametrize("token", ["!High", "!HIGH", "!urgent", "!", "!!high", "!high!", "!lowest", "!med"])
def test_other_bang_tokens_are_title_words(token):
    result = parse_quick_add(f"x {token}")
    assert result["priority"] == "medium"
    assert result["title"] == f"x {token}"


def test_two_different_priorities_raise():
    with pytest.raises(ValueError):
        parse_quick_add("x !low !high")


def test_two_identical_priorities_raise():
    with pytest.raises(ValueError):
        parse_quick_add("x !high !high")


def test_explicit_medium_plus_another_priority_raises():
    with pytest.raises(ValueError):
        parse_quick_add("!medium x !low")


# ---------------------------------------------------------------- rule 3: due date

def test_due_date_parsed_as_date():
    result = parse_quick_add("pay rent @2026-12-01")
    assert result["due_date"] == datetime.date(2026, 12, 1)
    assert type(result["due_date"]) is datetime.date
    assert result["title"] == "pay rent"


def test_leap_day_valid():
    result = parse_quick_add("x @2024-02-29")
    assert result["due_date"] == datetime.date(2024, 2, 29)


@pytest.mark.parametrize("token", ["@2026-02-30", "@2023-02-29", "@2026-13-01", "@2026-00-10", "@2026-04-31", "@2026-01-00"])
def test_invalid_calendar_date_raises(token):
    with pytest.raises(ValueError):
        parse_quick_add(f"x {token}")


@pytest.mark.parametrize("token", [
    "@2026-1-05",
    "@2026-01-5",
    "@26-01-05",
    "@2026-01-055",
    "@20260-01-05",
    "@2026/01/05",
    "@2026-01-05x",
    "@tomorrow",
    "@",
    "@@2026-01-05",
    "@2026-ab-05",
    "@ 2026",
])
def test_other_at_tokens_are_title_words(token):
    text = f"x {token}"
    result = parse_quick_add(text)
    assert result["due_date"] is None
    assert result["title"] == " ".join(text.split())


def test_malformed_date_token_does_not_count_as_second_date():
    result = parse_quick_add("x @2026-01-05 @2026-1-6")
    assert result["due_date"] == datetime.date(2026, 1, 5)
    assert result["title"] == "x @2026-1-6"


def test_two_due_dates_raise():
    with pytest.raises(ValueError):
        parse_quick_add("x @2026-01-05 @2026-01-06")


def test_two_identical_due_dates_raise():
    with pytest.raises(ValueError):
        parse_quick_add("x @2026-01-05 @2026-01-05")


def test_date_without_at_is_title_word():
    result = parse_quick_add("x 2026-01-05")
    assert result["due_date"] is None
    assert result["title"] == "x 2026-01-05"


# ---------------------------------------------------------------- rule 4: tags

def test_tag_lowercased_and_removed_from_title():
    result = parse_quick_add("report #Work")
    assert result["tags"] == ["work"]
    assert result["title"] == "report"


def test_tag_allowed_characters():
    result = parse_quick_add("x #a-B_c9")
    assert result["tags"] == ["a-b_c9"]
    assert result["title"] == "x"


def test_tag_only_dash_or_digits():
    result = parse_quick_add("x #- #123 #_")
    assert result["tags"] == ["-", "123", "_"]


def test_tags_keep_first_seen_order():
    result = parse_quick_add("x #zeta #alpha #mid")
    assert result["tags"] == ["zeta", "alpha", "mid"]


def test_duplicate_tags_dropped_ignoring_case():
    result = parse_quick_add("x #Work #home #WORK #work #Home")
    assert result["tags"] == ["work", "home"]
    assert result["title"] == "x"


def test_duplicate_tag_keeps_first_position():
    result = parse_quick_add("x #b #a #b")
    assert result["tags"] == ["b", "a"]


@pytest.mark.parametrize("token", ["#", "#foo!", "#a.b", "#café", "#a#b", "##x", "#a/b", "#a+b"])
def test_other_hash_tokens_are_title_words(token):
    result = parse_quick_add(f"x {token}")
    assert result["tags"] == []
    assert result["title"] == f"x {token}"


def test_hash_in_middle_of_word_is_title_word():
    result = parse_quick_add("c#sharp x")
    assert result["tags"] == []
    assert result["title"] == "c#sharp x"


def test_tags_list_not_shared_between_calls():
    first = parse_quick_add("x #one")
    first["tags"].append("mutated")
    second = parse_quick_add("y")
    assert second["tags"] == []
    third = parse_quick_add("z #two")
    assert third["tags"] == ["two"]


# ---------------------------------------------------------------- rule 5 / title

def test_title_words_join_with_single_space_in_order():
    result = parse_quick_add("one #t two !low three @2026-05-05 four")
    assert result["title"] == "one two three four"


def test_empty_input_raises():
    with pytest.raises(ValueError):
        parse_quick_add("")


def test_whitespace_only_raises():
    with pytest.raises(ValueError):
        parse_quick_add("   \t  ")


def test_only_special_tokens_raises():
    with pytest.raises(ValueError):
        parse_quick_add("!high #work @2026-01-01")


def test_only_tag_raises():
    with pytest.raises(ValueError):
        parse_quick_add("#work")


def test_bang_word_alone_is_valid_title():
    result = parse_quick_add("!urgent")
    assert result["title"] == "!urgent"
    assert result["priority"] == "medium"


def test_escaped_tag_alone_is_valid_title():
    result = parse_quick_add(r"\#work")
    assert result["title"] == "#work"
    assert result["tags"] == []


# ---------------------------------------------------------------- existing behaviour

def test_add_task_appends_and_returns_task():
    tasks = []
    t = add_task(tasks, "write report")
    assert isinstance(t, Task)
    assert t.title == "write report"
    assert t.done is False
    assert t in tasks
    assert len(tasks) == 1


def test_add_task_does_not_parse_quick_add_syntax():
    tasks = []
    t = add_task(tasks, "call mom !high #family")
    assert t.title == "call mom !high #family"


def test_add_task_assigns_distinct_ids():
    tasks = []
    a = add_task(tasks, "a")
    b = add_task(tasks, "b")
    assert a.id != b.id
    assert len(tasks) == 2


def test_list_tasks_returns_added_tasks_in_order():
    tasks = []
    a = add_task(tasks, "a")
    b = add_task(tasks, "b")
    listed = list_tasks(tasks)
    assert [t.title for t in listed] == ["a", "b"]
    assert listed[0] is a and listed[1] is b


def test_complete_task_marks_done():
    tasks = []
    a = add_task(tasks, "a")
    b = add_task(tasks, "b")
    result = complete_task(tasks, a.id)
    assert result is a
    assert a.done is True
    assert b.done is False


def test_complete_task_unknown_id_returns_none():
    tasks = []
    a = add_task(tasks, "a")
    missing = max(t.id for t in tasks) + 1000
    assert complete_task(tasks, missing) is None
    assert a.done is False


def test_task_dataclass_defaults():
    t = Task(id=7, title="x")
    assert t.id == 7
    assert t.title == "x"
    assert t.done is False
