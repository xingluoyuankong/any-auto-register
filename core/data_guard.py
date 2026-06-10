from __future__ import annotations

import io
import json
import os
import re
import shutil
from dataclasses import asdict, is_dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Iterable


ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_ROOT = ROOT_DIR / "data"
BACKUPS_ROOT = DATA_ROOT / "backups"
DATABASE_BACKUPS_ROOT = BACKUPS_ROOT / "database"
ACCOUNT_BACKUPS_ROOT = BACKUPS_ROOT / "accounts"
EXPORT_BACKUPS_ROOT = BACKUPS_ROOT / "exports"
SETTINGS_BACKUPS_ROOT = BACKUPS_ROOT / "settings"
ACCOUNTS_ROOT = DATA_ROOT / "accounts"
EXPORTS_ROOT = DATA_ROOT / "exports"
SETTINGS_ROOT = DATA_ROOT / "settings"
DELETED_ACCOUNTS_ROOT = DATA_ROOT / "deleted" / "accounts"
PROVIDER_SETTINGS_ROOT = SETTINGS_ROOT / "provider_settings"
DEFAULT_DATABASE_BACKUP_KEEP_COUNT = 10


def _timestamp() -> str:
    return datetime.now().strftime("%Y%m%d_%H%M%S_%f")


def _slug(value: str) -> str:
    text = str(value or "").strip().lower()
    text = re.sub(r"[^a-z0-9._@-]+", "_", text)
    text = re.sub(r"_+", "_", text)
    return text.strip("._-") or "unknown"


def _json_default(value: Any):
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, Path):
        return str(value)
    if is_dataclass(value):
        return asdict(value)
    model_dump = getattr(value, "model_dump", None)
    if callable(model_dump):
        return model_dump()
    raise TypeError(f"Object of type {type(value).__name__} is not JSON serializable")


def _write_json_atomic(path: Path, payload: Any) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(path.suffix + ".tmp")
    temp.write_text(json.dumps(payload, ensure_ascii=False, indent=2, default=_json_default), encoding="utf-8")
    temp.replace(path)
    return path


def _write_bytes_atomic(path: Path, data: bytes) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(path.suffix + ".tmp")
    temp.write_bytes(data)
    temp.replace(path)
    return path


def _unique_path(path: Path) -> Path:
    if not path.exists():
        return path
    return path.with_name(f"{path.stem}__{_timestamp()}{path.suffix}")


def _platform_names() -> list[str]:
    platforms_dir = ROOT_DIR / "platforms"
    names: list[str] = []
    if not platforms_dir.exists():
        return names
    for item in platforms_dir.iterdir():
        if item.is_dir() and not item.name.startswith("__"):
            names.append(item.name)
    return sorted(set(names))


def ensure_storage_layout(extra_platforms: Iterable[str] | None = None) -> None:
    for base in (
        DATA_ROOT,
        BACKUPS_ROOT,
        DATABASE_BACKUPS_ROOT,
        ACCOUNT_BACKUPS_ROOT,
        EXPORT_BACKUPS_ROOT,
        SETTINGS_BACKUPS_ROOT,
        ACCOUNTS_ROOT,
        EXPORTS_ROOT,
        SETTINGS_ROOT,
        PROVIDER_SETTINGS_ROOT,
        DELETED_ACCOUNTS_ROOT,
    ):
        base.mkdir(parents=True, exist_ok=True)

    platforms = set(_platform_names())
    for platform in extra_platforms or []:
        normalized = str(platform or "").strip().lower()
        if normalized:
            platforms.add(normalized)

    for platform in sorted(platforms):
        (ACCOUNTS_ROOT / platform).mkdir(parents=True, exist_ok=True)
        (EXPORTS_ROOT / platform).mkdir(parents=True, exist_ok=True)
        (ACCOUNT_BACKUPS_ROOT / platform).mkdir(parents=True, exist_ok=True)
        (EXPORT_BACKUPS_ROOT / platform).mkdir(parents=True, exist_ok=True)
        (DELETED_ACCOUNTS_ROOT / platform).mkdir(parents=True, exist_ok=True)


def database_file_path(database_url: str | None = None) -> Path | None:
    url = database_url or os.getenv("ACCOUNT_MANAGER_DATABASE_URL", "")
    if not url:
        return ROOT_DIR / "account_manager.db"
    if not url.startswith("sqlite:///"):
        return None
    raw = url[len("sqlite:///"):]
    if re.match(r"^/[A-Za-z]:", raw):
        raw = raw[1:]
    return Path(raw)


