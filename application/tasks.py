"""Task orchestration and persistence helpers."""
from __future__ import annotations

import json
import threading
import time
import uuid
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from datetime import datetime, timezone
from typing import Any, Callable, Optional

from sqlmodel import Session, select, func

from core.account_graph import (
    load_account_graphs,
    patch_account_graph,
    recover_lifecycle_status_for_valid_account,
)
from core.base_platform import AccountStatus, RegisterConfig
from core.datetime_utils import format_local_clock, serialize_datetime
from core.db import AccountModel, TaskEventModel, TaskLog, TaskModel, engine, save_account
from core.platform_accounts import build_platform_account
from core.registry import get
from infrastructure.config_repository import ConfigRepository
from infrastructure.platform_runtime import PlatformRuntime

TASK_TYPE_REGISTER = "register"
TASK_TYPE_ACCOUNT_CHECK = "account_check"
TASK_TYPE_ACCOUNT_CHECK_ALL = "account_check_all"
TASK_TYPE_ACCOUNT_TRIAL_CHECK_ALL = "account_trial_check_all"
TASK_TYPE_PLATFORM_ACTION = "platform_action"

TASK_STATUS_PENDING = "pending"
TASK_STATUS_CLAIMED = "claimed"
TASK_STATUS_RUNNING = "running"
TASK_STATUS_SUCCEEDED = "succeeded"
TASK_STATUS_FAILED = "failed"
TASK_STATUS_INTERRUPTED = "interrupted"
TASK_STATUS_CANCEL_REQUESTED = "cancel_requested"
TASK_STATUS_CANCELLED = "cancelled"

TERMINAL_TASK_STATUSES = {
    TASK_STATUS_SUCCEEDED,
    TASK_STATUS_FAILED,
    TASK_STATUS_INTERRUPTED,
    TASK_STATUS_CANCELLED,
}
ACTIVE_TASK_STATUSES = {
    TASK_STATUS_CLAIMED,
    TASK_STATUS_RUNNING,
    TASK_STATUS_CANCEL_REQUESTED,
}

_task_locks: dict[str, threading.Lock] = {}
_task_locks_guard = threading.Lock()


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _utcnow_iso() -> str:
    return _utcnow().isoformat().replace("+00:00", "Z")


def _serialize_datetime(value: datetime | None) -> str | None:
    return serialize_datetime(value)


def _json_default(value: Any) -> Any:
    if isinstance(value, datetime):
        return _serialize_datetime(value)
    raise TypeError(f"Object of type {value.__class__.__name__} is not JSON serializable")


def _dump_json(data: Any) -> str:
    return json.dumps(data or {}, ensure_ascii=False, default=_json_default)


def _task_lock(task_id: str) -> threading.Lock:
    with _task_locks_guard:
        lock = _task_locks.get(task_id)
        if lock is None:
            lock = threading.Lock()
            _task_locks[task_id] = lock
        return lock


def _mutate_task(task_id: str, fn: Callable[[TaskModel], None]) -> Optional[TaskModel]:
    with _task_lock(task_id):
        with Session(engine) as session:
            task = session.get(TaskModel, task_id)
            if not task:
                return None
            fn(task)
            task.updated_at = _utcnow()
            session.add(task)
            session.commit()
            session.refresh(task)
            return task


def _save_task_log(platform: str, email: str, status: str, error: str = "", detail: dict | None = None) -> None:
    with Session(engine) as session:
        log = TaskLog(
            platform=platform,
            email=email,
            status=status,
            error=error,
            detail_json=_dump_json(detail or {}),
        )
        session.add(log)
        session.commit()


def _task_result_seed(result: dict[str, Any] | None = None) -> dict[str, Any]:
    base = {"errors": [], "cashier_urls": [], "data": None}
    if result:
        base.update(result)
    return base


def _task_account_keys(task_type: str, payload: dict[str, Any]) -> list[str]:
    if task_type in {TASK_TYPE_ACCOUNT_CHECK, TASK_TYPE_PLATFORM_ACTION}:
        account_id = int(payload.get("account_id", 0) or 0)
        if account_id > 0:
            return [f"account:{account_id}"]
    return []


def serialize_task(task: TaskModel) -> dict[str, Any]:
    result = task.get_result()
    progress_total = int(task.progress_total or 0)
    progress_current = int(task.progress_current or 0)
    return {
        "id": task.id,
        "task_id": task.id,
        "type": task.type,
        "platform": task.platform,
        "status": task.status,
        "terminal": task.status in TERMINAL_TASK_STATUSES,
        "cancellable": task.status in {TASK_STATUS_PENDING, TASK_STATUS_CLAIMED, TASK_STATUS_RUNNING, TASK_STATUS_CANCEL_REQUESTED},
        "progress": f"{progress_current}/{progress_total}" if progress_total else "0/0",
        "progress_detail": {
            "current": progress_current,
            "total": progress_total,
            "label": f"{progress_current}/{progress_total}" if progress_total else "0/0",
        },
        "success": int(task.success_count or 0),
        "error_count": int(task.error_count or 0),
        "errors": list(result.get("errors", [])),
        "cashier_urls": list(result.get("cashier_urls", [])),
        "data": result.get("data"),
        "result": result,
        "error": task.error,
        "created_at": _serialize_datetime(task.created_at),
        "started_at": _serialize_datetime(task.started_at),
        "finished_at": _serialize_datetime(task.finished_at),
        "updated_at": _serialize_datetime(task.updated_at),
    }


def serialize_event(event: TaskEventModel) -> dict[str, Any]:
    return {
        "id": event.id,
        "task_id": event.task_id,
        "type": event.type,
        "level": event.level,
        "message": event.message,
        "line": f"[{format_local_clock(event.created_at)}] {event.message}",
        "detail": event.get_detail(),
        "created_at": _serialize_datetime(event.created_at),
    }


def create_task(
    *,
    task_type: str,
    platform: str,
    payload: dict[str, Any],
    progress_total: int = 1,
    result_seed: dict[str, Any] | None = None,
) -> dict[str, Any]:
    task_id = f"task_{int(time.time() * 1000)}_{uuid.uuid4().hex[:6]}"
    task = TaskModel(
        id=task_id,
        type=task_type,
        platform=platform,
        status=TASK_STATUS_PENDING,
        payload_json=_dump_json(payload),
        result_json=_dump_json(_task_result_seed(result_seed)),
        progress_current=0,
        progress_total=max(int(progress_total or 0), 0),
    )
    with Session(engine) as session:
        session.add(task)
        session.commit()
        session.refresh(task)
    append_task_event(task.id, f"任务已创建: {task_type}", event_type="state")
    return serialize_task(task)


def create_register_task(payload: dict[str, Any]) -> dict[str, Any]:
    count = max(int(payload.get("count", 1) or 1), 1)
    extra = dict(payload.get("extra") or {})

    # 任务级邮箱服务锁定：优先尊重前端显式选择的 extra.mail_provider / extra.identity_provider。
    # 只有在 mailbox 模式且前端未显式指定 provider 时，才回退锁定当前默认邮箱服务。
    identity_provider = str(
        payload.get("identity_provider")
        or extra.get("identity_provider")
        or "mailbox"
    ).lower()
    explicit_mail_provider = str(
        payload.get("mail_provider")
        or extra.get("mail_provider")
        or ""
    ).strip()

    if identity_provider == "mailbox":
        payload = dict(payload)
        extra = dict(extra)

        locked_mailbox = explicit_mail_provider
        if not locked_mailbox:
            from infrastructure.provider_settings_repository import ProviderSettingsRepository

            settings_repo = ProviderSettingsRepository()
            locked_mailbox = settings_repo.get_default_provider_key("mailbox")

        if locked_mailbox:
            payload["mail_provider"] = locked_mailbox
            payload["mail_provider_locked"] = True
            extra["mail_provider"] = locked_mailbox
            extra["mail_provider_locked"] = True
            extra["mail_provider_auto_fallback"] = False
            payload["extra"] = extra
            # 记录锁定信息到任务日志（后续可在前端展示）
            payload["_mailbox_locked_at"] = _utcnow_iso()
            payload["_mailbox_provider"] = locked_mailbox

    return create_task(
        task_type=TASK_TYPE_REGISTER,
        platform=str(payload.get("platform", "")),
        payload=payload,
        progress_total=count,
    )


