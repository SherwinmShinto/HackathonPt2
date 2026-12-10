"""
taskfuncs.py - TaskWare task logic
Owner: Sherwin Shinto

This file handles everything you can do with a task:
add, view, edit, add notes, complete, undo complete, remove,
priority score, heavy workload warnings, the calendar, and username checks.

It does not show anything on screen and does not save anything.
The website (app.py) calls these functions, then saves with readwrite.py.
Each user has their own task file:
    tasks = taskfuncs.normalize_tasks(readwrite.load_tasks(username))   # load
    ... use the functions below ...
    readwrite.update_tasks(tasks, username)                              # save

Each saved task looks like this:
    "a1b2c3d4": {
        "id": "a1b2c3d4",           # the task's own ID
        "name": "COMP 2633 Assignment",
        "type": "Assignment",       # Lab, Assignment, Quiz or Test
        "class": "COMP 2633",       # the course ("" if none)
        "due": "2026-12-07",        # or None if there is no due date
        "urgency": 5,               # 1 to 5
        "difficulty": 4,            # 1 to 5
        "note": "Finish Sprint 2",  # "" if no note
        "completed": False
    }

Tasks are saved by their ID instead of their name, because names can
change and can have spaces, which do not work well in website links.
"""

import calendar
import re
import uuid
from datetime import date, datetime, timedelta

DATE_FORMAT = "%Y-%m-%d"  # dates look like 2026-10-10
TASK_TYPES = ["Lab", "Assignment", "Quiz", "Test"]

RATING_MIN = 1
RATING_MAX = 5
NAME_MAX_LENGTH = 100   # longest task name allowed
CLASS_MAX_LENGTH = 20   # longest class name allowed, like "COMP 2633"
NOTE_MAX_LENGTH = 500   # longest note allowed

# The boxes on the add/edit form
FORM_FIELDS = ["name", "type", "class", "due", "urgency", "difficulty", "note"]

# Dot colours for urgency and difficulty
RED = "#DC2626"      # 4 or 5
YELLOW = "#EAB308"   # 3
GREEN = "#16A34A"    # 1 or 2

# Weighted priority score (0 to 100). The three weights add up to 100.
WEIGHT_DUE = 50          # how soon it is due matters most
WEIGHT_DIFFICULTY = 30   # harder tasks need more time
WEIGHT_URGENCY = 20      # how important the user said it is
DUE_WINDOW_DAYS = 14     # tasks due 14+ days away get no "due soon" points

# Heavy workload: at least HEAVY_MIN_TASKS tasks due within HEAVY_WINDOW_DAYS,
# with at least HEAVY_MIN_HARD of them rated difficulty HARD_LEVEL or higher
HEAVY_WINDOW_DAYS = 7
HEAVY_MIN_TASKS = 3
HEAVY_MIN_HARD = 2
HARD_LEVEL = 4

# Usernames: letters and numbers only, 3 to 20 characters
USERNAME_PATTERN = re.compile(r"[A-Za-z0-9]{3,20}")

MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun",
          "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------

def normalize_command(text):
    # Removes spaces and capitals: "Task List" becomes "tasklist"
    return "".join(text.split()).lower()


def is_valid_username(text):
    """
    True if the username is safe to use: letters and numbers only, 3 to 20 characters.
    This matters because the username becomes part of a file name.
    Something like "../../secret" is rejected, so nobody can reach other files.
    """
    return isinstance(text, str) and USERNAME_PATTERN.fullmatch(text) is not None


def is_valid_date(text):
    # True if the date is real and written like 2026-10-10
    try:
        datetime.strptime(text, DATE_FORMAT)
        return True
    except (TypeError, ValueError):
        return False


def to_date(text):
    # Turns "2026-12-07" into a real date. Gives None if there is no date.
    if not is_valid_date(text):
        return None
    return datetime.strptime(text, DATE_FORMAT).date()


def match_task_type(text):
    # Turns what the user typed into a proper task type
    # "assignment" becomes "Assignment". Gives None if it is not a real type.
    answer = normalize_command(str(text or ""))
    for task_type in TASK_TYPES:
        if answer == task_type.lower():
            return task_type
    return None


def clean_class_name(text):
    # Tidies a class name: "  comp   2633 " becomes "COMP 2633"
    return " ".join(str(text or "").split()).upper()


def rating_color(number):
    # Gives the dot colour for a rating: red for 4-5, yellow for 3, green for 1-2
    if number >= 4:
        return RED
    if number == 3:
        return YELLOW
    return GREEN