def _database_backup_keep_count() -> int:
    raw = str(os.getenv("ACCOUNT_MANAGER_DATABASE_BACKUP_KEEP", DEFAULT_DATABASE_BACKUP_KEEP_COUNT)).strip()
    try:
        value = int(raw)
    except (TypeError, ValueError):
        value = DEFAULT_DATABASE_BACKUP_KEEP_COUNT
    return max(value, 1)


def _database_backup_group_key(path: Path) -> str:
    match = re.match(r"^(?P<group>.+__\d{8}_\d{6}_\d{6}__[a-z0-9_]+\.db)(?:\..+)?$", path.name)
    return match.group("group") if match else path.name


def prune_database_backups(keep_count: int | None = None) -> int:
    ensure_storage_layout()
    keep = keep_count or _database_backup_keep_count()
    files = [item for item in DATABASE_BACKUPS_ROOT.iterdir() if item.is_file()]
    grouped: dict[str, list[Path]] = {}
    for item in files:
        grouped.setdefault(_database_backup_group_key(item), []).append(item)

    ordered_groups = sorted(
        grouped.items(),
        key=lambda pair: max(entry.stat().st_mtime for entry in pair[1]),
        reverse=True,
    )
    removed = 0
    for _, entries in ordered_groups[keep:]:
        for entry in entries:
            entry.unlink(missing_ok=True)
            removed += 1
    return removed


def backup_database(reason: str, database_url: str | None = None) -> Path | None:
    ensure_storage_layout()
    db_path = database_file_path(database_url)
    if db_path is None or not db_path.exists():
        return None

    suffix = db_path.suffix or ".db"
    target = DATABASE_BACKUPS_ROOT / f"{db_path.stem}__{_timestamp()}__{_slug(reason)}{suffix}"
    shutil.copy2(db_path, target)

    sidecars = []
    for extra in ("-wal", "-shm", "-journal", ".wal", ".shm", ".journal"):
        candidate = Path(str(db_path) + extra)
        if candidate.exists():
            sidecars.append(candidate)
    for candidate in sidecars:
        shutil.copy2(candidate, target.with_name(target.name + candidate.suffix))

    prune_database_backups()
    return target


def _serialize_account_record(record: Any, *, deleted: bool = False, reason: str = "snapshot") -> dict[str, Any]:
    return {
        "id": int(getattr(record, "id", 0) or 0),
        "platform": str(getattr(record, "platform", "") or ""),
        "email": str(getattr(record, "email", "") or ""),
        "password": str(getattr(record, "password", "") or ""),
        "user_id": str(getattr(record, "user_id", "") or ""),
        "primary_token": str(getattr(record, "primary_token", "") or ""),
        "trial_end_time": int(getattr(record, "trial_end_time", 0) or 0),
        "cashier_url": str(getattr(record, "cashier_url", "") or ""),
        "lifecycle_status": str(getattr(record, "lifecycle_status", "") or ""),
        "validity_status": str(getattr(record, "validity_status", "") or ""),
        "plan_state": str(getattr(record, "plan_state", "") or ""),
        "plan_name": str(getattr(record, "plan_name", "") or ""),
        "display_status": str(getattr(record, "display_status", "") or ""),
        "overview": dict(getattr(record, "overview", {}) or {}),
        "display_summary": dict(getattr(record, "display_summary", {}) or {}),
        "credentials": list(getattr(record, "credentials", []) or []),
        "provider_accounts": list(getattr(record, "provider_accounts", []) or []),
        "provider_resources": list(getattr(record, "provider_resources", []) or []),
        "created_at": getattr(record, "created_at", None),
        "updated_at": getattr(record, "updated_at", None),
        "_snapshot": {
            "deleted": bool(deleted),
            "reason": reason,
            "saved_at": datetime.now().isoformat(),
        },
    }