def create_account_check_task(account_id: int) -> dict[str, Any]:
    platform = ""
    with Session(engine) as session:
        model = session.get(AccountModel, account_id)
        if model:
            platform = model.platform
    return create_task(
        task_type=TASK_TYPE_ACCOUNT_CHECK,
        platform=platform,
        payload={"account_id": int(account_id)},
        progress_total=1,
    )


def create_account_check_all_task(platform: str = "", limit: int = 50) -> dict[str, Any]:
    return create_task(
        task_type=TASK_TYPE_ACCOUNT_CHECK_ALL,
        platform=platform,
        payload={"platform": platform, "limit": int(limit or 50)},
        progress_total=max(int(limit or 50), 1),
    )


def create_account_trial_check_all_task(platform: str = "", concurrency: int = 8) -> dict[str, Any]:
    concurrency = max(int(concurrency or 1), 1)
    return create_task(
        task_type=TASK_TYPE_ACCOUNT_TRIAL_CHECK_ALL,
        platform=platform,
        payload={"platform": platform, "concurrency": concurrency},
        progress_total=1,
    )


def create_platform_action_task(payload: dict[str, Any]) -> dict[str, Any]:
    return create_task(
        task_type=TASK_TYPE_PLATFORM_ACTION,
        platform=str(payload.get("platform", "")),
        payload=payload,
        progress_total=1,
    )


def get_task(task_id: str) -> Optional[dict[str, Any]]:
    with Session(engine) as session:
        task = session.get(TaskModel, task_id)
        return serialize_task(task) if task else None


def list_tasks(*, platform: str = "", status: str = "", page: int = 1, page_size: int = 50) -> dict[str, Any]:
    page = max(page, 1)
    page_size = min(max(page_size, 1), 200)
    with Session(engine) as session:
        q = select(TaskModel)
        total_q = select(func.count()).select_from(TaskModel)
        if platform:
            q = q.where(TaskModel.platform == platform)
            total_q = total_q.where(TaskModel.platform == platform)
        if status:
            q = q.where(TaskModel.status == status)
            total_q = total_q.where(TaskModel.status == status)
        q = q.order_by(TaskModel.created_at.desc())
        total = int(session.exec(total_q).one() or 0)
        items = session.exec(q.offset((page - 1) * page_size).limit(page_size)).all()
    return {"total": total, "page": page, "items": [serialize_task(item) for item in items]}


def list_task_events(task_id: str, *, since: int = 0, limit: int = 200) -> list[dict[str, Any]]:
    limit = min(max(limit, 1), 500)
    with Session(engine) as session:
        q = (
            select(TaskEventModel)
            .where(TaskEventModel.task_id == task_id)
            .where(TaskEventModel.id > since)
            .order_by(TaskEventModel.id)
            .limit(limit)
        )
        items = session.exec(q).all()
    return [serialize_event(item) for item in items]


def append_task_event(task_id: str, message: str, *, event_type: str = "log", level: str = "info", detail: dict | None = None) -> dict[str, Any]:
    with Session(engine) as session:
        event = TaskEventModel(
            task_id=task_id,
            type=event_type,
            level=level,
            message=message,
            detail_json=_dump_json(detail or {}),
        )
        session.add(event)
        session.commit()
        session.refresh(event)
    return serialize_event(event)


def mark_incomplete_tasks_interrupted() -> None:
    task_ids: list[str] = []
    with Session(engine) as session:
        non_terminal = [TASK_STATUS_PENDING] + list(ACTIVE_TASK_STATUSES)
        tasks = session.exec(
            select(TaskModel).where(TaskModel.status.in_(non_terminal))
        ).all()
        for task in tasks:
            task_ids.append(task.id)
            task.status = TASK_STATUS_INTERRUPTED
            task.error = task.error or "任务在服务重启后被中断"
            task.finished_at = _utcnow()
            task.updated_at = _utcnow()
            session.add(task)
        session.commit()
    for task_id in task_ids:
        append_task_event(
            task_id,
            "任务在服务重启后被标记为中断",
            event_type="state",
            level="warning",
        )


def request_cancel(task_id: str) -> Optional[dict[str, Any]]:
    task = _mutate_task(
        task_id,
        lambda model: _request_cancel_mutation(model),
    )
    if not task:
        return None
    append_task_event(task_id, "已请求取消任务", event_type="state", level="warning")
    return serialize_task(task)


def _request_cancel_mutation(task: TaskModel) -> None:
    if task.status in TERMINAL_TASK_STATUSES:
        return
    if task.status == TASK_STATUS_PENDING:
        task.status = TASK_STATUS_CANCELLED
        task.finished_at = _utcnow()
        task.error = task.error or "任务在开始前被取消"
    else:
        task.status = TASK_STATUS_CANCEL_REQUESTED


def claim_next_runnable_task(
    *,
    running_platform_counts: dict[str, int] | None = None,
    busy_account_keys: set[str] | None = None,
    max_parallel_per_platform: int = 1,
) -> Optional[dict[str, Any]]:
    running_platform_counts = dict(running_platform_counts or {})
    busy_account_keys = set(busy_account_keys or set())
    with Session(engine) as session:
        tasks = session.exec(
            select(TaskModel)
            .where(TaskModel.status == TASK_STATUS_PENDING)
            .order_by(TaskModel.created_at)
        ).all()
        for task in tasks:
            payload = task.get_payload()
            platform = task.platform or str(payload.get("platform", "") or "")
            account_keys = _task_account_keys(task.type, payload)
            if platform and running_platform_counts.get(platform, 0) >= max_parallel_per_platform:
                continue
            if account_keys and busy_account_keys.intersection(account_keys):
                continue
            task.status = TASK_STATUS_CLAIMED
            task.started_at = task.started_at or _utcnow()
            task.updated_at = _utcnow()
            session.add(task)
            session.commit()
            return {"id": task.id, "platform": platform, "account_keys": account_keys}
    return None


