# Any-Auto-Register 全平台注册 — 新会话完整指南

## 项目路径
```
E:\API获取工具\auto-register-tools\any-auto-register\
```

## 运行命令
```bash
.venv\Scripts\python.exe -u run_headed/runner_base.py --platform <平台名>
# 可加 --proxy 参数
```

---

## 🔴 三个致命Bug及修复 (必须知道)

### Bug1: 验证码提取 — 预标记邮件ID导致跳过新邮件
- **文件**: `run_headed/outlook_email.py` 第112-116行 `mark_send_time()`
- **旧代码**: 调用 `_fetch_all_msgs(top=50)` 把所有邮件ID加入 `_known` 集合
- **问题**: Grok验证邮件在Send Code前已到达(01:23 UTC),其ID被标记为"已知",wait_for_code跳过它
- **修复**: mark_send_time 只记录时间戳,不预标记任何ID
- **验证**: 用FlowPilot hotmail_helper(:17373)直接查inbox,发现Grok邮件在 `01:23` 和 `01:33` UTC

### Bug2: 验证码正则 — Grok用字母数字格式 `PSN-N7W` 不是6位数字
- **文件**: `run_headed/outlook_email.py` `_extract_code()` 函数
- **旧代码**: 只匹配 `\b(\d{6})\b` (纯数字)
- **问题**: Grok confirmation code 格式 `XXX-XXX` (如 VJG-GY1, 53R-CUF)
- **修复**: 新增 `\b([A-Z0-9]{3}-[A-Z0-9]{3})\b` 匹配,后改为去除横线(如VJGGY1)填入
- **验证**: Grok运行中4秒成功提取 `VJG-GY1` → `VJGGY1`

### Bug3: 卡死检测误杀 — os._exit 太激进
- **文件**: `run_headed/logger.py` 第62-70行
- **旧代码**: 30秒无logger输出→ `os._exit(1)` 直接杀进程
- **问题**: Outlook轮询用print()输出不让logger更新 _last_log_time,导致误杀
- **修复1**: 死锁只告警不杀 (改为仅 `self._log("DEADLOCK", ...)`)
- **修复2**: 死锁检测从30s增加到45s
- **修复3**: outlook_email.py 每次检查都print

---

## 🔧 关键技术栈

### 浏览器
- Camoufox v0.4.11: 530MB二进制已下载 `%LOCALAPPDATA%\camoufox\camoufox\Cache\`
- **addon验证bug**: UBO addon下载失败→ monkey-patch `camoufox.utils.confirm_paths = lambda p: None`
  - 在 `runner_base.py` 第16-17行 `import camoufox.utils as _cu; _cu.confirm_paths = lambda paths: None`
- **Playwright回退**: `playwright_wrapper.py` — 用真实Chrome `executable_path="C:\Users\XZXyuan\AppData\Local\Google\Chrome\Application\chrome.exe"`
- Edge也被Grok检测到: `C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe`

### 邮箱
- 139个Outlook账号在 `E:\API获取工具\批量注册邮箱\已经使用\`
- 格式: `email----password----client_id(14d82eec...)----refresh_token(M.C...`
- 借鉴FlowPilot: 多Token端点(consumers+common),Graph API三端点(/me/messages+inbox+junkemail)
- 邮箱轮换: runner_base.py 第84行 `oe._IDX = (oe._IDX + 30)` 强制每次新邮箱
- **avery0408被部分平台限流** — Trae不发验证码到此邮箱

### Turnstile
- 成功案例: OpenBlockLabs的 `_click_turnstile_in_iframe` (browser_register.py 第104-173行)
- 失败: Tavily _solve_turnstile 返回假token被拒
- Grok: DrissionPage Turnstile元素失效 (页面刷新导致引用失效)
- 解决方向: 真实Chrome + CDP + all_frames + world:MAIN

---

## 📊 平台状态总览

| 平台 | 文件 | 状态 | 阻碍 |
|------|------|------|------|
| **OpenBlockLabs** | platforms/openblocklabs/browser_register.py | ✅ 77秒成功 | - |
| **Grok** | platforms/grok/browser_register_v2.py | 🔄 验证码OK | Turnstile人机特征 |
| **Trae** | platforms/trae/browser_register.py | ❌ | avery0408被限流→换邮箱 |
| **Windsurf** | platforms/windsurf/browser_register.py | ❌ | 页面导航超时 |
| **Tavily** | platforms/tavily/browser_register.py | ❌ | Turnstile假token |
| **Blink** | platforms/blink/ | ⏳ | 协议模式 |
| **Cerebras** | platforms/cerebras/ | ⏳ | 协议模式 |
| **Kiro** | platforms/kiro/ | ⏳ | Playwright |
| **ChatGPT** | platforms/chatgpt/ | ⏳ | 复杂 |
| **Cursor** | platforms/cursor/ | ⏳ | 手机验证 |

---

## 📁 创建的运行框架文件

```
run_headed/
├── runner_base.py      # 主入口, argparse, 平台路由, 邮箱强制轮换
├── outlook_email.py    # Outlook验证码提取 (借鉴FlowPilot/ngrok/ZO)
├── playwright_wrapper.py # Camoufox→Playwright回退+真实Chrome
├── logger.py           # 增强日志+卡死检测
├── temp_email.py       # 临时邮箱(Guerrilla Mail,备用)
├── capture_wrapper.py  # 页面状态捕获
├── debug_email.py      # 诊断脚本
├── debug_email2.py     # 诊断脚本2
├── debug_filter.py     # 时间过滤诊断
├── deep_check.py       # 深度邮箱检查
├── test_outlook.py     # Outlook测试
├── test_camoufox.py    # Camoufox测试
├── test_fp_mail.py     # FlowPilot邮件测试
├── logs/               # 日志目录
└── screenshots/        # 截图目录
```

## 运行监控要点
1. 每次运行后用 `read_file` 读 `run_headed/logs/latest.txt` 查看状态
2. 卡死检测: 45秒无logger输出→告警
3. 邮箱轮询: 每3秒检查,每次print,每3次详细统计
4. **Grok Turnstile循环**: 检测到 `[!] 获取 Turnstile token 超时` → 立即杀进程优化
5. **验证码超时**: 300秒无新邮件→自动退出

## 关键词 (新会话直接引用)
`SESSION_SUMMARY.md` `runner_base.py` `outlook_email.py` `mark_send_time` 
`PSN-N7W alphanumeric验证码` `camoufox.utils.confirm_paths monkey-patch` 
`executable_path Chrome` `Turnstile CDP` `_IDX+30强制轮换邮箱`
`FlowPilot hotmail_helper :17373` `avery0408被限流`
`Grok DrissionPage人机特征` `OpenBlockLabs _click_turnstile_in_iframe`
