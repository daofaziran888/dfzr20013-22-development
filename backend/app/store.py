"""Durable module records; a write transaction holds its snapshot through validation.

模块记录（modules）保持原有结构；成片交付清单、实际素材、补交工单和授权摄影组
放在独立的 collections 表里，但这些集合同样只能在服务层的事务中读写。
"""

from contextlib import closing, contextmanager
from contextvars import ContextVar
import json
import os
from pathlib import Path
import sqlite3
from typing import Any, Iterable

from app.seed import SEED_COLLECTIONS, SEED_ROWS

EMPTY: dict[str, Any] = {"modules": [], "collections": []}


class Store:
    def __init__(self):
        self.path = Path(os.environ.get("WORKBENCH_DB", "runtime/workbench.sqlite3"))
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.active: ContextVar[tuple[Any, dict[str, Any]] | None] = ContextVar(
            "workbench_transaction", default=None
        )
        with closing(self.connect()) as db, db:
            db.execute(
                "CREATE TABLE IF NOT EXISTS modules (name TEXT PRIMARY KEY, records TEXT NOT NULL)"
            )
            db.execute(
                "CREATE TABLE IF NOT EXISTS collections (name TEXT PRIMARY KEY, records TEXT NOT NULL)"
            )
            db.executemany(
                "INSERT OR IGNORE INTO modules VALUES (?,?)",
                [
                    (name, json.dumps(rows, ensure_ascii=False))
                    for name, rows in SEED_ROWS.items()
                ],
            )
            db.executemany(
                "INSERT OR IGNORE INTO collections VALUES (?,?)",
                [
                    (name, json.dumps(value, ensure_ascii=False))
                    for name, value in SEED_COLLECTIONS.items()
                ],
            )

    def connect(self):
        return sqlite3.connect(self.path, timeout=10)

    @staticmethod
    def _table(kind: str) -> str:
        return "collections" if kind == "collections" else "modules"

    @staticmethod
    def _read(db, kind: str, name: str):
        row = db.execute(
            f"SELECT records FROM {Store._table(kind)} WHERE name=?", (name,)
        ).fetchone()
        return json.loads(row[0]) if row else None

    @contextmanager
    def transaction(
        self, *, modules: Iterable[str] = (), collections: Iterable[str] = ()
    ):
        """在同一个 SQLite 事务里快照并回写多个模块/集合，校验失败时整体回滚。"""
        keys = [("modules", name) for name in modules] + [
            ("collections", name) for name in collections
        ]
        with closing(self.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            snapshot: dict[str, Any] = {}
            for kind, name in keys:
                records = self._read(db, kind, name)
                snapshot[f"{kind}:{name}"] = (
                    [] if kind == "modules" else {}
                ) if records is None else records
            token = self.active.set((db, snapshot))
            try:
                yield snapshot
                for kind, name in keys:
                    db.execute(
                        f"UPDATE {Store._table(kind)} SET records=? WHERE name=?",
                        (
                            json.dumps(snapshot[f"{kind}:{name}"], ensure_ascii=False),
                            name,
                        ),
                    )
            finally:
                self.active.reset(token)

    def edit(self, module):
        return self.transaction(modules=[module])

    def edit_collections(self, *names):
        return self.transaction(collections=names)

    def _current(self, kind: str, name: str):
        key = f"{kind}:{name}"
        active = self.active.get()
        if active:
            db, snapshot = active
            if key in snapshot:
                return snapshot[key]
            return self._read(db, kind, name)
        with closing(self.connect()) as db:
            return self._read(db, kind, name)

    def module_names(self):
        return sorted(SEED_ROWS)

    def rows(self, module):
        return self._current("modules", module) or []

    def collection(self, name, default=None) -> Any:
        value = self._current("collections", name)
        if value is None:
            return [] if default is None else default
        return value

    def find(self, module, entry_id):
        return next((row for row in self.rows(module) if row["id"] == entry_id), None)

    def overview(self):
        with closing(self.connect()) as db:
            modules = []
            for key, encoded in db.execute(
                "SELECT name, records FROM modules ORDER BY name"
            ):
                rows = json.loads(encoded)
                modules.append(
                    dict(
                        name=key,
                        created=len(rows),
                        pending=sum(bool(r.get("pending")) for r in rows),
                        abnormal=sum(bool(r.get("abnormal")) for r in rows),
                    )
                )
        cards = [{"label": "业务模块", "value": len(modules)}]
        for field, label in [
            ("created", "记录总数"),
            ("pending", "待处理"),
            ("abnormal", "异常量"),
        ]:
            cards.append({"label": label, "value": sum(row[field] for row in modules)})
        return {"cards": cards, "modules": modules}


store = Store()
