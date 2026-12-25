"""
auth.py
-------
Role-Based Access Control (RBAC), Secure Password Hashing (PBKDF2-HMAC-SHA256),
Brute-Force Rate Limiting, and HOD/Manager Request Approval Queue for
Iqra University Academic Timetable Portal (H-9 Campus, Islamabad).

Roles:
  - Public / Student : No login required! Can view & download university/degree timetables,
                       exam date sheets, and academic calendar.
  - Admin            : Full university access, approve/reject requests, manage users,
                       rooms, faculty, curriculum versions, holidays, and schedules.
  - HOD              : Scoped to assigned Department. Can configure sections, add/remove
                       department faculty, submit course/teacher timing change requests,
                       and download Department Manager multi-degree Excel sheets.
  - Manager          : Scoped to assigned Department. Can configure sections, add/remove
                       department faculty, submit course/teacher timing & makeup requests,
                       and download Department Manager multi-degree Excel sheets.
"""

import os
import re
import json
import hmac
import time
import hashlib
import secrets
from datetime import datetime
from typing import Dict, List, Optional, Tuple
from file_io import atomic_write_json

USERS_PATH = "data/users_db.json"
REQUESTS_PATH = "data/change_requests.json"
AUDIT_LOG_PATH = "data/security_audit.log"

MAX_FAILED_ATTEMPTS = 5
LOCKOUT_SECONDS = 60
PBKDF2_ITERATIONS = 200_000

SESSION_TIMEOUT_SECONDS = 1800  # 30 minutes inactivity timeout


def validate_password_strength(password: str) -> Tuple[bool, str]:
    """Enforces strong password policy: >= 8 chars, upper, lower, and digit."""
    if len(password) < 8:
        return False, "Password must be at least 8 characters long."
    if not any(c.isupper() for c in password):
        return False, "Password must include at least one uppercase letter."
    if not any(c.islower() for c in password):
        return False, "Password must include at least one lowercase letter."
    if not any(c.isdigit() for c in password):
        return False, "Password must include at least one number."
    return True, "OK"


def is_session_expired(profile: Optional[Dict]) -> bool:
    """Checks if an authenticated staff session has exceeded inactivity timeout."""
    if not profile:
        return False
    last_ts = float(profile.get("last_activity", profile.get("login_time", 0.0)))
    return (time.time() - last_ts) > SESSION_TIMEOUT_SECONDS


def refresh_session_activity(profile: Optional[Dict]) -> None:
    if profile is not None:
        profile["last_activity"] = time.time()



def sanitize_text(val: str, max_len: int = 120) -> str:
    """Strips control chars, HTML angle brackets, and excess whitespace."""
    cleaned = re.sub(r"[<>\x00-\x1f\x7f]", "", str(val or "")).strip()
    return cleaned[:max_len]


def hash_password(password: str, salt_hex: Optional[str] = None) -> Tuple[str, str]:
    """Hashes a password using PBKDF2-HMAC-SHA256 with a cryptographically secure salt."""
    salt = bytes.fromhex(salt_hex) if salt_hex else secrets.token_bytes(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, PBKDF2_ITERATIONS)
    return salt.hex(), dk.hex()


def verify_password(password: str, salt_hex: str, expected_hash: str) -> bool:
    """Constant-time verification of a PBKDF2-HMAC-SHA256 password hash."""
    _, computed = hash_password(password, salt_hex=salt_hex)
    return hmac.compare_digest(computed, expected_hash)


def _log_audit(event: str, username: str, detail: str = "") -> None:
    os.makedirs(os.path.dirname(AUDIT_LOG_PATH) or ".", exist_ok=True)
    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with open(AUDIT_LOG_PATH, "a", encoding="utf-8") as f:
        f.write(f"[{ts}] {event} | user={sanitize_text(username, 40)} | {sanitize_text(detail, 200)}\n")