def rating_label(number, for_difficulty=False):
    # Gives a word for a rating: High/Medium/Low, or Hard/Medium/Easy for difficulty
    if number >= 4:
        return "Hard" if for_difficulty else "High"
    if number == 3:
        return "Medium"
    return "Easy" if for_difficulty else "Low"


def format_task(task):
    # Turns a task into one line of text, useful for testing
    due = task["due"] if task.get("due") else "no due date"
    status = "done" if task.get("completed") else "pending"
    return (
        f"[{task['type']}] {task['name']} | due {due} | "
        f"urgency {task['urgency']}/5 | difficulty {task['difficulty']}/5 | {status}"
    )


# ---------------------------------------------------------------------------
# Checking what the user typed
# ---------------------------------------------------------------------------

def _parse_rating(value):
    # Gives back the number if it is 1 to 5, otherwise None
    text = str(value).strip() if value is not None else ""
    if not text.isdigit():
        return None
    number = int(text)
    if RATING_MIN <= number <= RATING_MAX:
        return number
    return None


def _check_note(text):
    # Cleans a note and checks its length. Gives back (note, error or None).
    note = str(text or "").strip()
    if len(note) > NOTE_MAX_LENGTH:
        return note, f"Notes must be {NOTE_MAX_LENGTH} characters or fewer."
    return note, None


def validate_task_data(data, tasks=None, current_id=None):
    """
    Checks everything the user typed into the add or edit form.

    data       = what the user typed
    tasks      = all saved tasks, used to stop two tasks having the same name
    current_id = the task being edited, so it does not clash with itself

    Gives back two things:
        clean  = the cleaned-up task details
        errors = a message for each box that has a problem (empty if all good)
    """
    errors = {}

    def get(field):
        # Gets one box from the form, with extra spaces removed
        value = data.get(field) if data is not None else None
        return "" if value is None else str(value).strip()

    # Name: cannot be blank, too long, or already used
    name = get("name")
    if not name:
        errors["name"] = "Task name is required."
    elif len(name) > NAME_MAX_LENGTH:
        errors["name"] = f"Task name must be {NAME_MAX_LENGTH} characters or fewer."
    elif tasks and _name_taken(tasks, name, current_id):
        errors["name"] = "A task with this name already exists."

    # Type: must be Lab, Assignment, Quiz or Test
    task_type = match_task_type(get("type"))
    if task_type is None:
        errors["type"] = "Choose a task type: " + ", ".join(TASK_TYPES) + "."

    # Class: optional, but not too long
    task_class = clean_class_name(get("class"))
    if len(task_class) > CLASS_MAX_LENGTH:
        errors["class"] = f"Class must be {CLASS_MAX_LENGTH} characters or fewer."

    # Due date: optional, but must be a real date if given
    due = get("due")
    if due == "":
        due = None
    elif not is_valid_date(due):
        errors["due"] = "Enter a real date in the format YYYY-MM-DD."

    # Urgency and difficulty: must be 1 to 5
    urgency = _parse_rating(data.get("urgency") if data is not None else None)
    if urgency is None:
        errors["urgency"] = "Urgency must be a whole number from 1 to 5."

    difficulty = _parse_rating(data.get("difficulty") if data is not None else None)
    if difficulty is None:
        errors["difficulty"] = "Difficulty must be a whole number from 1 to 5."

    # Note: optional, max 500 characters
    note, note_error = _check_note(data.get("note") if data is not None else "")
    if note_error:
        errors["note"] = note_error

    clean = {
        "name": name,
        "type": task_type,
        "class": task_class,
        "due": due,
        "urgency": urgency,
        "difficulty": difficulty,
        "note": note,
    }
    return clean, errors


def _name_taken(tasks, name, current_id=None):
    # True if another task already has this name ("Lab 3" and "lab 3" count as the same)
    wanted = name.lower()
    for task_id, task in tasks.items():
        if task_id != current_id and str(task.get("name", "")).lower() == wanted:
            return True
    return False


# ---------------------------------------------------------------------------
# Loading saved tasks
# ---------------------------------------------------------------------------

def _new_id(tasks):
    # Makes a random 8-character ID that no other task is using
    while True:
        task_id = uuid.uuid4().hex[:8]
        if task_id not in tasks:
            return task_id


