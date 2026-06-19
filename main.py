import os
import sys
import time
import platform
import shutil
from pathlib import Path
from contextlib import asynccontextmanager

# ── 修复 Git Bash / WSL 环境下 platform.machine() 返回空字符串的问题 ──
# camoufox 依赖 platform.machine() 判断架构，在某些 shell 环境中会返回 ""
# 这里通过 PROCESSOR_ARCHITECTURE 环境变量兜底修复
if not platform.machine():
    _proc_arch = os.environ.get("PROCESSOR_ARCHITECTURE", "").upper()
    _arch_map = {"AMD64": "AMD64", "X86": "X86", "ARM64": "ARM64", "IA64": "AMD64"}
    _fixed_arch = _arch_map.get(_proc_arch, "AMD64")  # 默认 AMD64
    os.environ.setdefault("PROCESSOR_ARCHITECTURE", _fixed_arch)
    # 猴子补丁修复 platform.machine
    _original_machine = platform.machine
    platform.machine = lambda: _fixed_arch

# ── 修复 NODE_OPTIONS 污染问题 ──
# Clash/某些代理软件会注入 NODE_OPTIONS=--use-system-ca
# Playwright 的 Node.js 不支持此参数，会导致 Camoufox/Playwright 启动失败
# 错误表现：'Camoufox' object has no attribute '_playwright'
_node_options = os.environ.get("NODE_OPTIONS", "")
if "--use-system-ca" in _node_options:
    _cleaned = " ".join(
        opt for opt in _node_options.split()
        if opt != "--use-system-ca"
    ).strip()
    if _cleaned:
        os.environ["NODE_OPTIONS"] = _cleaned
    else:
        del os.environ["NODE_OPTIONS"]

# ── 修复 curl_cffi 在 Windows + 非 ASCII 项目路径下读取 certifi cacert.pem 失败的问题 ──
# 现象：curl: (77) error setting certificate verify locations
# 根因通常是虚拟环境位于中文目录，libcurl 对 CAfile 路径兼容性较差。
# 方案：把 certifi 根证书复制到 ASCII 路径，再统一指向该路径。
try:
    import certifi

    _source_ca = Path(certifi.where())
    _ascii_ca = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local")) / "any-auto-register" / "certs" / "cacert.pem"
    _ascii_ca.parent.mkdir(parents=True, exist_ok=True)
    if (not _ascii_ca.exists()) or _ascii_ca.stat().st_size != _source_ca.stat().st_size:
        shutil.copyfile(_source_ca, _ascii_ca)
    _ascii_ca_str = str(_ascii_ca)
    os.environ["SSL_CERT_FILE"] = _ascii_ca_str
    os.environ["REQUESTS_CA_BUNDLE"] = _ascii_ca_str
    os.environ["CURL_CA_BUNDLE"] = _ascii_ca_str
except Exception as _ca_exc:
    print(f"[WARN] 初始化 ASCII 证书路径失败: {_ca_exc}")

# 把 stdout/stderr 强制成 utf-8（Windows 中文版默认是 gbk，碰到 ✗ ✓ 等
# 非 GBK 字符会抛 UnicodeEncodeError 让进程崩溃）。errors="replace" 双保险，
# 任何编码失败的字符替换成 ? 而不是抛错。
# 同时设置 PYTHONUTF8 环境变量，确保子进程也使用 UTF-8。
os.environ.setdefault("PYTHONUTF8", "1")
for _stream in (sys.stdout, sys.stderr):
    if _stream is not None and hasattr(_stream, "reconfigure"):
        try:
            _stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass
# 兜底：如果 reconfigure 不可用（PyInstaller 某些版本），用 wrapper 包一层
if sys.stdout is not None and getattr(sys.stdout, "encoding", "").lower() not in ("utf-8", "utf8"):
    try:
        import io
        sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace", line_buffering=True)
    except Exception:
        pass
if sys.stderr is not None and getattr(sys.stderr, "encoding", "").lower() not in ("utf-8", "utf8"):
    try:
        import io
        sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8", errors="replace", line_buffering=True)
    except Exception:
        pass

# ── Camoufox addon 验证补丁 ──
# Camoufox 需要 ublock_origin addon，但 GFW 阻断下载。跳过验证。
import camoufox.utils as _cu
_cu.confirm_paths = lambda paths: None

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles

# PyInstaller 静态分析钩子 — 让 modulefinder 跟踪到 Solver 子进程依赖（quart 等）
# 不会在运行时执行，只是给 PyInstaller 看
if False:  # pragma: no cover
    import services.turnstile_solver.api_solver  # noqa: F401
    import quart  # noqa: F401
    import patchright  # noqa: F401
    import rich  # noqa: F401

