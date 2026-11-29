"""
taskfuncs.py - TaskWare task logic
Owner: Sherwin Shinto

This file handles everything you can do with a task:
add, view, complete and remove.
(Editing will be added later.)

It does not show anything on screen and does not save anything.
The website (app.py) calls these functions, then saves with readwrite.py:
    tasks = taskfuncs.normalize_tasks(readwrite.load_tasks())   # load
    ... use the functions below ...
    readwrite.update_tasks(tasks)                                # save

Each saved task looks like this:
    "a1b2c3d4": {
        "id": "a1b2c3d4",           # the task's own ID
        "name": "COMP 2633 Assignment",
        "type": "Assignment",       # Lab, Assignment, Quiz or Test
        "due": "2026-11-29",        # or None if there is no due date
        "urgency": 5,               # 1 to 5
        "difficulty": 4,            # 1 to 5
        "completed": False
    }

Tasks are saved by their ID instead of their name, because names can
change and can have spaces, which do not work well in website links.
"""

import uuid
from datetime import datetime

DATE_FORMAT = "%Y-%m-%d"  # dates look like 2026-10-10
TASK_TYPES = ["Lab", "Assignment", "Quiz", "Test"]

RATING_MIN = 1
RATING_MAX = 5
NAME_MAX_LENGTH = 100  # longest name allowed (the form uses the same limit)

# The boxes on the add task form
FORM_FIELDS = ["name", "type", "due", "urgency", "difficulty"]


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


def match_task_type(text):
    # Turns what the user typed into a proper task type
    # "assignment" becomes "Assignment". Gives None if it is not a real type.
    answer = normalize_command(str(text or ""))
    for task_type in TASK_TYPES:
        if answer == task_type.lower():
            return task_type
    return None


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


def validate_task_data(data, tasks=None, current_id=None):
    """
    Checks everything the user typed into the form.

    data       = what the user typed
    tasks      = all saved tasks, used to stop two tasks having the same name
    current_id = only needed for editing later (leave it out for now)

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

    clean = {
        "name": name,
        "type": task_type,
        "due": due,
        "urgency": urgency,
        "difficulty": difficulty,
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

    Fills in anything missing and skips anything broken,
    so one bad task cannot crash the website.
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
            "due": due,
            "urgency": _parse_rating(task.get("urgency")) or RATING_MIN,
            "difficulty": _parse_rating(task.get("difficulty")) or RATING_MIN,
            "completed": bool(task.get("completed", False)),
        }
    return fixed


# ---------------------------------------------------------------------------
# Add, view, complete, remove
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


def get_task(tasks, task_id):
    """Finds one task by its ID. Gives back None if it does not exist."""
    return tasks.get(task_id)


def _sort_key(task):
    # Order: not-done tasks first, then soonest due date, tasks with no date last, then A-Z
    due = task.get("due")
    return (
        bool(task.get("completed")),
        due is None,
        due or "",
        str(task.get("name", "")).lower(),
    )


def get_tasks(tasks, include_completed=True):
    """
    Gives back all tasks in order for the homepage.
    Order: not-done tasks first, then soonest due date.
    (Priority ranking will replace this order in Sprint 2.)
    """
    task_list = [
        task for task in tasks.values()
        if include_completed or not task.get("completed")
    ]
    return sorted(task_list, key=_sort_key)


# Old Hackathon 1 priority sort. Not used yet; kept for Sprint 2.
"""
def sort_key(task):
    # Decides the order: difficulty, then urgency, then due date
    # The minus sign puts the biggest number first
    # No due date counts as far in the future, so it goes last
    due = task["due"] if task["due"] else "9999-12-31"
    return (-task["difficulty"], -task["urgency"], due)
"""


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