def normalize_tasks(tasks):
    """
    Cleans up the saved tasks right after they are loaded.

    Fills in anything missing (like an empty note for older tasks)
    and skips anything broken, so one bad task cannot crash the website.
    Does not save anything.
    """
    if not isinstance(tasks, dict):
        return {}

    fixed = {}
    for task in tasks.values():
        if not isinstance(task, dict) or not task.get("id"):
            continue  # skip it if it is broken or has no ID

        task_id = str(task["id"])

        due = task.get("due")
        if not is_valid_date(due):
            due = None

        fixed[task_id] = {
            "id": task_id,
            "name": str(task.get("name") or "Untitled task"),
            "type": match_task_type(task.get("type")) or TASK_TYPES[0],
            "class": clean_class_name(task.get("class")),
            "due": due,
            "urgency": _parse_rating(task.get("urgency")) or RATING_MIN,
            "difficulty": _parse_rating(task.get("difficulty")) or RATING_MIN,
            "note": str(task.get("note") or ""),
            "completed": bool(task.get("completed", False)),
        }
    return fixed


# ---------------------------------------------------------------------------
# Add, edit, notes, complete, remove
# ---------------------------------------------------------------------------

def add_task(tasks, data):
    """
    Adds a new task if everything the user typed is valid.

    Worked:      gives back (the new task's ID, {})
    Didn't work: gives back (None, the error messages). Nothing is added.
    """
    clean, errors = validate_task_data(data, tasks)
    if errors:
        return None, errors

    task_id = _new_id(tasks)
    task = {"id": task_id}
    task.update(clean)
    task["completed"] = False  # new tasks start as not done
    tasks[task_id] = task
    return task_id, {}


def edit_task(tasks, task_id, data):
    """
    Changes a task's details if everything the user typed is valid.
    The task keeps its ID and stays done if it was already done.
    If the edit form has no note box, the old note is kept.

    Worked:          gives back (True, {})
    Task not found:  gives back (False, {"task": "Task not found."})
    Bad input:       gives back (False, the error messages). Nothing changes.
    """
    if task_id not in tasks:
        return False, {"task": "Task not found."}

    clean, errors = validate_task_data(data, tasks, current_id=task_id)
    if errors:
        return False, errors

    if data is None or "note" not in data:
        clean.pop("note")  # keep the note that was already there

    tasks[task_id].update(clean)
    return True, {}


def save_note(tasks, task_id, note):
    """
    Saves just the note for one task (for the Notes box in the pop-up).
    An empty note is allowed and clears the note.

    Worked:          gives back (True, {})
    Task not found:  gives back (False, {"task": "Task not found."})
    Too long:        gives back (False, {"note": "..."}). Nothing changes.
    """
    if task_id not in tasks:
        return False, {"task": "Task not found."}

    clean_note, error = _check_note(note)
    if error:
        return False, {"note": error}

    tasks[task_id]["note"] = clean_note
    return True, {}


def complete_task(tasks, task_id):
    """
    Marks a task as done. The task stays in the list.

    Gives back True if the task was found, False if not.
    """
    if task_id not in tasks:
        return False
    tasks[task_id]["completed"] = True
    return True


def uncomplete_task(tasks, task_id):
    """
    Undo: marks a completed task as not done again (the opposite of complete_task).

    Gives back True if the task was found, False if not.
    """
    if task_id not in tasks:
        return False
    tasks[task_id]["completed"] = False
    return True


def delete_task(tasks, task_id):
    """
    Removes a task completely.

    Gives back True if it was removed, False if the task was not found.
    """
    if task_id not in tasks:
        return False
    del tasks[task_id]
    return True


# ---------------------------------------------------------------------------
# Viewing tasks (what the cards and the pop-up show)
# ---------------------------------------------------------------------------

def is_overdue(task, today=None):
    # True if the due date has passed and the task is not done
    today = today or date.today()
    due = to_date(task.get("due"))
    return bool(due and due < today and not task.get("completed"))