def _default_users(departments: List[str]) -> Dict[str, Dict]:
    """Creates initial secure staff accounts (Admin + sample HOD & Manager accounts)."""
    users: Dict[str, Dict] = {}

    def _mk(uname: str, pwd: str, role: str, full_name: str, dept: str) -> None:
        salt, h = hash_password(pwd)
        users[uname] = {
            "username": uname,
            "full_name": full_name,
            "role": role,
            "department": dept,
            "salt": salt,
            "password_hash": h,
            "failed_attempts": 0,
            "locked_until": 0.0,
            "created_at": datetime.now().strftime("%Y-%m-%d"),
        }

    # Default staff accounts. Passwords come from environment variables
    # (IU_ADMIN_PASSWORD / IU_HOD_PASSWORD / IU_MANAGER_PASSWORD) so no
    # real credential is ever committed to the repository. When a
    # variable is unset, a random password is generated for that
    # account and written to data/INITIAL_CREDENTIALS.txt (git-ignored).
    _generated = []

    def _pwd(env_name: str, uname: str) -> str:
        pwd = os.getenv(env_name, "").strip()
        if pwd:
            return pwd
        pwd = secrets.token_urlsafe(12) + "A1"
        _generated.append(f"{uname}: {pwd}")
        return pwd

    _mk('admin', _pwd("IU_ADMIN_PASSWORD", 'admin'), 'Admin', 'Registrar / System Admin', 'All')
    _mk('hod_computing', _pwd("IU_HOD_PASSWORD", 'hod_computing'), 'HOD', 'HOD Computing', 'Computing')
    _mk('mgr_computing', _pwd("IU_MANAGER_PASSWORD", 'mgr_computing'), 'Manager', 'Manager Computing', 'Computing')
    _mk('hod_business', _pwd("IU_HOD_PASSWORD", 'hod_business'), 'HOD', 'HOD Business Administration', 'Business Administration')
    _mk('mgr_business', _pwd("IU_MANAGER_PASSWORD", 'mgr_business'), 'Manager', 'Manager Business Administration', 'Business Administration')

    if _generated:
        try:
            with open("data/INITIAL_CREDENTIALS.txt", "w", encoding="utf-8") as _f:
                _f.write("Initial staff passwords (generated on first run).\n")
                _f.write("Change them after first login and delete this file.\n\n")
                _f.write("\n".join(_generated) + "\n")
        except OSError:
            pass
    return users


def load_users(departments: Optional[List[str]] = None) -> Dict[str, Dict]:
    if os.path.exists(USERS_PATH):
        with open(USERS_PATH, "r", encoding="utf-8") as f:
            return json.load(f)
    users = _default_users(departments or ["Computing", "Business Administration"])
    save_users(users)
    return users


def save_users(users: Dict[str, Dict]) -> None:
    atomic_write_json(USERS_PATH, users)


def authenticate_user(username: str, password: str) -> Tuple[bool, Optional[Dict], str]:
    """
    Authenticates staff username & password with brute-force lockout protection.
    Returns (success, user_profile_dict, message).
    """
    uname = sanitize_text(username, 50).lower()
    users = load_users()
    if uname not in users:
        _log_audit("LOGIN_FAIL", uname, "Unknown username")
        return False, None, "Invalid username or password."

    rec = users[uname]
    now = time.time()
    if rec.get("locked_until", 0.0) > now:
        wait_s = int(rec["locked_until"] - now) + 1
        _log_audit("LOGIN_LOCKED", uname, f"Locked for {wait_s}s")
        return False, None, f"Account temporarily locked due to failed attempts. Try again in {wait_s}s."

    if verify_password(password, rec["salt"], rec["password_hash"]):
        rec["failed_attempts"] = 0
        rec["locked_until"] = 0.0
        save_users(users)
        _log_audit("LOGIN_OK", uname, f"Role={rec['role']} Dept={rec['department']}")
        profile = {
            "username": rec["username"],
            "full_name": rec["full_name"],
            "role": rec["role"],
            "department": rec["department"],
            "login_time": now,
            "last_activity": now,
        }
        return True, profile, "Login successful."

    rec["failed_attempts"] = int(rec.get("failed_attempts", 0)) + 1
    if rec["failed_attempts"] >= MAX_FAILED_ATTEMPTS:
        rec["locked_until"] = now + LOCKOUT_SECONDS
        rec["failed_attempts"] = 0
        save_users(users)
        _log_audit("LOCKOUT_TRIGGERED", uname, f"{LOCKOUT_SECONDS}s lockout")
        return False, None, f"Too many failed attempts. Account locked for {LOCKOUT_SECONDS} seconds."

    save_users(users)
    left = MAX_FAILED_ATTEMPTS - rec["failed_attempts"]
    _log_audit("LOGIN_FAIL", uname, f"Wrong password ({left} left)")
    return False, None, f"Invalid username or password ({left} attempts remaining)."