class TaskLogger:
    def __init__(self, task_id: str):
        self.task_id = task_id

    def log(self, message: str, *, level: str = "info", event_type: str = "log", detail: dict | None = None) -> None:
        append_task_event(
            self.task_id,
            message,
            event_type=event_type,
            level=level,
            detail=detail,
        )
        print(f"[task:{self.task_id}] {message}")

    def mark_running(self) -> None:
        def _update(task: TaskModel) -> None:
            task.status = TASK_STATUS_RUNNING
            task.started_at = task.started_at or _utcnow()

        _mutate_task(self.task_id, _update)
        self.log("任务已开始执行", event_type="state")

    def is_cancel_requested(self) -> bool:
        with Session(engine) as session:
            task = session.get(TaskModel, self.task_id)
            return bool(task and task.status == TASK_STATUS_CANCEL_REQUESTED)

    def set_progress(self, current: int, total: Optional[int] = None) -> None:
        current = max(int(current), 0)

        def _update(task: TaskModel) -> None:
            task.progress_current = current
            if total is not None:
                task.progress_total = max(int(total), 0)

        _mutate_task(self.task_id, _update)

    def record_success(self) -> None:
        def _update(task: TaskModel) -> None:
            task.success_count += 1

        _mutate_task(self.task_id, _update)

    def record_error(self, error: str) -> None:
        def _update(task: TaskModel) -> None:
            task.error_count += 1
            result = task.get_result()
            errors = list(result.get("errors", []))
            errors.append(error)
            result["errors"] = errors
            task.set_result(result)

        _mutate_task(self.task_id, _update)

    def add_cashier_url(self, url: str) -> None:
        def _update(task: TaskModel) -> None:
            result = task.get_result()
            urls = list(result.get("cashier_urls", []))
            urls.append(url)
            result["cashier_urls"] = urls
            task.set_result(result)

        _mutate_task(self.task_id, _update)

    def set_result_data(self, data: Any) -> None:
        def _update(task: TaskModel) -> None:
            result = task.get_result()
            result["data"] = data
            task.set_result(result)

        _mutate_task(self.task_id, _update)

    def finish(self, status: str, *, error: str = "") -> None:
        def _update(task: TaskModel) -> None:
            task.status = status
            task.finished_at = _utcnow()
            if error:
                task.error = error

        _mutate_task(self.task_id, _update)
        event_level = "error" if status == TASK_STATUS_FAILED else ("warning" if status in {TASK_STATUS_INTERRUPTED, TASK_STATUS_CANCELLED} else "info")
        self.log(
            f"任务结束: {status}",
            level=event_level,
            event_type="state",
            detail={"status": status, "error": error},
        )


def _auto_push_any2api(task_logger: TaskLogger, account) -> None:
    """注册成功后自动推送账号到 Any2API（如果已配置）。"""
    try:
        from core.any2api_sync import push_account_to_any2api
        push_account_to_any2api(account, log_fn=task_logger.log)
    except Exception as exc:
        task_logger.log(f"  [Any2API] 自动推送异常: {exc}", level="warning")


def _auto_upload_cpa(task_logger: TaskLogger, account) -> None:
    if getattr(account, "platform", "") != "chatgpt":
        return
    try:
        from core.config_store import config_store

        cpa_url = config_store.get("cpa_api_url", "")
        if cpa_url:
            from platforms.chatgpt.cpa_upload import generate_token_json, upload_to_cpa

            class _AccountProxy:
                pass

            target = _AccountProxy()
            target.email = account.email
            extra = account.extra or {}
            target.access_token = extra.get("access_token") or account.token
            target.refresh_token = extra.get("refresh_token", "")
            target.id_token = extra.get("id_token", "")
            target.session_token = extra.get("session_token", "")
            target.user_id = account.user_id or ""
            target.account_id = account.user_id or ""
            target.cookies = extra.get("cookies", "")

            token_data = generate_token_json(target)
            ok, msg = upload_to_cpa(token_data)
            task_logger.log(f"  [CPA] {'✓ ' + msg if ok else '✗ ' + msg}")
    except Exception as exc:
        task_logger.log(f"  [CPA] 自动上传异常: {exc}", level="warning")


def _truthy_task_value(value: Any) -> bool:
    if value in (None, ""):
        return False
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in {"1", "true", "yes", "on", "y"}


def _resolve_mailbox_api_proxy(extra: dict[str, Any], registration_proxy: str | None) -> tuple[str | None, str]:
    """Resolve the proxy used for mailbox-provider APIs.

    Registration proxy is for the target platform. Mailbox APIs should not
    inherit it by default, otherwise mailbox creation/polling can fail before
    the registration flow even starts.
    """
    explicit_proxy = str(
        extra.get("mailbox_proxy")
        or extra.get("mail_provider_proxy")
        or extra.get("email_proxy")
        or ""
    ).strip()
    if explicit_proxy:
        return explicit_proxy, "mailbox"
    if (
        _truthy_task_value(extra.get("mailbox_use_registration_proxy"))
        or _truthy_task_value(extra.get("mail_provider_use_registration_proxy"))
        or str(extra.get("mailbox_proxy_mode") or "").strip().lower() in {"registration", "target"}
    ):
        return registration_proxy, "registration"
    return None, "direct"


def _build_platform_instance(platform_name: str, payload: dict[str, Any], logger: TaskLogger, resolved_proxy: str | None = None, shared_mailbox=None):
    from core.base_identity import normalize_identity_provider
    from core.base_mailbox import create_mailbox
    from core.registration.global_defaults import merge_registration_global_defaults

    executor_type = str(payload.get("executor_type", "protocol") or "protocol")
    captcha_solver = str(payload.get("captcha_solver", "auto") or "auto")
    extra = merge_registration_global_defaults(payload.get("extra") or {})
    runtime_retry_extra = dict(payload.get("_runtime_retry_extra") or {})
    if runtime_retry_extra:
        extra.update(runtime_retry_extra)
    extra["_platform_name"] = platform_name
    config = RegisterConfig(
        executor_type=executor_type,
        captcha_solver=captcha_solver,
        proxy=resolved_proxy,
        extra=extra,
    )
    identity_provider = normalize_identity_provider(extra.get("identity_provider", "mailbox"))
    mailbox = shared_mailbox
    if mailbox is None and identity_provider == "mailbox":
        # 任务级邮箱服务锁定：优先从 payload 读取（任务创建时锁定）
        # 其次从 extra 读取，最后才使用全局默认
        mail_provider = (
            payload.get("mail_provider")  # 任务级锁定（优先级最高）
            or extra.get("mail_provider")  # extra 中的配置
        )
        if not mail_provider:
            from infrastructure.provider_settings_repository import ProviderSettingsRepository
            mail_provider = ProviderSettingsRepository().get_default_provider_key("mailbox")
            extra["mail_provider"] = mail_provider  # 记录到 extra 中
            logger.log(f"[*] 使用全局默认邮箱服务: {mail_provider}")
        else:
            locked_provider = payload.get("_mailbox_provider")
            if locked_provider:
                logger.log(f"[*] 使用任务锁定邮箱服务（硬锁定，仅允许当前 provider）: {mail_provider} (创建时间: {payload.get('_mailbox_locked_at', 'unknown')})")
                extra["mail_provider"] = mail_provider
                extra["mail_provider_locked"] = True
                extra["mail_provider_auto_fallback"] = False
            else:
                logger.log(f"[*] 使用指定邮箱服务: {mail_provider}")
                if "mail_provider_auto_fallback" not in extra:
                    extra["mail_provider_auto_fallback"] = False

        mailbox_proxy, mailbox_proxy_source = _resolve_mailbox_api_proxy(extra, resolved_proxy)
        if mailbox_proxy_source == "direct":
            logger.log("[邮箱代理] 邮箱 provider API 使用直连（不走注册代理）")
        elif mailbox_proxy_source == "registration":
            logger.log("[邮箱代理] 邮箱 provider API 使用注册代理")
        else:
            logger.log("[邮箱代理] 邮箱 provider API 使用独立邮箱代理")

        mailbox = create_mailbox(
            provider=mail_provider,
            extra=extra,
            proxy=mailbox_proxy,
        )

    platform_cls = get(platform_name)
    platform = platform_cls(config=config, mailbox=mailbox)
    if hasattr(platform, "set_logger"):
        platform.set_logger(logger.log)
    else:
        platform._log_fn = logger.log
    return platform


