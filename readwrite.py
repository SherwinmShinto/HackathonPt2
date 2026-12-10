"""
readwrite.py - TaskWare saving and loading
Updated by Sherwin Shinto for the final sprint

Each user gets their own task file, for example tasks_parker.json.
    tasks = readwrite.load_tasks(username)      # load one user's tasks
    readwrite.update_tasks(tasks, username)     # save one user's tasks

Calling them with no username still uses the old shared tasks.json,
so the app keeps working until the login is merged.

Files are kept in the same TaskWare data folder as before (from platformdirs).
To use a different folder (for hosting or tests), set the environment
variable TASKWARE_DATA_DIR to that folder's path.
"""

import json
import os
from pathlib import Path

from platformdirs import user_data_dir

from taskfuncs import is_valid_username

PROGRAM_NAME = "TaskWare"

# Find the data folder: TASKWARE_DATA_DIR if set, otherwise the normal one for this computer
data_dir = Path(os.environ.get("TASKWARE_DATA_DIR") or user_data_dir(PROGRAM_NAME))

# Make the folder if it does not already exist
data_dir.mkdir(parents=True, exist_ok=True)

# The old shared file, used when no username is given
data_file_path = data_dir / "tasks.json"

# Where the optional per-user password hashes are kept
users_file_path = data_dir / "users.json"


def user_file_path(username=None):
    """
    Gives the file path for one user's tasks, like .../tasks_parker.json.
    No username gives the old shared tasks.json.
    Usernames are lower-cased so "Parker" and "parker" share one file.
    A bad username (spaces, symbols, "../") raises ValueError, so it can
    never point at a file outside the data folder.
    """
    if username is None:
        return data_file_path
    if not is_valid_username(username):
        raise ValueError("Invalid username. Use 3-20 letters and numbers only.")
    return data_dir / f"tasks_{username.lower()}.json"


def _read_json(path):
    # Reads a JSON file and gives back a dictionary.
    # Missing, empty or damaged files give back an empty dictionary instead of crashing.
    if not path.exists():
        return {}
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
    except (json.JSONDecodeError, OSError, UnicodeDecodeError):
        return {}
    return data if isinstance(data, dict) else {}


def _write_json(path, data):
    # Writes to a temporary file first, then swaps it in.
    # If the app crashes mid-save, the old file is still there and not half-written.
    temp_path = path.with_name(path.name + ".tmp")
    with open(temp_path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=4)
    os.replace(temp_path, path)


def load_tasks(username=None):
    """
    Loads one user's tasks and gives them back as a dictionary.
    Gives back {} if the user has no tasks yet or the file is damaged.
    """
    return _read_json(user_file_path(username))


def update_tasks(tasks_dict, username=None):
    """Saves one user's tasks to their own file."""
    _write_json(user_file_path(username), tasks_dict)


# ---------------------------------------------------------------------------
# Optional: per-user passwords (only if the team adds real accounts)
# Passwords are never saved as plain text, only as a hash.
# ---------------------------------------------------------------------------

def user_exists(username):
    """True if this username has a password saved."""
    if not is_valid_username(username):
        return False
    return username.lower() in _read_json(users_file_path)


def set_password(username, password):
    """
    Saves a password hash for a user (for sign-up).
    Gives back (True, "") if it worked, or (False, "message") if not.
    """
    from werkzeug.security import generate_password_hash

    if not is_valid_username(username):
        return False, "Use 3-20 letters and numbers only for your username."
    if not password or len(password) < 6:
        return False, "Password must be at least 6 characters."

    users = _read_json(users_file_path)
    users[username.lower()] = generate_password_hash(password)
    _write_json(users_file_path, users)
    return True, ""


def check_password(username, password):
    """True if the password matches the one saved for this user (for log in)."""
    from werkzeug.security import check_password_hash

    if not is_valid_username(username) or not password:
        return False
    saved_hash = _read_json(users_file_path).get(username.lower())
    return bool(saved_hash) and check_password_hash(saved_hash, password)