from api.account_checks import router as account_checks_router
from api.accounts import router as accounts_router
from api.actions import router as actions_router
from api.auth import router as auth_router
from api.config import router as config_router
from core.auth import AuthMiddleware
from api.health import router as health_router
from api.lifecycle import router as lifecycle_router
from api.platform_capabilities import router as platform_capabilities_router
from api.platforms import router as platforms_router
from api.provider_definitions import router as provider_definitions_router
from api.provider_settings import router as provider_settings_router
from api.proxies import router as proxies_router
from api.sms import router as sms_router
from api.stats import router as stats_router
from api.system import router as system_router
from api.task_commands import router as task_commands_router
from api.task_logs import router as task_logs_router
from api.tasks import router as tasks_router
from core.db import init_db
from core.registry import load_all
from providers.registry import load_all as load_providers


@asynccontextmanager
async def lifespan(app: FastAPI):
    startup_started_at = time.perf_counter()

    phase_started_at = time.perf_counter()
    init_db()
    print(f"[Startup] init_db 耗时 {time.perf_counter() - phase_started_at:.2f}s")

    phase_started_at = time.perf_counter()
    load_all()
    print(f"[Startup] load_all 耗时 {time.perf_counter() - phase_started_at:.2f}s")

    phase_started_at = time.perf_counter()
    load_providers()
    print(f"[Startup] load_providers 耗时 {time.perf_counter() - phase_started_at:.2f}s")

    print("[OK] 数据库初始化完成")
    from core.registry import list_platforms
    print(f"[OK] 已加载平台: {[p['name'] for p in list_platforms()]}")
    from core.scheduler import scheduler
    scheduler.start()
    from services.task_runtime import task_runtime
    task_runtime.start()
    from services.solver_manager import start_async
    start_async()
    print(f"[Startup] 基础服务启动耗时 {time.perf_counter() - startup_started_at:.2f}s")

    lifecycle_disabled = os.environ.get("ACCOUNT_MANAGER_DISABLE_LIFECYCLE", "").strip().lower() in {
        "1", "true", "yes", "on"
    }
    if lifecycle_disabled:
        print("[LifecycleManager] 已按环境变量禁用启动期自动巡检")
    else:
        from core.lifecycle import lifecycle_manager
        lifecycle_manager.start()
    yield
    from core.lifecycle import lifecycle_manager as _lifecycle_manager
    _lifecycle_manager.stop()
    from core.scheduler import scheduler as _scheduler
    _scheduler.stop()
    from services.task_runtime import task_runtime as _task_runtime
    _task_runtime.stop()
    from services.solver_manager import stop
    stop()


app = FastAPI(title="Account Manager", version="2.0.0", lifespan=lifespan)

app.add_middleware(AuthMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(accounts_router, prefix="/api")
app.include_router(account_checks_router, prefix="/api")
app.include_router(actions_router, prefix="/api")
app.include_router(auth_router, prefix="/api")
app.include_router(config_router, prefix="/api")
app.include_router(health_router, prefix="/api")
app.include_router(lifecycle_router, prefix="/api")
app.include_router(platforms_router, prefix="/api")
app.include_router(platform_capabilities_router, prefix="/api")
app.include_router(provider_definitions_router, prefix="/api")
app.include_router(provider_settings_router, prefix="/api")
app.include_router(proxies_router, prefix="/api")
app.include_router(sms_router, prefix="/api")
app.include_router(stats_router, prefix="/api")
app.include_router(tasks_router, prefix="/api")
app.include_router(task_commands_router, prefix="/api")
app.include_router(task_logs_router, prefix="/api")
app.include_router(system_router, prefix="/api")


_static_dir = os.path.join(os.path.dirname(__file__), "static")
# 始终注册 SPA fallback 路由，不依赖启动时 static/ 目录是否存在
# 如果 static/ 目录不存在或 index.html 不存在，请求时会动态检测并返回 404
if os.path.isdir(os.path.join(_static_dir, "assets")):
    app.mount("/assets", StaticFiles(directory=os.path.join(_static_dir, "assets")), name="assets")


@app.get("/{full_path:path}", include_in_schema=False)
def spa_fallback(full_path: str):
    index_path = os.path.join(_static_dir, "index.html")
    if os.path.isfile(index_path):
        return FileResponse(index_path)
    # static/index.html 不存在时返回 200 的友好提示页，避免 FastAPI 默认 JSON 404
    return HTMLResponse(
        content="<html><body style='font-family:sans-serif;padding:40px'><h2>前端未构建</h2><p>请先运行 <code>cd frontend && npm run build</code> 构建前端。</p></body></html>",
        status_code=200,
    )


if __name__ == "__main__":
    import sys
    import uvicorn

    # 当 backend 被自己以 --solver 参数 spawn 时（PyInstaller 打包模式），
    # 不启动 FastAPI 主服务，而是作为 Turnstile Solver 子进程运行
    if len(sys.argv) > 1 and sys.argv[1] == "--solver":
        sys.argv = [sys.argv[0]] + sys.argv[2:]  # 把 --solver 摘掉，让 argparse 看到剩余参数
        from services.turnstile_solver.start import main as solver_main
        solver_main()
        sys.exit(0)

    port = int(os.environ.get("PORT", "8000"))
    print(f"[Runtime] frontend.localhost=http://localhost:{port}")
    print(f"[Runtime] frontend.loopback=http://127.0.0.1:{port}")
    uvicorn.run(app, host="0.0.0.0", port=port)