def _run_single_account_check(account_id: int, logger: TaskLogger | None = None) -> tuple[bool, dict[str, Any]]:
    with Session(engine) as session:
        model = session.get(AccountModel, account_id)
        if not model:
            raise ValueError("账号不存在")
        plugin = get(model.platform)(config=RegisterConfig())
        account = build_platform_account(session, model)

    valid = plugin.check_valid(account)
    with Session(engine) as session:
        model = session.get(AccountModel, account_id)
        if model:
            model.updated_at = _utcnow()
            current_graph = load_account_graphs(session, [account_id]).get(account_id, {})
            summary_updates = {"checked_at": _utcnow_iso(), "valid": bool(valid)}
            if hasattr(plugin, "get_last_check_overview"):
                summary_updates.update(plugin.get_last_check_overview() or {})
            lifecycle_status = None
            if valid:
                lifecycle_status = recover_lifecycle_status_for_valid_account(current_graph)
            patch_account_graph(
                session,
                model,
                lifecycle_status=lifecycle_status,
                summary_updates=summary_updates,
            )
            session.add(model)
            session.commit()

    result = {"account_id": account_id, "valid": bool(valid), "platform": account.platform, "email": account.email}
    if logger:
        logger.log(f"{account.email}: {'有效' if valid else '失效'}")
    return valid, result


def execute_task(task_id: str) -> None:
    with Session(engine) as session:
        task = session.get(TaskModel, task_id)
        if not task:
            return
        task_type = task.type
        payload = task.get_payload()

    logger = TaskLogger(task_id)
    logger.mark_running()

    if logger.is_cancel_requested():
        logger.finish(TASK_STATUS_CANCELLED, error="任务在启动后立即被取消")
        return

    handlers: dict[str, Callable[[dict[str, Any], TaskLogger], None]] = {
        TASK_TYPE_REGISTER: _execute_register_task,
        TASK_TYPE_ACCOUNT_CHECK: _execute_account_check_task,
        TASK_TYPE_ACCOUNT_CHECK_ALL: _execute_account_check_all_task,
        TASK_TYPE_ACCOUNT_TRIAL_CHECK_ALL: _execute_account_trial_check_all_task,
        TASK_TYPE_PLATFORM_ACTION: _execute_platform_action_task,
    }
    handler = handlers.get(task_type)
    if not handler:
        logger.finish(TASK_STATUS_FAILED, error=f"未知任务类型: {task_type}")
        return
    handler(payload, logger)


def _resolve_sms_provider_for_task(extra: dict[str, Any]) -> tuple[str, dict[str, Any]]:
    from infrastructure.provider_definitions_repository import ProviderDefinitionsRepository
    from infrastructure.provider_settings_repository import ProviderSettingsRepository

    settings_repo = ProviderSettingsRepository()
    definitions_repo = ProviderDefinitionsRepository()
    provider_key = str(
        extra.get("sms_provider")
        or extra.get("phone_provider")
        or settings_repo.get_default_provider_key("sms")
        or ""
    ).strip()
    if not provider_key:
        provider_key = "sms_activate" if extra.get("sms_activate_api_key") else ""
    definition = definitions_repo.get_by_key("sms", provider_key) if provider_key else None
    settings = settings_repo.resolve_runtime_settings("sms", provider_key, extra) if definition else dict(extra)
    return provider_key, settings


def _bool_config(value: Any, default: bool) -> bool:
    if value in (None, ""):
        return default
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() not in {"0", "false", "no", "off", "否"}


def _int_config(value: Any, default: int) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _is_retryable_registration_error(error: str) -> bool:
    text = str(error or "").lower()
    markers = (
        "mailbox domain",
        "mailbox_domain_or_identity_risk",
        "register_request_rejected",
        "failed to create account",
        "at risk",
        "20124",
        "040023",
        "打开 trae 注册页失败",
        "ns_error",
        "timeout",
        "timed out",
        "curl: (28)",
        "connection timed out",
        "tls connect error",
        "curl: (35)",
        "openssl_internal",
        "invalid library",
        "邮箱 provider",
        "mailbox provider",
        "获取邮箱失败",
        "创建邮箱失败",
        "failed to resolve",
        "nameresolutionerror",
        "send code 未确认成功",
        "未捕获到 send_code",
        "仍停留在注册页",
        "停留",
        "sign-up",
        # "cloud-ide jwt token",  # 已移除：Trae token 获取失败不应重试换邮箱
        # "未拿到 cloud-ide jwt token",  # 已移除：Trae token 获取失败不应重试换邮箱
    )
    hard_block_markers = (
        "访问被阻止",
        "access blocked",
        "请联系支持",
        "contact support",
    )
    if any(marker in text for marker in hard_block_markers):
        return False
    return any(marker in text for marker in markers)


def _email_domain(email: str) -> str:
    raw = str(email or "").strip().lower()
    if "@" not in raw:
        return ""
    return raw.rsplit("@", 1)[1].strip().strip(".")


