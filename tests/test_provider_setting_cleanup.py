from core.db import ProviderSettingModel, _should_cleanup_empty_provider_setting


def _setting(*, enabled: bool, is_default: bool, config=None, auth=None, metadata=None) -> ProviderSettingModel:
    item = ProviderSettingModel(
        provider_type="mailbox",
        provider_key="gptmail_api",
        enabled=enabled,
        is_default=is_default,
    )
    item.set_config(config or {})
    item.set_auth(auth or {})
    item.set_metadata(metadata or {})
    return item


def test_should_not_cleanup_enabled_empty_provider_setting():
    item = _setting(enabled=True, is_default=False)

    assert _should_cleanup_empty_provider_setting(item) is False


def test_should_not_cleanup_default_empty_provider_setting():
    item = _setting(enabled=False, is_default=True)

    assert _should_cleanup_empty_provider_setting(item) is False


def test_should_cleanup_disabled_non_default_empty_provider_setting():
    item = _setting(enabled=False, is_default=False)

    assert _should_cleanup_empty_provider_setting(item) is True


def test_should_not_cleanup_provider_setting_with_saved_config():
    item = _setting(enabled=False, is_default=False, config={"api_base": "https://example.com"})

    assert _should_cleanup_empty_provider_setting(item) is False
