import json
from pathlib import Path
from typing import Any

from .paths import PROJECTS_DB

def normalize_path(p: str) -> str:
    return str(Path(p).resolve())

def load_db() -> dict[str, Any]:
    if not PROJECTS_DB.exists():
        return {"projects": [], "active": None}

    try:
        db = json.loads(PROJECTS_DB.read_text(encoding="utf-8"))
    except Exception:
        return {"projects": [], "active": None}

    # migrate from old format if needed
    projects = db.get("projects", [])
    if projects and isinstance(projects[0], str):
        migrated = [{"path": normalize_path(p), "tool": None} for p in projects]
        db["projects"] = migrated
        if db.get("active"):
            db["active"] = normalize_path(db["active"])
        save_db(db)

    # normalize + unique
    uniq = []
    seen = set()
    for e in db.get("projects", []):
        p = e.get("path", "")
        if not p:
            continue
        rp = normalize_path(p)
        if rp in seen:
            continue
        seen.add(rp)
        uniq.append({"path": rp, "tool": e.get("tool")})
    db["projects"] = uniq

    if db.get("active"):
        db["active"] = normalize_path(db["active"])

    return db

def save_db(db: dict[str, Any]) -> None:
    PROJECTS_DB.write_text(json.dumps(db, ensure_ascii=False, indent=2), encoding="utf-8")

def get_entry(db: dict[str, Any], project_path: str) -> dict[str, Any] | None:
    rp = normalize_path(project_path)
    for e in db.get("projects", []):
        if normalize_path(e.get("path", "")) == rp:
            return e
    return None

def ensure_entry(db: dict[str, Any], project_path: str) -> dict[str, Any]:
    rp = normalize_path(project_path)
    e = get_entry(db, rp)
    if e is None:
        e = {"path": rp, "tool": None}
        db.setdefault("projects", []).append(e)
    return e

def remove_entry(db: dict[str, Any], project_path: str) -> None:
    rp = normalize_path(project_path)
    db["projects"] = [e for e in db.get("projects", []) if normalize_path(e.get("path", "")) != rp]
    if db.get("active") and normalize_path(db["active"]) == rp:
        db["active"] = None