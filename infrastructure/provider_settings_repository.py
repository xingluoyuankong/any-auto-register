from __future__ import annotations

from datetime import datetime, timezone

from sqlmodel import Session, select

from core.data_guard import backup_database, write_provider_setting_snapshot, write_provider_settings_catalog
from core.db import ProviderSettingModel, engine
from infrastructure.provider_definitions_repository import ProviderDefinitionsRepository


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


_RUNTIME_STAGE_KEYS: dict[str, tuple[str, ...]] = {
    "mailbox": ("get_email", "wait_for_code", "wait_for_link"),
    "captcha": ("solve_turnstile", "solve_image"),
    "sms": ("get_number", "submit_number", "get_code", "confirm_code"),
}


class ProviderSettingsRepository:
    def __init__(self, definitions: ProviderDefinitionsRepository | None = None):
        self.definitions = definitions or ProviderDefinitionsRepository()

    def list_by_type(self, provider_type: str) -> list[ProviderSettingModel]:
        with Session(engine) as session:
            return session.exec(
                select(ProviderSettingModel)
                .where(ProviderSettingModel.provider_type == provider_type)
                .order_by(ProviderSettingModel.id)
            ).all()

    def get(self, setting_id: int) -> ProviderSettingModel | None:
        with Session(engine) as session:
            return session.get(ProviderSettingModel, setting_id)

    def get_by_key(self, provider_type: str, provider_key: str) -> ProviderSettingModel | None:
        with Session(engine) as session:
            return session.exec(
                select(ProviderSettingModel)
                .where(ProviderSettingModel.provider_type == provider_type)
                .where(ProviderSettingModel.provider_key == provider_key)
            ).first()

    def resolve_runtime_settings(self, provider_type: str, provider_key: str, overrides: dict | None = None) -> dict:
        definition = self.definitions.get_by_key(provider_type, provider_key)
        item = self.get_by_key(provider_type, provider_key)
        payload: dict = {}
        if definition:
            for field in definition.get_fields():
                field_key = str(field.get("key") or "").strip()
                if not field_key:
                    continue
                default_value = field.get("default_value")
                if default_value not in (None, ""):
                    payload[field_key] = default_value
        if item:
            payload.update(item.get_config())
            payload.update(item.get_auth())
        payload.update(dict(overrides or {}))
        return payload

    def list_enabled(self, provider_type: str) -> list[ProviderSettingModel]:
        with Session(engine) as session:
            items = session.exec(
                select(ProviderSettingModel)
                .where(ProviderSettingModel.provider_type == provider_type)
                .where(ProviderSettingModel.enabled == True)  # noqa: E712
                .order_by(ProviderSettingModel.id)
            ).all()
        return sorted(items, key=lambda item: (not bool(item.is_default), int(item.id or 0)))

    def get_enabled_captcha_order(self) -> list[str]:
        configured = [
            item.provider_key
            for item in self.list_enabled("captcha")
            if item.provider_key not in {"" , "manual"}
        ]
        merged: list[str] = []
        for key in configured:
            normalized = str(key or "").strip()
            if not normalized or normalized in {"manual"} or normalized in merged:
                continue
            merged.append(normalized)
        return merged

    def get_default_provider_key(self, provider_type: str, *, enabled_only: bool = True) -> str:
        items = self.list_enabled(provider_type) if enabled_only else self.list_by_type(provider_type)
        return str(items[0].provider_key or "") if items else ""

    @staticmethod
    def _serialize(item: ProviderSettingModel) -> dict:
        return {
            "id": int(item.id or 0),
            "provider_type": str(item.provider_type or ""),
            "provider_key": str(item.provider_key or ""),
            "display_name": str(item.display_name or ""),
            "auth_mode": str(item.auth_mode or ""),
            "enabled": bool(item.enabled),
            "is_default": bool(item.is_default),
            "config": item.get_config(),
            "auth": item.get_auth(),
            "metadata": item.get_metadata(),
            "created_at": item.created_at,
            "updated_at": item.updated_at,
        }

    def _snapshot_provider_type(self, provider_type: str, *, reason: str) -> None:
        items = [self._serialize(item) for item in self.list_by_type(provider_type)]
        for payload in items:
            write_provider_setting_snapshot(payload, reason=reason)
        write_provider_settings_catalog(provider_type, items, reason=reason)

    def _sync_legacy_config(self, provider_type: str, item: ProviderSettingModel | None) -> None:
        return None

    def delete(self, setting_id: int) -> bool:
        with Session(engine) as session:
            item = session.get(ProviderSettingModel, setting_id)
            if not item:
                return False
            deleted_payload = self._serialize(item)
            provider_type = item.provider_type
            is_default = bool(item.is_default)
            backup_database("provider_setting_delete")
            session.delete(item)
            session.commit()

            remaining = session.exec(
                select(ProviderSettingModel)
                .where(ProviderSettingModel.provider_type == provider_type)
                .order_by(ProviderSettingModel.id)
            ).all()
            if is_default and remaining:
                fallback = remaining[0]
                fallback.is_default = True
                fallback.updated_at = _utcnow()
                session.add(fallback)
                session.commit()
                self._sync_legacy_config(provider_type, fallback)

        write_provider_setting_snapshot(deleted_payload, reason="provider_setting_delete", deleted=True)
        self._snapshot_provider_type(provider_type, reason="provider_setting_delete")
        return True

    @staticmethod
    def _trim_recent(entries: list[dict], limit: int = 100) -> list[dict]:
        return list(entries or [])[-limit:]

    @staticmethod
    def _summarize_recent(entries: list[dict]) -> tuple[int, int, float | None]:
        window = len(entries)
        success_count = sum(1 for entry in entries if entry.get("ok"))
        rate = round((success_count / window) * 100, 1) if window else None
        return window, success_count, rate

    @staticmethod
    def _normalize_runtime_stage(provider_type: str, stage: str) -> str:
        normalized_type = str(provider_type or "").strip().lower()
        normalized_stage = str(stage or "").strip().lower()
        allowed = _RUNTIME_STAGE_KEYS.get(normalized_type, ())
        return normalized_stage if normalized_stage in allowed else ""

    def _rebuild_service_health(self, metadata: dict, provider_type: str = "") -> dict:
        normalized_type = str(provider_type or "").strip().lower()
        service_health = dict(metadata.get("service_health") or {})
        recent_tests = self._trim_recent(service_health.get("recent_tests") or [])
        test_window, test_success_count, test_rate = self._summarize_recent(recent_tests)

        runtime = dict(service_health.get("runtime") or {})
        runtime_total_window = 0
        runtime_total_success = 0

        for stage_key in _RUNTIME_STAGE_KEYS.get(normalized_type, ()):
            events = self._trim_recent(runtime.get(stage_key) or [])
            window, success_count, rate = self._summarize_recent(events)
            runtime[stage_key] = events
            runtime[f"{stage_key}_window"] = window
            runtime[f"{stage_key}_success_count"] = success_count
            runtime[f"{stage_key}_success_rate"] = rate
            runtime_total_window += window
            runtime_total_success += success_count

        runtime_availability_rate = round((runtime_total_success / runtime_total_window) * 100, 1) if runtime_total_window else None
        ranking_rate = runtime_availability_rate if runtime_total_window else (test_rate if normalized_type == "mailbox" else None)

        runtime.update({
            "runtime_total_window": runtime_total_window,
            "runtime_total_success_count": runtime_total_success,
            "runtime_availability_rate": runtime_availability_rate,
        })

        service_health.update({
            "recent_tests": recent_tests,
            "recent_test_window": test_window,
            "recent_test_success_count": test_success_count,
            "recent_test_success_rate": test_rate,
            "runtime": runtime,
            "ranking_rate": ranking_rate,
        })
        metadata["service_health"] = service_health
        return metadata

    def record_test_result(self, provider_type: str, provider_key: str, *, ok: bool, detail: str = "") -> ProviderSettingModel | None:
        with Session(engine) as session:
            item = session.exec(
                select(ProviderSettingModel)
                .where(ProviderSettingModel.provider_type == provider_type)
                .where(ProviderSettingModel.provider_key == provider_key)
            ).first()
            if not item:
                return None

            metadata = item.get_metadata()
            service_health = dict(metadata.get("service_health") or {})
            recent_tests = list(service_health.get("recent_tests") or [])
            now = _utcnow()
            recent_tests.append({
                "ok": bool(ok),
                "at": now.isoformat(),
            })
            service_health.update({
                "recent_tests": self._trim_recent(recent_tests),
                "last_test_ok": bool(ok),
                "last_test_at": now.isoformat(),
                "last_test_message": str(detail or "")[:200],
            })
            metadata["service_health"] = service_health
            metadata = self._rebuild_service_health(metadata, provider_type)
            item.set_metadata(metadata)
            item.updated_at = now
            session.add(item)
            session.commit()
            session.refresh(item)
            return item

    def record_runtime_result(self, provider_type: str, provider_key: str, *, stage: str, ok: bool, detail: str = "") -> ProviderSettingModel | None:
        normalized_type = str(provider_type or "").strip().lower()
        normalized_key = str(provider_key or "").strip()
        stage_key = self._normalize_runtime_stage(normalized_type, stage)
        if not normalized_type or not normalized_key or not stage_key:
            return None

        with Session(engine) as session:
            item = session.exec(
                select(ProviderSettingModel)
                .where(ProviderSettingModel.provider_type == normalized_type)
                .where(ProviderSettingModel.provider_key == normalized_key)
            ).first()
            if not item:
                return None

            metadata = item.get_metadata()
            service_health = dict(metadata.get("service_health") or {})
            runtime = dict(service_health.get("runtime") or {})
            events = list(runtime.get(stage_key) or [])
            now = _utcnow()
            events.append({
                "ok": bool(ok),
                "at": now.isoformat(),
            })
            runtime[stage_key] = self._trim_recent(events)
            runtime["last_stage"] = stage_key
            runtime["last_stage_ok"] = bool(ok)
            runtime["last_stage_at"] = now.isoformat()
            runtime["last_stage_message"] = str(detail or "")[:200]
            service_health["runtime"] = runtime
            metadata["service_health"] = service_health
            metadata = self._rebuild_service_health(metadata, normalized_type)
            item.set_metadata(metadata)
            item.updated_at = now
            session.add(item)
            session.commit()
            session.refresh(item)
            return item

    def record_mailbox_runtime_result(self, provider_key: str, *, stage: str, ok: bool, detail: str = "") -> ProviderSettingModel | None:
        return self.record_runtime_result("mailbox", provider_key, stage=stage, ok=ok, detail=detail)

    def save(
        self,
        *,
        setting_id: int | None,
        provider_type: str,
        provider_key: str,
        display_name: str,
        auth_mode: str,
        enabled: bool,
        is_default: bool,
        config: dict,
        auth: dict,
        metadata: dict,
    ) -> ProviderSettingModel:
        definition = self.definitions.get_by_key(provider_type, provider_key)
        if not definition:
            raise ValueError(f"未知 provider: {provider_type}/{provider_key}")

        created = False
        with Session(engine) as session:
            if setting_id:
                item = session.get(ProviderSettingModel, setting_id)
                if not item:
                    raise ValueError("provider setting 不存在")
            else:
                item = session.exec(
                    select(ProviderSettingModel)
                    .where(ProviderSettingModel.provider_type == provider_type)
                    .where(ProviderSettingModel.provider_key == provider_key)
                ).first()
                if not item:
                    item = ProviderSettingModel(
                        provider_type=provider_type,
                        provider_key=provider_key,
                    )
                    item.created_at = _utcnow()
                    created = True

            backup_database("provider_setting_save")

            if is_default:
                for other in session.exec(
                    select(ProviderSettingModel).where(ProviderSettingModel.provider_type == provider_type)
                ).all():
                    if other.id != item.id and other.is_default:
                        other.is_default = False
                        other.updated_at = _utcnow()
                        session.add(other)

            item.display_name = display_name or definition.label or provider_key
            item.auth_mode = auth_mode or definition.default_auth_mode or ""
            item.enabled = bool(enabled)
            item.is_default = bool(is_default)
            item.set_config(config or {})
            item.set_auth(auth or {})
            item.set_metadata(metadata or {})
            item.updated_at = _utcnow()
            session.add(item)
            session.commit()
            session.refresh(item)

        self._snapshot_provider_type(provider_type, reason="provider_setting_create" if created else "provider_setting_update")
        return item
