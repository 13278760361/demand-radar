"""Workspace persistence: leads, query history and the latest search plan."""
from __future__ import annotations

from pathlib import Path
from typing import Any

from .utils import atomic_write_json, now_iso, read_json


class Workspace:
    """All mutable state for one Demand Radar workspace.

    The default home is ``<cwd>/.demandradar``.  Keeping the workspace outside
    the installed skill makes it safe to upload or update the skill package
    without touching a user's leads.
    """

    def __init__(self, home: str | Path = ".demandradar") -> None:
        self.home = Path(home).expanduser().resolve()

    # -- paths ---------------------------------------------------------
    @property
    def config_path(self) -> Path:
        return self.home / "config.json"

    @property
    def leads_path(self) -> Path:
        return self.home / "leads.json"

    @property
    def history_path(self) -> Path:
        return self.home / "history.json"

    @property
    def plan_path(self) -> Path:
        return self.home / "plan.json"

    @property
    def exports_dir(self) -> Path:
        return self.home / "exports"

    def ensure(self) -> "Workspace":
        self.home.mkdir(parents=True, exist_ok=True)
        self.exports_dir.mkdir(parents=True, exist_ok=True)
        return self

    def config_exists(self) -> bool:
        return self.config_path.exists()

    # -- leads ---------------------------------------------------------
    def load_leads(self) -> dict[str, Any]:
        data = read_json(self.leads_path, None)
        if not isinstance(data, dict):
            return {"version": 1, "leads": []}
        if not isinstance(data.get("leads"), list):
            data["leads"] = []
        data.setdefault("version", 1)
        return data

    def save_leads(self, data: dict[str, Any]) -> None:
        data["version"] = 1
        data["updated_at"] = now_iso()
        self.home.mkdir(parents=True, exist_ok=True)
        atomic_write_json(self.leads_path, data)

    # -- query history -------------------------------------------------
    def load_history(self) -> dict[str, Any]:
        data = read_json(self.history_path, None)
        if not isinstance(data, dict):
            return {"version": 1, "queries": {}}
        if not isinstance(data.get("queries"), dict):
            data["queries"] = {}
        data.setdefault("version", 1)
        return data

    def save_history(self, data: dict[str, Any]) -> None:
        data["version"] = 1
        data["updated_at"] = now_iso()
        self.home.mkdir(parents=True, exist_ok=True)
        atomic_write_json(self.history_path, data)

    # -- latest plan ---------------------------------------------------
    def load_plan(self) -> dict[str, Any]:
        data = read_json(self.plan_path, None)
        if not isinstance(data, dict):
            return {"queries": []}
        if not isinstance(data.get("queries"), list):
            data["queries"] = []
        return data

    def save_plan(self, data: dict[str, Any]) -> None:
        data["version"] = 1
        data["saved_at"] = now_iso()
        self.home.mkdir(parents=True, exist_ok=True)
        atomic_write_json(self.plan_path, data)