def task_view(task, today=None):
    """
    Gives back a copy of a task with extra ready-to-show details for the page:
        due_text         "Dec 7" (or "No due date")
        when_text        "today", "tomorrow", "in 3 days", or "2 days late"
        overdue          True if the due date has passed and it is not done
        priority         priority score from 0 to 100 (higher = do it sooner)
        urgency_color    dot colour for urgency
        urgency_label    "High", "Medium" or "Low"
        difficulty_color dot colour for difficulty
        difficulty_label "Hard", "Medium" or "Easy"
    The saved task is not changed.
    """
    today = today or date.today()
    view = dict(task)
    due = to_date(task.get("due"))

    if due is None:
        view["due_text"] = "No due date"
        view["when_text"] = ""
    else:
        view["due_text"] = f"{MONTHS[due.month - 1]} {due.day}"
        days = (due - today).days
        if days == 0:
            view["when_text"] = "today"
        elif days == 1:
            view["when_text"] = "tomorrow"
        elif days > 1:
            view["when_text"] = f"in {days} days"
        elif days == -1:
            view["when_text"] = "1 day late"
        else:
            view["when_text"] = f"{-days} days late"

    view["overdue"] = is_overdue(task, today)
    view["priority"] = priority_score(task, today)
    view["urgency_color"] = rating_color(task["urgency"])
    view["urgency_label"] = rating_label(task["urgency"])
    view["difficulty_color"] = rating_color(task["difficulty"])
    view["difficulty_label"] = rating_label(task["difficulty"], for_difficulty=True)
    return view


def get_task(tasks, task_id, today=None):
    """
    Finds one task by its ID, with all its details ready to show in the pop-up.
    Gives back None if it does not exist.
    """
    task = tasks.get(task_id)
    if task is None:
        return None
    return task_view(task, today)


def priority_score(task, today=None):
    """
    Gives a task a priority score from 0 to 100. Higher means do it sooner.

    score = 50% how soon it is due + 30% difficulty + 20% urgency
        due soon:   overdue or due today = full points, then fewer points each day,
                    nothing for 14+ days away or no due date
        difficulty: 1 = no points, 5 = full points
        urgency:    1 = no points, 5 = full points

    So a hard task due in a few days can beat an easy task due tomorrow.
    """
    today = today or date.today()
    due = to_date(task.get("due"))
    if due is None:
        due_part = 0.0
    else:
        days_left = (due - today).days
        if days_left <= 0:
            due_part = 1.0
        else:
            due_part = max(0.0, 1 - days_left / DUE_WINDOW_DAYS)

    difficulty_part = (task["difficulty"] - RATING_MIN) / (RATING_MAX - RATING_MIN)
    urgency_part = (task["urgency"] - RATING_MIN) / (RATING_MAX - RATING_MIN)

    score = (WEIGHT_DUE * due_part
             + WEIGHT_DIFFICULTY * difficulty_part
             + WEIGHT_URGENCY * urgency_part)
    return round(score)


def _priority_key(task, today=None):
    # Order: not done first, then highest score, then soonest due date, then A-Z
    due = task.get("due")
    return (
        bool(task.get("completed")),
        -priority_score(task, today),
        due is None,
        due or "",
        str(task.get("name", "")).lower(),
    )


def get_tasks(tasks, include_completed=True, today=None):
    """
    Gives back all tasks for the homepage, ready to show, highest priority score
    first (see priority_score). Completed tasks go last.
    """
    task_list = [
        task for task in tasks.values()
        if include_completed or not task.get("completed")
    ]
    task_list.sort(key=lambda task: _priority_key(task, today))
    return [task_view(task, today) for task in task_list]


def get_overdue_tasks(tasks, today=None):
    """Gives back only the tasks whose due date has passed and are not done."""
    return [view for view in get_tasks(tasks, include_completed=False, today=today)
            if view["overdue"]]


# ---------------------------------------------------------------------------
# Heavy workload warnings
# ---------------------------------------------------------------------------

def _short_date(day):
    # 2026-12-07 becomes "Dec 7"
    return f"{MONTHS[day.month - 1]} {day.day}"