def _classify_registration_error(error: str) -> tuple[str, str]:
    text = str(error or "")
    lower = text.lower()
    domain_markers = (
        "mailbox domain",
        "stable mailbox domains",
        "change to other stable mailbox",
        "邮箱域名",
        "邮箱后缀",
    )
    account_risk_markers = (
        "this account is at risk",
        "account is at risk",
        "at risk",
        "risk control",
        "风控",
        "账号风险",
        "自动化",
        "automation",
        "bot",
        "访问被阻止",
        "access blocked",
        "blocked",
        "请联系支持",
        "contact support",
        "terms of use",
        "can't create your account",
        "cannot create your account",
        "we can't create your account",
        "we cannot create your account",
    )
    if (
        "邮箱 provider" in text
        or "mailbox provider" in lower
        or "获取邮箱失败" in text
        or "get_email" in lower
        or "failed to get ip address" in lower
        or "创建邮箱失败" in text
    ):
        return (
            "mailbox_provider_unavailable",
            "邮箱 provider 自身不可用或创建邮箱阶段失败。依据: provider/get_email/创建邮箱/IP 初始化相关错误",
        )
    if "auth_session_invalid_state" in lower or "invalid_state" in lower or "session is no longer valid" in lower:
        return (
            "auth_session_invalid_state",
            "验证码已收到并提交，但目标平台 auth 会话状态失效。依据: validate_otp 返回 invalid_state/session no longer valid。",
        )
    if (
        "add-phone" in lower
        or "add_phone" in lower
        or "phone number required" in lower
        or "手机号验证" in text
        or "需要手机号" in text
    ):
        return (
            "phone_verification_required",
            "注册和邮箱验证码已通过，但 Codex OAuth 被目标平台要求补充手机号验证。依据: 页面进入 add-phone / Phone number required。",
        )
    if "当前注册浏览器 oauth 未完成" in lower or "codex oauth" in lower or "oauth 未完成" in lower:
        return (
            "oauth_session_completion_failure",
            "注册验证码、姓名和年龄已通过，失败发生在同一浏览器会话续接 Codex OAuth 获取 token 阶段。",
        )
    if "gptmail 未收到新邮件" in text or "mailbox did not receive new email" in lower:
        return (
            "mailbox_delivery_or_platform_send_failure",
            "GPTMail 在发码后始终没有看到任何新增邮件。依据: 邮箱列表总数未增长，说明更像是平台未投递、投递被拒收或 provider 域名收信能力问题，而不是验证码解析逻辑错误。",
        )
    if "gptmail 检测到新邮件但未提取到验证码" in text or "detected new mail but did not extract code" in lower:
        return (
            "otp_extraction_or_validation",
            "GPTMail 已经看到新增邮件，但正文中没有成功解析出验证码。依据: 邮件已到达 provider，失败点位于邮件正文提取或验证码格式匹配阶段。",
        )
    if 'identity_pattern_or_automation_risk' in lower:
        return (
            "account_or_automation_risk",
            "user/register 返回 400；证据显示前置 did/sentinel/signup 已通过，失败集中在 register 阶段，更像身份画像、邮箱别名模式或自动化特征触发拒绝。",
        )
    if 'server_business_validation_or_risk' in lower:
        return (
            "account_or_automation_risk",
            "user/register 返回 400；已确认请求到达服务端并被业务层拒绝，但当前证据仍不足以区分是协议状态缺失还是反滥用拦截。",
        )
    if 'mailbox_domain_risk' in lower and 'disposable_domain_signal' in lower:
        return (
            "mailbox_domain_risk",
            "user/register 返回 400；证据中包含 disposable_domain_signal，更接近邮箱域名/资源池信誉导致的服务端拒绝。",
        )
    if 'mailbox_domain_or_identity_risk' in lower:
        if 'trusted_domain:' in lower or 'plus_alias_localpart' in lower:
            return (
                "account_or_automation_risk",
                "user/register 返回 400；邮箱域名本身并非一次性高风险域，更像是邮箱别名/身份画像/自动化特征触发风控。",
            )
        if 'disposable_domain:' in lower:
            return (
                "mailbox_domain_risk",
                "user/register 返回 400，且协议层标记为 disposable_domain；更接近邮箱域名/资源池风控。",
            )
        return (
            "account_or_automation_risk",
            "user/register 返回 400，但当前证据不足以证明是纯邮箱域名问题，更可能是身份画像或自动化风控。",
        )
    if 'register_request_rejected' in lower:
        return (
            "account_or_automation_risk",
            "user/register 请求被服务端拒绝，但尚不能仅凭此断定为邮箱域名问题。",
        )
    if (
        any(marker in lower for marker in domain_markers)
        or (("20124" in lower or "040023" in lower) and "mailbox" in lower)
    ):
        return (
            "mailbox_domain_risk",
            "平台后端明确返回邮箱域名风险。依据: 'mailbox domain' 或 'stable mailbox domains'",
        )
    if "20124" in lower or "040023" in lower or any(marker in lower for marker in account_risk_markers):
        return (
            "account_or_automation_risk",
            "平台后端返回账号/环境风险，但没有明确指向邮箱域名。依据: 20124/040023 或 account/automation risk 文案",
        )
    if (
        "tls connect error" in lower
        or "curl: (35)" in lower
        or "openssl_internal" in lower
        or "ns_error" in lower
        or "timeout" in lower
        or "timed out" in lower
        or "curl: (28)" in lower
        or "net_interrupt" in lower
        or "net_error" in lower
    ):
        return (
            "proxy_or_network",
            "代理或网络链路失败。依据: TLS/curl/NS_ERROR/timeout 等网络错误",
        )
    if "send code" in lower or "send_code" in lower or "验证码输入框" in lower:
        return (
            "send_code_or_page_flow",
            "发码按钮、发码接口或页面状态未确认成功。依据: send_code/验证码输入框相关错误",
        )
    if "otp" in lower or "验证码" in lower or "code" in lower:
        return (
            "otp_extraction_or_validation",
            "验证码提取或提交阶段失败。依据: OTP/验证码/code 相关错误",
        )
    return ("unknown", "未命中已知分类，需要看平台返回体或页面截图")


def _format_registration_diagnosis(
    *,
    platform_name: str,
    category: str,
    evidence: str,
    attempted_emails: list[str],
    attempts: int,
) -> str:
    domains = []
    for email in attempted_emails:
        domain = _email_domain(email)
        if domain and domain not in domains:
            domains.append(domain)
    domain_text = ", ".join(domains) if domains else "未捕获到邮箱域名"
    if category == "mailbox_domain_risk":
        return (
            f"[根因] {platform_name} 注册失败根因: 邮箱域名被目标平台风控拒绝；"
            f"连续 {attempts} 次失败域名: {domain_text}；{evidence}。"
            "这不是验证码固定值、按钮点击或代理连通性问题；验证码已经获取并提交，失败发生在平台 Login/风控阶段。"
        )
    if category == "account_or_automation_risk":
        return (
            f"[根因] {platform_name} 注册失败根因: 平台账号/环境风控；"
            f"连续 {attempts} 次尝试域名: {domain_text}；{evidence}。"
            "该分类不能证明是邮箱域名问题，也不能证明是验证码问题；需要结合页面/接口返回中的具体文案判断。"
        )
    return (
        f"[根因] {platform_name} 注册失败分类: {category}；"
        f"尝试邮箱域名: {domain_text}；{evidence}"
    )


def _auto_followup_windsurf_payment(
    *,
    platform_name: str,
    payload: dict[str, Any],
    platform,
    account,
    logger: "TaskLogger",
) -> None:
    if platform_name != "windsurf":
        return
    executor_type = str(payload.get("executor_type", "") or "").strip()
    use_browser = executor_type in {"headless", "headed", "headed2"}
    if not use_browser:
        extra_cfg = dict(payload.get("extra") or {})
        if not _bool_config(extra_cfg.get("auto_payment_link"), True):
            return
    if not str(getattr(account, "password", "") or "").strip() and use_browser:
        logger.log("Windsurf 注册后自动升级已跳过: 账号缺少密码", level="error")
        return
    extra = dict(payload.get("extra") or {})
    turnstile_token = str(extra.get("turnstile_token") or "").strip()
    if use_browser:
        action_id = "payment_link_browser"
        params = {
            "timeout": _int_config(extra.get("windsurf_payment_timeout"), 240),
            "headless": "true" if _bool_config(extra.get("windsurf_payment_headless"), False) else "false",
            "payment_channel": "checkout",
        }
        if turnstile_token:
            params["turnstile_token"] = turnstile_token
    else:
        action_id = "payment_link"
        params = {}
        if turnstile_token:
            params["turnstile_token"] = turnstile_token
    logger.log("注册成功，开始自动生成 Windsurf Pro Trial Stripe 链接")
    try:
        result = platform.execute_action(action_id, account, params)
    except Exception as exc:
        message = f"Windsurf 注册后自动升级失败: {exc}"
        logger.record_error(message)
        logger.log(message, level="error")
        return
    if not result.get("ok"):
        message = f"Windsurf 注册后自动升级失败: {result.get('error') or 'unknown error'}"
        logger.record_error(message)
        logger.log(message, level="error")
        return
    data = dict(result.get("data") or {})
    if data:
        merged_extra = dict(getattr(account, "extra", {}) or {})
        merged_extra.update(data)
        account.extra = merged_extra
        save_account(account)
    cashier_url = str(data.get("cashier_url") or data.get("url") or "").strip()
    if cashier_url:
        logger.log(f"Windsurf 自动升级链接已生成: {cashier_url}")
        logger.add_cashier_url(cashier_url)


