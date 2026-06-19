# Any-Auto-Register 全平台浏览器注册流程验证计划

## 项目概况
- 13个平台: chatgpt, cursor, kiro, grok, windsurf, trae, tavily, blink, cerebras, openblocklabs, anything
- 其中 **browser_register.py** 可见浏览器模式: trae, windsurf, grok, kiro, openblocklabs, chatgpt, cursor, tavily, blink
- 仅协议模式: cerebras, anything
- 协议+浏览器模式: chatgpt, cursor, kiro, grok

## Phase 1: 清理与整理 ✅

### 1.1 清理重复/备份文件
- platforms/grok/: 保留 browser_register_optimized.py, 移动 browser_register.py/v2/fixed 到 _backup
- platforms/cerebras/: 保留 core.py, 移动 core_enhanced/core_fixed/core_ultimate/core_enhanced_v2 到 _backup
- platforms/kiro/: 移动 drission_worker_backup 到 _backup
- 根目录: 移动 kiro_core_original.py, kiro_hybrid_solution.py, kiro_pure_enhanced.py, kiro_tes_enhanced.py 到 _backup

### 1.2 清理 __pycache__
- 删除所有 __pycache__ 目录

### 1.3 测试文件整理
- tests/ 目录下的19个pytest文件保留
- 添加 conftest.py 配置说明

## Phase 2: README.md 编写 ✅

## Phase 3: 逐个平台可视浏览器注册流程实跑

### 平台列表(按复杂度排序):
1. **openblocklabs** - 无验证码, 最简单
2. **blink** - magic link 注册, 无密码
3. **tavily** - Microsoft OAuth 登录
4. **trae** - 邮箱验证码 + 本地授权回调
5. **windsurf** - Turnstile验证码 + Stripe支付
6. **grok** - Turnstile验证码
7. **kiro** - 复杂验证流程
8. **chatgpt** - 最复杂(165KB代码)
9. **cursor** - 需要手机验证
10. **cerebras** - 仅协议模式(跳过浏览器)
11. **anything** - 通用适配器(跳过)

### 执行流程(每平台):
1. 创建独立运行脚本 run_{platform}_headed.py
2. 启动脚本，监控后台日志
3. 遇到阻碍→停止→逆向分析→截取网页内容→优化→重新运行
4. 卡死检测: 超30秒无日志输出→自动终止
5. 详细日志: 每步操作、错误堆栈、网页快照

### 日志优化目标:
- ✓ 每步操作时间戳
- ✓ 网页标题/URL变化记录
- ✓ 元素查找超时详情
- ✓ 验证码处理状态
- ✓ 网络请求拦截日志
- ✓ 错误时自动截图保存
- ✓ 卡死自动检测与终止
