"""启动本地 Turnstile Solver 服务"""
import sys
import os

# Windows/重定向环境下强制使用 UTF-8，避免欢迎文本/日志中的 Unicode 字符导致启动失败
for _stream in (getattr(sys, 'stdout', None), getattr(sys, 'stderr', None)):
    try:
        if _stream and hasattr(_stream, 'reconfigure'):
            _stream.reconfigure(encoding='utf-8', errors='replace')
    except Exception:
        pass

# ── Camoufox addon 验证补丁 ──
import camoufox.utils as _cu
_cu.confirm_paths = lambda paths: None

# 兼容直接以脚本方式运行（python services/turnstile_solver/start.py）
# 需要同时把项目根目录和当前目录加入 sys.path：
# - 项目根目录：保证 `from services.turnstile_solver...` 可用
# - 当前目录：保证回退到 `from api_solver ...` 时可用
CURRENT_DIR = os.path.dirname(__file__)
PROJECT_ROOT = os.path.abspath(os.path.join(CURRENT_DIR, "..", ".."))
for p in [PROJECT_ROOT, CURRENT_DIR]:
    if p not in sys.path:
        sys.path.insert(0, p)

try:
    # 优先走绝对 import — 让 PyInstaller 能跟踪到 api_solver
    from services.turnstile_solver.api_solver import create_app, parse_args
except ImportError:
    from api_solver import create_app, parse_args


def main():
    args = parse_args()
    app = create_app(
        headless=not args.no_headless,
        useragent=args.useragent,
        debug=args.debug,
        browser_type=args.browser_type,
        thread=args.thread,
        proxy_support=args.proxy,
        use_random_config=args.random,
        browser_name=args.browser,
        browser_version=args.version,
    )
    app.run(host=args.host, port=int(args.port))


if __name__ == "__main__":
    main()
