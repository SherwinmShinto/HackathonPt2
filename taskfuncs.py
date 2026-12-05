"""
taskfuncs.py - TaskWare task logic

This file handles everything you can do with a task:
add, view, edit, add notes, complete, remove, and the calendar.     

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
import uuid
from datetime import date, datetime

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

MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun",
          "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------

def normalize_command(text):
    # Removes spaces and capitals: "Task List" becomes "tasklist"
    return "".join(text.split()).lower()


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


def _priority_key(task):
    # Order: not done first, then soonest due date (no date last),
    # then hardest, then most urgent, then A-Z
    due = task.get("due")
    return (
        bool(task.get("completed")),
        due is None,
        due or "",
        -task["difficulty"],
        -task["urgency"],
        str(task.get("name", "")).lower(),
    )


def get_tasks(tasks, include_completed=True, today=None):
    """
    Gives back all tasks for the homepage, ready to show, in priority order:
    soonest due date first, then hardest, then most urgent. Completed tasks last.
    """
    task_list = [
        task for task in tasks.values()
        if include_completed or not task.get("completed")
    ]
    task_list.sort(key=_priority_key)
    return [task_view(task, today) for task in task_list]


def get_overdue_tasks(tasks, today=None):
    """Gives back only the tasks whose due date has passed and are not done."""
    return [view for view in get_tasks(tasks, include_completed=False, today=today)
            if view["overdue"]]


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