def add_staff_user(
    username: str,
    password: str,
    role: str,
    full_name: str,
    department: str,
) -> Tuple[bool, str]:
    """Creates a new Admin, HOD, or Manager account with password strength enforcement."""
    uname = sanitize_text(username, 40).lower().replace(" ", "_")
    fname = sanitize_text(full_name, 80)
    if not uname or len(uname) < 3:
        return False, "Username must be at least 3 characters."
    ok_pw, msg_pw = validate_password_strength(password)
    if not ok_pw:
        return False, msg_pw
    if role not in ("Admin", "HOD", "Manager"):
        return False, "Invalid role."

    users = load_users()
    if uname in users:
        return False, f"Username '{uname}' already exists."

    salt, h = hash_password(password)
    users[uname] = {
        "username": uname,
        "full_name": fname or uname,
        "role": role,
        "department": "All" if role == "Admin" else department,
        "salt": salt,
        "password_hash": h,
        "failed_attempts": 0,
        "locked_until": 0.0,
        "created_at": datetime.now().strftime("%Y-%m-%d"),
    }
    save_users(users)
    _log_audit("USER_CREATED", uname, f"Role={role} Dept={users[uname]['department']}")
    return True, f"Created {role} account '{uname}'."


def remove_staff_user(username: str) -> Tuple[bool, str]:
    """Removes a staff user account (protects the primary 'admin' account)."""
    uname = sanitize_text(username, 40).lower()
    if uname == "admin":
        return False, "Primary 'admin' account cannot be deleted."
    users = load_users()
    if uname not in users:
        return False, "User not found."
    del users[uname]
    save_users(users)
    _log_audit("USER_REMOVED", uname, "Deleted by Admin")
    return True, f"Removed user '{uname}'."


def change_staff_password(username: str, new_password: str) -> Tuple[bool, str]:
    """Updates a user's password with a fresh PBKDF2 salt."""
    ok_pw, msg_pw = validate_password_strength(new_password)
    if not ok_pw:
        return False, msg_pw
    uname = sanitize_text(username, 40).lower()
    users = load_users()
    if uname not in users:
        return False, "User not found."
    salt, h = hash_password(new_password)
    users[uname]["salt"] = salt
    users[uname]["password_hash"] = h
    users[uname]["failed_attempts"] = 0
    users[uname]["locked_until"] = 0.0
    save_users(users)
    _log_audit("PASSWORD_CHANGED", uname, "Password reset")
    return True, f"Password updated securely for '{uname}'."


# ============================================================================
# HOD & MANAGER REQUEST / ADMIN APPROVAL WORKFLOW
# ============================================================================
def load_change_requests() -> List[Dict]:
    if os.path.exists(REQUESTS_PATH):
        with open(REQUESTS_PATH, "r", encoding="utf-8") as f:
            return json.load(f)
    return []


def save_change_requests(reqs: List[Dict]) -> None:
    atomic_write_json(REQUESTS_PATH, reqs)


def submit_change_request(
    req_type: str,
    submitted_by: str,
    role: str,
    department: str,
    semester: str,
    details: Dict,
    reason: str,
) -> Dict:
    """Submits a Course Timing, Teacher Timing, or Section Count request for Admin review."""
    reqs = load_change_requests()
    entry = {
        "id": f"REQ-{len(reqs) + 1:04d}",
        "created_at": datetime.now().strftime("%d %b %Y, %I:%M %p"),
        "type": sanitize_text(req_type, 60),
        "submitted_by": sanitize_text(submitted_by, 60),
        "role": role,
        "department": department,
        "semester": semester,
        "details": details,
        "reason": sanitize_text(reason, 240),
        "status": "Pending",
        "admin_note": "",
    }
    reqs.insert(0, entry)
    save_change_requests(reqs)
    _log_audit("REQUEST_SUBMITTED", submitted_by, f"{entry['id']} {req_type} ({department})")
    return entry


def update_request_status(req_id: str, new_status: str, admin_note: str = "") -> bool:
    reqs = load_change_requests()
    for r in reqs:
        if r["id"] == req_id:
            r["status"] = new_status
            r["admin_note"] = sanitize_text(admin_note, 200)
            save_change_requests(reqs)
            _log_audit("REQUEST_UPDATED", "admin", f"{req_id} -> {new_status}")
            return True
    return False


def remove_change_request(req_id: str, actor: str = "admin") -> Tuple[bool, str]:
    """Removes / cancels a change request by ID."""
    reqs = load_change_requests()
    new_reqs = [r for r in reqs if r.get("id") != req_id]
    if len(new_reqs) == len(reqs):
        return False, f"Request '{req_id}' not found."
    save_change_requests(new_reqs)
    _log_audit("REQUEST_REMOVED", actor, f"Deleted {req_id}")
    return True, f"Removed request '{req_id}'."