def _execute_register_task(payload: dict[str, Any], logger: TaskLogger) -> None:
    from core.proxy_pool import proxy_pool
    from core.registration.global_defaults import merge_registration_global_defaults

    count = max(int(payload.get("count", 1) or 1), 1)
    concurrency = min(max(int(payload.get("concurrency", 1) or 1), 1), count)
    platform_name = str(payload.get("platform", ""))
    executor_type = str(payload.get("executor_type") or "").strip().lower()
    if platform_name == "chatgpt" and executor_type in {"headed", "headed2"} and concurrency > 1:
        concurrency = 1
        logger.log("ChatGPT 可视浏览器模式已自动改为单并发：该流程使用同步浏览器实例，多开会触发 Playwright/Camoufox 事件循环冲突并互相抢页面状态。", level="warning")
    email = payload.get("email") or None
    password = payload.get("password") or None
    extra = dict(payload.get("extra") or {})
    global_config = ConfigRepository().get_flat()
    task_proxy = str(payload.get("proxy") or "").strip()
    extra_proxy = str(extra.get("proxy") or extra.get("default_proxy") or extra.get("global_proxy") or "").strip()
    global_proxy = str(
        global_config.get("default_proxy")
        or global_config.get("global_proxy")
        or global_config.get("proxy")
        or ""
    ).strip()
    proxy = task_proxy or extra_proxy or global_proxy or None
    proxy_source = "task" if task_proxy else ("extra" if extra_proxy else ("global" if global_proxy else "pool"))
    sms_provider_key, sms_settings = _resolve_sms_provider_for_task(extra)
    herosms_enabled = sms_provider_key == "herosms" and bool(str(sms_settings.get("herosms_api_key") or "").strip())
    hero_extra_max = max(_int_config(sms_settings.get("register_phone_extra_max"), 3), 0) if herosms_enabled else 0
    hero_reuse_to_max = _bool_config(sms_settings.get("register_reuse_phone_to_max"), True) if herosms_enabled else False
    target_success = count
    max_success = count + hero_extra_max if herosms_enabled and hero_reuse_to_max else count
    progress_total = max_success if herosms_enabled else count

    logger.set_progress(0, progress_total)
    if herosms_enabled:
        logger.log(
            f"HeroSMS 模式: 成功目标 {target_success}，失败自动补尝试，"
            f"号码仍可复用时最多额外成功 {hero_extra_max} 个"
        )

    try:
        get(platform_name)
    except Exception as exc:
        logger.log(f"致命错误: {exc}", level="error")
        logger.finish(TASK_STATUS_FAILED, error=str(exc))
        return

    success = 0
    errors: list[str] = []

    # 默认每个并发任务使用独立邮箱实例，避免邮箱层面的并发瓶颈。
    # 但在单账号多次重试时，应尽量复用同一个 mailbox 实例，
    # 避免首次已成功拿到邮箱、后续重试又重新抓号导致失败。

    def _do_one(index: int) -> bool | str:
        if logger.is_cancel_requested():
            return "__cancel_requested__"
        retry_extra = merge_registration_global_defaults(payload.get("extra") or {})
        per_account_attempts = max(_int_config(retry_extra.get("register_retry_attempts"), 3), 1)
        last_error = ""
        failure_categories: list[str] = []
        failure_evidence: list[str] = []
        attempted_emails: list[str] = []
        failed_proxies: set[str] = set()
        failed_mail_providers: list[str] = []
        shared_mailbox = None
        shared_mailbox_proxy = None
        for attempt in range(1, per_account_attempts + 1):
            if logger.is_cancel_requested():
                return "__cancel_requested__"
            resolved_proxy = proxy or proxy_pool.get_next(exclude=failed_proxies)
            resolved_proxy_source = proxy_source if proxy else "pool"
            if not resolved_proxy and failed_proxies:
                logger.log(
                    f"[代理检查] 本轮已跳过失败代理 {len(failed_proxies)} 个，但代理池没有更多可用代理",
                    level="warning",
                )
            mailbox_api_proxy, _mailbox_api_proxy_source = _resolve_mailbox_api_proxy(retry_extra, resolved_proxy)
            requested_mail_provider = str(
                payload.get("mail_provider")
                or (payload.get("extra") or {}).get("mail_provider")
                or retry_extra.get("mail_provider")
                or ""
            ).strip()
            shared_mailbox_provider = str(
                getattr(shared_mailbox, "provider_key", "") or ""
            ).strip() if shared_mailbox is not None else ""
            # 平台实例每次重建，但对单账号重试尽量复用首次成功创建的 mailbox。
            # 这样首次已拿到的邮箱地址不会因为后续重试再次抓首页而丢失。
            # 复用时必须同时满足：代理一致 + provider 一致；严禁跨 provider 复用旧 mailbox 实例。
            reuse_mailbox_allowed = not failure_categories or failure_categories[-1] not in {
                "mailbox_domain_risk",
                "account_or_automation_risk",
            }
            reused_mailbox = (
                shared_mailbox
                if (
                    reuse_mailbox_allowed
                    and shared_mailbox is not None
                    and shared_mailbox_proxy == mailbox_api_proxy
                    and (
                        not requested_mail_provider
                        or not shared_mailbox_provider
                        or shared_mailbox_provider == requested_mail_provider
                    )
                )
                else None
            )
            runtime_retry_extra: dict[str, Any] = {}
            provider_locked_for_task = (
                str(
                    (payload.get("extra") or {}).get("mail_provider_locked")
                    or payload.get("mail_provider_locked")
                    or ""
                ).strip().lower() in {"1", "true", "yes", "on"}
            ) or bool(payload.get("_mailbox_provider"))
            if failed_mail_providers and not provider_locked_for_task:
                runtime_retry_extra["mail_provider_avoid"] = [key for key in failed_mail_providers if key]
                runtime_retry_extra["mail_provider_auto_fallback"] = True
            runtime_payload = dict(payload)
            if runtime_retry_extra:
                runtime_payload["_runtime_retry_extra"] = runtime_retry_extra
            platform = _build_platform_instance(platform_name, runtime_payload, logger, resolved_proxy=resolved_proxy, shared_mailbox=reused_mailbox)
            if getattr(platform, 'mailbox', None) is not None and (shared_mailbox is None or reused_mailbox is None):
                shared_mailbox = getattr(platform, 'mailbox', None)
                shared_mailbox_proxy = mailbox_api_proxy
            try:
                try:
                    from platforms.kiro.global_keyerror_fix import apply_ultimate_fix
                    apply_ultimate_fix()
                    logger.log("  🛡️ sessionToken KeyError 保护已应用")
                except Exception as e:
                    logger.log(f"  ⚠️ 保护应用失败: {e}")

                logger.log(f"开始注册第 {index + 1}/{count} 个账号 (尝试 {attempt}/{per_account_attempts})")
                if resolved_proxy:
                    logger.log(f"使用代理[{resolved_proxy_source}]: {resolved_proxy}")

                try:
                    account = platform.register(email=email, password=password)
                except KeyError as e:
                    if 'sessionToken' in str(e):
                        logger.log(f"  🔍 捕获到 sessionToken KeyError: {e}")
                        logger.log("  🔧 返回安全的默认账号信息")
                        account = {
                            "email": email,
                            "password": password,
                            "name": "Kiro User",
                            "accessToken": "",
                            "sessionToken": "",
                            "success": False,
                            "error": "sessionToken KeyError 已处理"
                        }
                    else:
                        raise e

                save_account(account)
                _auto_followup_windsurf_payment(
                    platform_name=platform_name,
                    payload=payload,
                    platform=platform,
                    account=account,
                    logger=logger,
                )
                if resolved_proxy:
                    proxy_pool.report_success(resolved_proxy)
                logger.record_success()
                logger.log(f"✓ 注册成功: {account.email}")
                _save_task_log(platform_name, account.email, "success")
                _auto_upload_cpa(logger, account)
                _auto_push_any2api(logger, account)
                extra = dict(account.extra or {})
                overview = dict(extra.get("account_overview") or {})
                cashier_url = str(extra.get("cashier_url") or overview.get("cashier_url") or "")
                if cashier_url:
                    logger.log(f"  [升级链接] {cashier_url}")
                    logger.add_cashier_url(cashier_url)
                return True
            except Exception as exc:
                last_error = str(exc)
                category, evidence = _classify_registration_error(last_error)
                mark_proxy_failed = True
                if category == "mailbox_provider_unavailable" or any(marker in last_error for marker in (
                    "mailbox_domain_or_identity_risk",
                    "Failed to create account",
                    "invalid_request_error",
                )):
                    mark_proxy_failed = False
                if resolved_proxy and mark_proxy_failed:
                    proxy_pool.report_fail(resolved_proxy)
                    failed_proxies.add(resolved_proxy)
                current_email = str(getattr(platform, "_last_identity_email", "") or email or "").strip()
                if current_email and current_email not in attempted_emails:
                    attempted_emails.append(current_email)
                failure_categories.append(category)
                failure_evidence.append(evidence)
                logger.log(
                    f"[失败检查] attempt={attempt}/{per_account_attempts} "
                    f"category={category} email={current_email or '-'} evidence={evidence}",
                    level="warning",
                )
                if provider_locked_for_task and category == "mailbox_provider_unavailable":
                    logger.log(
                        "[邮箱重试] 当前任务已硬锁定 mailbox provider，且 provider 自身不可用；按任务规则直接失败，不再切换或重复重试",
                        level="warning",
                    )
                elif attempt < per_account_attempts and _is_retryable_registration_error(last_error):
                    logger.log(
                        f"⚠️ 可恢复注册失败，准备自动换邮箱/代理重试: {last_error}",
                        level="warning",
                    )
                    if category in {"mailbox_domain_risk", "account_or_automation_risk", "mailbox_provider_unavailable"}:
                        current_provider = ""
                        try:
                            current_provider = str(
                                (((getattr(getattr(platform, "_last_identity", None), "mailbox_account", None) or object()).extra or {}).get("mailbox_provider_key"))
                                or (((getattr(platform, "config", None) or object()).extra or {}).get("mail_provider"))
                                or ""
                            ).strip()
                        except Exception:
                            current_provider = ""
                        logger.log("[邮箱重试] 判定为邮箱服务/邮箱身份问题，丢弃当前 mailbox 实例，下一轮强制换新邮箱", level="warning")
                        if current_provider and current_provider not in failed_mail_providers:
                            failed_mail_providers.append(current_provider)
                            logger.log(f"[邮箱重试] 已降低当前邮箱 provider 优先级: {current_provider}", level="warning")
                        shared_mailbox = None
                        shared_mailbox_proxy = None
                    # 单账号重试默认保留首次创建成功的 mailbox。
                    # 但如果已经判断为邮箱域名/身份风控，就不能继续复用同一个邮箱实例，
                    # 否则下一轮只是在同一个高风险邮箱上重复失败。
                    continue
                dominant_category = failure_categories[-1] if failure_categories else "unknown"
                if failure_categories and all(item == "mailbox_domain_risk" for item in failure_categories):
                    dominant_category = "mailbox_domain_risk"
                diagnosis = _format_registration_diagnosis(
                    platform_name=platform_name,
                    category=dominant_category,
                    evidence=failure_evidence[-1] if failure_evidence else "",
                    attempted_emails=attempted_emails,
                    attempts=len(failure_categories) or attempt,
                )
                logger.log(diagnosis, level="error")
                logger.record_error(last_error)
                logger.log(f"✗ 注册失败: {last_error}", level="error")
                _save_task_log(platform_name, email or "", "failed", error=last_error)
                return last_error
        return last_error or "注册失败"

    try:
        submitted = 0
        completed = 0
        futures: dict[Any, int] = {}
        max_attempts = max(count if not herosms_enabled else max_success * 3, 1)

        def _hero_phone_alive() -> bool:
            if not (herosms_enabled and hero_reuse_to_max):
                return False
            try:
                from core.base_sms import is_herosms_phone_cache_alive
                alive, info = is_herosms_phone_cache_alive(sms_settings)
                if alive:
                    logger.log(
                        "HeroSMS 号码仍可复用: "
                        f"{str(info.get('phone_number') or '')[:5]}**** "
                        f"剩余 {int(info.get('remaining_seconds') or 0)} 秒，"
                        f"已成功 {int(info.get('use_count') or 0)} 次"
                    )
                return bool(alive)
            except Exception:
                return False

        def _should_submit_more() -> bool:
            if submitted >= max_attempts or logger.is_cancel_requested():
                return False
            if not herosms_enabled:
                return submitted < count
            if success + len(futures) >= max_success:
                return False
            if success < target_success:
                return True
            if success >= max_success:
                return False
            return _hero_phone_alive()

        with ThreadPoolExecutor(max_workers=concurrency) as pool:
            while _should_submit_more() and len(futures) < concurrency:
                futures[pool.submit(_do_one, submitted)] = submitted
                submitted += 1

            while futures:
                done, _ = wait(set(futures.keys()), return_when=FIRST_COMPLETED)
                for future in done:
                    futures.pop(future, None)
                    result = future.result()
                    completed += 1
                    if result is True:
                        success += 1
                    elif result != "__cancel_requested__":
                        errors.append(str(result))
                    logger.set_progress(min(success if herosms_enabled else completed, progress_total), progress_total)
                while _should_submit_more() and len(futures) < concurrency:
                    futures[pool.submit(_do_one, submitted)] = submitted
                    submitted += 1
                if logger.is_cancel_requested() and not futures:
                    break
    except Exception as exc:
        logger.log(f"致命错误: {exc}", level="error")
        logger.finish(TASK_STATUS_FAILED, error=str(exc))
        return

    if herosms_enabled:
        logger.set_result_data({
            "target_count": target_success,
            "attempts": submitted,
            "success": success,
            "fail": len(errors),
            "extra_success": max(0, success - target_success),
            "hero_sms_reuse": True,
        })
    summary = f"完成: 成功 {success} 个, 失败 {len(errors)} 个"
    logger.log(summary, event_type="summary")
    if logger.is_cancel_requested():
        logger.finish(TASK_STATUS_CANCELLED, error="任务已取消")
        return
    final_status = TASK_STATUS_FAILED if errors and success == 0 else TASK_STATUS_SUCCEEDED
    final_error = "" if final_status == TASK_STATUS_SUCCEEDED else errors[0]
    logger.finish(final_status, error=final_error)


