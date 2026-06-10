from __future__ import annotations

from core.config_store import config_store
from core.data_guard import backup_database, write_config_snapshot
from core.registration.global_defaults import GLOBAL_DEFAULTS
from infrastructure.provider_definitions_repository import ProviderDefinitionsRepository


class ConfigRepository:
    DYNAMIC_PREFIXES = (
        "mailbox_blocked_domain_suffixes_",
    )

    BASE_KEYS = {
        "default_executor",
        "default_identity_provider", "default_oauth_provider", "oauth_email_hint",
        "chrome_user_data_dir", "chrome_cdp_url",
        "default_proxy", "global_proxy", "proxy",
        "cpa_api_url", "cpa_api_key",
        "team_manager_url", "team_manager_key",
        "any2api_url", "any2api_password",
        *GLOBAL_DEFAULTS.keys(),
    }

    def __init__(self, definitions: ProviderDefinitionsRepository | None = None):
        self.definitions = definitions or ProviderDefinitionsRepository()

    def get_allowed_keys(self) -> set[str]:
        keys = set(self.BASE_KEYS)
        for provider_type in ("mailbox", "captcha", "sms"):
            for definition in self.definitions.list_by_type(provider_type, enabled_only=False):
                for field in definition.get_fields():
                    field_key = str(field.get("key") or "").strip()
                    if field_key:
                        keys.add(field_key)
        return keys

    def _is_allowed_key(self, key: str, allowed: set[str]) -> bool:
        return key in allowed or any(key.startswith(prefix) for prefix in self.DYNAMIC_PREFIXES)

    def get_flat(self) -> dict[str, str]:
        data = config_store.get_all()
        allowed = self.get_allowed_keys()
        return {
            key: str(value or "")
            for key, value in data.items()
            if self._is_allowed_key(key, allowed)
        }

    def update_flat(self, data: dict[str, str]) -> list[str]:
        allowed = self.get_allowed_keys()
        safe = {key: value for key, value in data.items() if self._is_allowed_key(key, allowed)}
        if not safe:
            return []
        backup_database("config_update")
        config_store.set_many(safe)
        write_config_snapshot(self.get_flat(), reason="config_update")
        return list(safe.keys())