def find_heavy_workload(tasks, today=None):
    """
    Finds busy stretches coming up: at least 3 not-done tasks due within 7 days,
    with at least 2 of them rated hard (difficulty 4 or 5).
    Busy stretches that overlap are joined into one.

    Gives back a list (empty if there is nothing to warn about). Each item has:
        start, end      "2026-12-07", "2026-12-10"
        start_text      "Dec 7"
        end_text        "Dec 10"
        task_count      4
        hard_count      3
        task_names      ["Sprint 2", "Head Soccer checkpoint", ...]
        message         "Heavy workload: Dec 7 - Dec 10. 4 tasks due, 3 rated hard."
    """
    today = today or date.today()

    # Only tasks that are not done and are due today or later
    upcoming = []
    for task in tasks.values():
        due = to_date(task.get("due"))
        if due and due >= today and not task.get("completed"):
            upcoming.append((due, task))
    upcoming.sort(key=lambda pair: pair[0])

    # Look at every 7-day window that starts on a due date
    periods = []
    for start, _ in upcoming:
        end_limit = start + timedelta(days=HEAVY_WINDOW_DAYS - 1)
        in_window = [(due, task) for due, task in upcoming if start <= due <= end_limit]
        hard = [t for _, t in in_window if t["difficulty"] >= HARD_LEVEL]
        if len(in_window) >= HEAVY_MIN_TASKS and len(hard) >= HEAVY_MIN_HARD:
            end = max(due for due, _ in in_window)
            ids = {t["id"] for _, t in in_window}
            if periods and start <= periods[-1]["end_date"]:
                # Overlaps the last busy stretch: join them
                periods[-1]["end_date"] = max(periods[-1]["end_date"], end)
                periods[-1]["ids"] |= ids
            else:
                periods.append({"start_date": start, "end_date": end, "ids": ids})

    # Turn each busy stretch into ready-to-show details
    results = []
    for period in periods:
        found = [tasks[task_id] for task_id in period["ids"]]
        found.sort(key=lambda t: (t["due"], -t["difficulty"]))
        hard_count = sum(1 for t in found if t["difficulty"] >= HARD_LEVEL)
        start_text = _short_date(period["start_date"])
        end_text = _short_date(period["end_date"])
        when = start_text if start_text == end_text else f"{start_text} - {end_text}"
        results.append({
            "start": period["start_date"].strftime(DATE_FORMAT),
            "end": period["end_date"].strftime(DATE_FORMAT),
            "start_text": start_text,
            "end_text": end_text,
            "task_count": len(found),
            "hard_count": hard_count,
            "task_names": [t["name"] for t in found],
            "message": f"Heavy workload: {when}. {len(found)} tasks due, {hard_count} rated hard.",
        })
    return results


# ---------------------------------------------------------------------------
# Calendar
# ---------------------------------------------------------------------------

def tasks_on_date(tasks, date_text, today=None):
    """
    Gives back every not-done task due on one date (like "2026-12-08"),
    hardest first, then most urgent. Used for the panel that opens when a
    date is clicked on the calendar. Gives back [] for a bad date.
    """
    if not is_valid_date(date_text):
        return []
    found = [task for task in tasks.values()
             if task.get("due") == date_text and not task.get("completed")]
    found.sort(key=lambda t: (-t["difficulty"], -t["urgency"], t["name"].lower()))
    return [task_view(task, today) for task in found]


def build_month(tasks, year, month, today=None, selected=None):
    """
    Builds one month for the big calendar and the small side calendar.

    year, month = which month to show (for example 2026, 12)
    selected    = the date that was clicked, like "2026-12-08" (or None)

    Gives back:
        title       "December 2026"
        prev_year, prev_month, next_year, next_month   for the < and > buttons
        weeks       a list of weeks; each week is 7 days, Sunday to Saturday.
                    Each day has:
                        date        "2026-12-08"
                        day         8
                        in_month    False for the grey days from the month before/after
                        is_today    True for today's date
                        is_selected True for the clicked date
                        tasks       not-done tasks due that day, hardest first
                        dot_color   colour of the most urgent task that day
                                    (for the small calendar), or None
    """
    today = today or date.today()
    weeks = []
    for week in calendar.Calendar(firstweekday=6).monthdatescalendar(year, month):
        days = []
        for day in week:
            date_text = day.strftime(DATE_FORMAT)
            day_tasks = tasks_on_date(tasks, date_text, today)
            most_urgent = max((t["urgency"] for t in day_tasks), default=None)
            days.append({
                "date": date_text,
                "day": day.day,
                "in_month": day.month == month,
                "is_today": day == today,
                "is_selected": date_text == selected,
                "tasks": day_tasks,
                "dot_color": rating_color(most_urgent) if most_urgent else None,
            })
        weeks.append(days)

    prev_year, prev_month = (year - 1, 12) if month == 1 else (year, month - 1)
    next_year, next_month = (year + 1, 1) if month == 12 else (year, month + 1)

    return {
        "title": f"{calendar.month_name[month]} {year}",
        "year": year,
        "month": month,
        "prev_year": prev_year,
        "prev_month": prev_month,
        "next_year": next_year,
        "next_month": next_month,
        "weeks": weeks,
    }