def _execute_platform_action_task(payload: dict[str, Any], logger: TaskLogger) -> None:
    command_platform = str(payload.get("platform", ""))
    account_id = int(payload.get("account_id", 0) or 0)
    action_id = str(payload.get("action_id", ""))
    params = dict(payload.get("params") or {})
    runtime = PlatformRuntime()
    result = runtime.execute_action(
        type("Command", (), {
            "platform": command_platform,
            "account_id": account_id,
            "action_id": action_id,
            "params": params,
        })()
    )
    if not result.ok:
        logger.record_error(result.error)
        logger.finish(TASK_STATUS_FAILED, error=result.error)
        return
    logger.set_result_data(result.data)
    message = ""
    if isinstance(result.data, dict):
        message = str(result.data.get("message", "") or "")
    if message:
        logger.log(message, event_type="summary")
    logger.set_progress(1, 1)
    logger.finish(TASK_STATUS_SUCCEEDED)


def _execute_account_check_task(payload: dict[str, Any], logger: TaskLogger) -> None:
    account_id = int(payload.get("account_id", 0) or 0)
    if account_id <= 0:
        logger.finish(TASK_STATUS_FAILED, error="缺少 account_id")
        return
    try:
        _, result = _run_single_account_check(account_id, logger)
        logger.set_result_data(result)
        logger.set_progress(1, 1)
        logger.finish(TASK_STATUS_SUCCEEDED)
    except Exception as exc:
        logger.record_error(str(exc))
        logger.finish(TASK_STATUS_FAILED, error=str(exc))


