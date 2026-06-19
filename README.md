# Any Auto Register - 全平台 AI 账号自动注册系统

> 支持 11 个 AI 平台的可视化/协议双模自动注册 · 插件化架构 · 桌面版一键启动

## 项目结构

```
any-auto-register/
├── main.py                 # FastAPI 入口 (uvicorn)
├── requirements.txt        # Python 依赖
├── api/                    # HTTP 路由层 (18个路由模块)
├── application/            # 应用服务层
├── core/                   # 核心引擎
│   ├── base_platform.py    # 平台基类
│   ├── base_mailbox.py     # 邮箱服务基类
│   ├── base_captcha.py     # 验证码服务基类
│   ├── base_sms.py         # 接码服务基类
│   ├── registration/       # 注册流程编排
│   ├── proxy_pool.py       # 代理池管理
│   ├── registry.py         # 平台插件注册表
│   └── scheduler.py        # 定时任务引擎
├── platforms/              # 平台插件 (11个平台)
│   ├── chatgpt/            # ChatGPT (浏览器/协议)
│   ├── cursor/             # Cursor (浏览器/协议/手机验证)
│   ├── kiro/               # Kiro (Playwright浏览器/AWS注册)
│   ├── grok/               # Grok (DrissionPage浏览器/Turnstile)
│   ├── windsurf/           # Windsurf (Playwright浏览器/协议)
│   ├── trae/               # Trae.ai (Camoufox浏览器/协议)
│   ├── tavily/             # Tavily (浏览器/协议/Turnstile)
│   ├── blink/              # Blink.new (协议Magic Link)
│   ├── cerebras/           # Cerebras (仅协议)
│   ├── openblocklabs/      # OpenBlockLabs (浏览器/协议)
│   └── anything/           # 通用适配器
├── providers/              # 服务提供商插件
│   ├── mailbox/            # 邮箱服务 (9种)
│   ├── captcha/            # 验证码服务
│   ├── sms/                # 接码服务
│   └── proxy/              # 代理服务驱动
├── services/               # 后台服务
├── frontend/               # React + TypeScript 前端
├── electron/               # Electron 桌面端封装
├── tests/                  # Pytest 单元测试 (19个测试)
├── scripts/                # 工具脚本
│   └── smoke.py            # API 冒烟测试
├── run_headed/             # 独立可视浏览器运行脚本
│   ├── run_runner.py       # 通用运行框架
│   └── run_{platform}.py   # 各平台独立运行器
└── data/                   # 运行时数据 (SQLite/JSON)
```

## 平台支持矩阵

| 平台 | 协议模式 | 浏览器模式 | 验证码 | 邮箱方式 | 特殊要求 |
|------|---------|-----------|--------|---------|---------|
| ChatGPT | ✅ | ✅ | Turnstile | 邮箱验证码 | - |
| Cursor | ✅ | ✅ | Turnstile | 邮箱+手机 | SMS接码 |
| Kiro | ✅ | ✅ (Playwright) | AWS Captcha | 邮箱验证码 | AWS Builder ID |
| Grok | ✅ | ✅ (DrissionPage) | Turnstile | 邮箱验证码 | - |
| Windsurf | ✅ | ✅ (Playwright) | Turnstile | 邮箱验证码 | Stripe支付可选 |
| Trae.ai | ✅ | ✅ (Camoufox) | - | 邮箱验证码 | 本地OAuth回调 |
| Tavily | ✅ | ✅ (Camoufox) | Turnstile | 邮箱验证码 | - |
| Blink.new | ✅ | - | - | Magic Link | Firebase认证 |
| Cerebras | ✅ | - | - | OTP邮件 | Stytch认证 |
| OpenBlockLabs | ✅ | ✅ (Camoufox) | - | 邮箱验证码 | - |
| Anything | ✅ | - | - | 通用 | - |

## 快速开始

### 环境要求
- Python 3.12+
- Node.js 18+ (前端需要)
- Playwright / Camoufox (浏览器模式需要)

### Windows 一键安装
```bat
setup_windows.bat
```

### 手动安装
```bash
# 创建虚拟环境
python -m venv .venv
.venv\Scripts\activate

# 安装依赖
pip install -r requirements.txt

# 安装浏览器 (可选)
python -m playwright install chromium
python -m camoufox fetch

# 构建前端
cd frontend && npm install && npm run build && cd ..

# 启动服务
python -m uvicorn main:app --host 0.0.0.0 --port 8000
```

### 独立运行可视浏览器注册

```bash
# 运行单个平台的浏览器注册流程 (带详细日志)
python run_headed/run_runner.py --platform openblocklabs

# 使用代理运行
python run_headed/run_runner.py --platform grok --proxy http://user:pass@ip:port

# 指定测试邮箱
python run_headed/run_runner.py --platform trae --email test@example.com --password mypassword
```

## 运行日志说明

后台日志分5个级别:

- **[INFO]** 正常流程步骤
- **[STEP]** 关键操作节点 (页面跳转、表单填写)
- **[WAIT]** 等待操作 (邮箱验证码、页面加载)
- **[ERROR]** 错误详情 (含堆栈、网页状态)
- **[CAPTURE]** 网页快照保存 (错误时自动截图)

卡死检测: 超过30秒无新日志自动终止运行，保存当前页面截图用于分析。

## 运行状态

最后测试时间: 2026-06-15

| 平台 | 可视浏览器 | 协议模式 | 状态 |
|------|-----------|---------|------|
| openblocklabs | 待测试 | - | ⏳ |
| trae | 待测试 | - | ⏳ |
| windsurf | 待测试 | - | ⏳ |
| tavily | 待测试 | - | ⏳ |
| grok | 待测试 | - | ⏳ |
| blink | - | 待测试 | ⏳ |
| cerebras | - | 待测试 | ⏳ |
| kiro | 待测试 | - | ⏳ |
| chatgpt | 待测试 | - | ⏳ |
| cursor | 待测试 | - | ⏳ |

## 注意事项

1. 浏览器模式需要安装 Playwright 或 Camoufox
2. 部分平台 (Cursor) 需要手机接码服务
3. 代理质量直接影响注册成功率
4. 邮箱域名质量影响验证码到达率
5. `_backup/` 目录存放历史变体文件，不影响运行