def write_account_snapshot(record: Any, *, reason: str = "upsert", deleted: bool = False) -> None:
    platform = str(getattr(record, "platform", "") or "unknown").strip().lower() or "unknown"
    email = str(getattr(record, "email", "") or f"account_{getattr(record, 'id', 0) or 0}")
    ensure_storage_layout([platform])
    payload = _serialize_account_record(record, deleted=deleted, reason=reason)

    latest_path = ACCOUNTS_ROOT / platform / f"{_slug(email)}.json"
    history_path = ACCOUNT_BACKUPS_ROOT / platform / f"{_timestamp()}__{_slug(email)}__{_slug(reason)}.json"
    _write_json_atomic(latest_path, payload)
    _write_json_atomic(history_path, payload)

    if deleted:
        deleted_path = DELETED_ACCOUNTS_ROOT / platform / f"{_timestamp()}__{_slug(email)}.json"
        _write_json_atomic(deleted_path, payload)


def sync_account_records(records: Iterable[Any], *, reason: str = "sync") -> None:
    for record in records:
        try:
            write_account_snapshot(record, reason=reason)
        except Exception as exc:
            print(f"[WARN] 账号快照写入失败: {getattr(record, 'email', '?')} - {exc}")


def write_config_snapshot(data: dict[str, Any], *, reason: str = "config_update") -> None:
    ensure_storage_layout()
    payload = {
        "data": dict(data or {}),
        "saved_at": datetime.now().isoformat(),
        "reason": reason,
    }
    _write_json_atomic(SETTINGS_ROOT / "global_config.latest.json", payload)
    _write_json_atomic(SETTINGS_BACKUPS_ROOT / f"global_config__{_timestamp()}__{_slug(reason)}.json", payload)


def write_provider_setting_snapshot(
    payload: dict[str, Any],
    *,
    reason: str = "provider_setting_save",
    deleted: bool = False,
) -> None:
    provider_type = _slug(str(payload.get("provider_type") or "unknown"))
    provider_key = _slug(str(payload.get("provider_key") or "unknown"))
    ensure_storage_layout()
    body = dict(payload or {})
    body["saved_at"] = datetime.now().isoformat()
    body["reason"] = reason
    body["deleted"] = bool(deleted)
    _write_json_atomic(PROVIDER_SETTINGS_ROOT / provider_type / f"{provider_key}.json", body)
    _write_json_atomic(SETTINGS_BACKUPS_ROOT / "provider_settings" / provider_type / f"{_timestamp()}__{provider_key}__{_slug(reason)}.json", body)


def write_provider_settings_catalog(provider_type: str, items: list[dict[str, Any]], *, reason: str = "provider_settings_sync") -> None:
    ensure_storage_layout()
    body = {
        "provider_type": provider_type,
        "saved_at": datetime.now().isoformat(),
        "reason": reason,
        "items": list(items or []),
    }
    _write_json_atomic(PROVIDER_SETTINGS_ROOT / f"{_slug(provider_type)}__all.latest.json", body)
    _write_json_atomic(SETTINGS_BACKUPS_ROOT / f"provider_settings__{_slug(provider_type)}__{_timestamp()}__{_slug(reason)}.json", body)


def write_proxy_snapshot(items: list[dict[str, Any]], *, reason: str = "proxy_update") -> None:
    ensure_storage_layout()
    body = {
        "saved_at": datetime.now().isoformat(),
        "reason": reason,
        "items": list(items or []),
    }
    _write_json_atomic(SETTINGS_ROOT / "proxies.latest.json", body)
    _write_json_atomic(SETTINGS_BACKUPS_ROOT / f"proxies__{_timestamp()}__{_slug(reason)}.json", body)


def archive_export_artifact(platform: str, filename: str, content: str | bytes | io.BytesIO) -> Path:
    normalized_platform = str(platform or "mixed").strip().lower() or "mixed"
    ensure_storage_layout([normalized_platform])

    latest_path = _unique_path(EXPORTS_ROOT / normalized_platform / filename)
    history_path = EXPORT_BACKUPS_ROOT / normalized_platform / f"{_timestamp()}__{filename}"

    if isinstance(content, io.BytesIO):
        data = content.getvalue()
        _write_bytes_atomic(latest_path, data)
        _write_bytes_atomic(history_path, data)
    elif isinstance(content, bytes):
        _write_bytes_atomic(latest_path, content)
        _write_bytes_atomic(history_path, content)
    else:
        encoded = str(content).encode("utf-8")
        _write_bytes_atomic(latest_path, encoded)
        _write_bytes_atomic(history_path, encoded)
    return latest_path