def _execute_account_check_all_task(payload: dict[str, Any], logger: TaskLogger) -> None:
    platform = str(payload.get("platform", "") or "")
    limit = max(int(payload.get("limit", 50) or 50), 1)

    with Session(engine) as session:
        q = select(AccountModel)
        if platform:
            q = q.where(AccountModel.platform == platform)
        q = q.order_by(AccountModel.created_at.desc(), AccountModel.id.desc())
        accounts = session.exec(q.limit(limit)).all()

    total = len(accounts)
    logger.set_progress(0, total)
    if total == 0:
        logger.set_result_data({"valid": 0, "invalid": 0, "error": 0})
        logger.finish(TASK_STATUS_SUCCEEDED)
        return

    results = {"valid": 0, "invalid": 0, "error": 0}
    completed = 0
    for model in accounts:
        if logger.is_cancel_requested():
            logger.finish(TASK_STATUS_CANCELLED, error="任务已取消")
            return
        try:
            valid, _ = _run_single_account_check(int(model.id or 0), logger)
            if valid:
                results["valid"] += 1
            else:
                results["invalid"] += 1
        except Exception as exc:
            results["error"] += 1
            logger.record_error(str(exc))
            logger.log(f"{model.email}: 检测异常 {exc}", level="error")
        completed += 1
        logger.set_progress(completed, total)
    logger.set_result_data(results)
    logger.finish(TASK_STATUS_SUCCEEDED)


def _execute_account_trial_check_all_task(payload: dict[str, Any], logger: TaskLogger) -> None:
    platform = str(payload.get("platform", "") or "")
    concurrency = max(int(payload.get("concurrency", 8) or 8), 1)

    with Session(engine) as session:
        q = select(AccountModel)
        if platform:
            q = q.where(AccountModel.platform == platform)
        q = q.order_by(AccountModel.created_at.desc(), AccountModel.id.desc())
        accounts = session.exec(q).all()

    total = len(accounts)
    logger.set_progress(0, total)
    if total == 0:
        logger.set_result_data({
            "checked": 0,
            "eligible": 0,
            "ineligible": 0,
            "link_attempted": 0,
            "link_generated": 0,
            "error": 0,
            "concurrency": concurrency,
        })
        logger.finish(TASK_STATUS_SUCCEEDED)
        return

    results = {
        "checked": 0,
        "eligible": 0,
        "ineligible": 0,
        "link_attempted": 0,
        "link_generated": 0,
        "error": 0,
        "concurrency": concurrency,
    }
    progress_lock = threading.Lock()
    logger.log(
        f"开始并发检查 {total} 个账号的 Pro Trial 资格，并自动尝试为符合资格的账号生成链接（并发={concurrency}）"
    )
    logger.set_result_data(results.copy())

    def _do_one(model: AccountModel) -> None:
        if logger.is_cancel_requested():
            return
        runtime = PlatformRuntime()
        account_id = int(model.id or 0)
        email = str(model.email or account_id)
        logger.log(f"开始检查: {email}")
        local = {
            "checked": 0,
            "eligible": 0,
            "ineligible": 0,
            "link_attempted": 0,
            "link_generated": 0,
            "error": 0,
        }
        try:
            result = runtime.execute_action(
                type("Command", (), {
                    "platform": model.platform,
                    "account_id": account_id,
                    "action_id": "check_trial",
                    "params": {},
                })()
            )
            if result.ok:
                trial_eligible = bool(((result.data or {}) if isinstance(result.data, dict) else {}).get("trial_eligible"))
                local["checked"] = 1
                if trial_eligible:
                    local["eligible"] = 1
                    logger.log(f"{email}: 检查结果 eligible=true，开始自动尝试生成链接")
                    local["link_attempted"] = 1
                    link_result = runtime.execute_action(
                        type("Command", (), {
                            "platform": model.platform,
                            "account_id": account_id,
                            "action_id": "generate_link",
                            "params": {},
                        })()
                    )
                    if link_result.ok:
                        local["link_generated"] = 1
                        link_data = (link_result.data or {}) if isinstance(link_result.data, dict) else {}
                        cashier_url = str(
                            link_data.get("cashier_url")
                            or link_data.get("checkout_url")
                            or link_data.get("url")
                            or ""
                        ).strip()
                        if cashier_url:
                            logger.add_cashier_url(cashier_url)
                        logger.log(f"{email}: 链接生成成功")
                    else:
                        logger.record_error(link_result.error)
                        logger.log(f"{email}: 链接生成失败 {link_result.error}", level="warning")
                else:
                    local["ineligible"] = 1
                    logger.log(f"{email}: 检查结果 eligible=false")
            else:
                local["error"] = 1
                logger.record_error(result.error)
                logger.log(f"{email}: 资格检查失败 {result.error}", level="error")
        except Exception as exc:
            local["error"] = 1
            logger.record_error(str(exc))
            logger.log(f"{email}: 检查异常 {exc}", level="error")
        finally:
            with progress_lock:
                results["checked"] += local["checked"]
                results["eligible"] += local["eligible"]
                results["ineligible"] += local["ineligible"]
                results["link_attempted"] += local["link_attempted"]
                results["link_generated"] += local["link_generated"]
                results["error"] += local["error"]
                completed = results["checked"] + results["error"]
                logger.set_progress(completed, total)
                logger.set_result_data(results.copy())
                logger.log(
                    f"进度 {completed}/{total} · Pro Trial 资格账号 {results['eligible']} · 已尝试生成链接 {results['link_attempted']} · 生成成功 {results['link_generated']} · 失败 {results['error']}"
                )

    futures: dict[Any, AccountModel] = {}
    with ThreadPoolExecutor(max_workers=concurrency) as pool:
        account_iter = iter(accounts)
        while len(futures) < concurrency:
            try:
                model = next(account_iter)
            except StopIteration:
                break
            futures[pool.submit(_do_one, model)] = model

        while futures:
            if logger.is_cancel_requested():
                for future in futures:
                    future.cancel()
                logger.finish(TASK_STATUS_CANCELLED, error="任务已取消")
                return
            done, _ = wait(set(futures.keys()), return_when=FIRST_COMPLETED)
            for future in done:
                futures.pop(future, None)
                future.result()
                try:
                    model = next(account_iter)
                except StopIteration:
                    continue
                futures[pool.submit(_do_one, model)] = model

    logger.log(
        f"全部检查完成 {results['checked']}/{total} · Pro Trial 资格账号 {results['eligible']} 个 · 自动生成链接成功 {results['link_generated']} 个 · 失败 {results['error']} 个"
    )
    logger.set_result_data(results.copy())
    logger.finish(TASK_STATUS_SUCCEEDED)
