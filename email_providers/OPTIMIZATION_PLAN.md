# 邮箱自动注册优化方案

## 优先级 1: 修复可快速解决的问题

### 1.1 更新新浪/搜狐注册 URL
- 新浪: `https://mail.sina.com.cn/register/regmail.php`
- 搜狐: `https://m.mail.sohu.com/register` 或 `https://passport.sohu.com/web/signup.jsp`

### 1.2 修复 AOL - 使用简化版 URL
- `https://login.aol.com/account/create?specId=usernameregsimplified`
- 配合代理 + Camoufox

### 1.3 Playwright fill() force 模式
- 所有提供商统一使用 `page.locator(sel).fill(val, force=True)` 替代 JS evaluate
- 或在 base 类中实现自动降级: 先尝试 Playwright fill，失败则用 JS evaluate

## 优先级 2: 反检测优化

### 2.1 切换到 Camoufox
- 项目已有 `camoufox>=0.4.0` 依赖
- 对 Zoho、AOL 等有反机器人的站点，用 Camoufox 替代 Chromium
- 代码修改: `_init_browser()` 中根据提供商选择浏览器引擎

### 2.2 使用 Patchright
- 项目已有 `patchright>=1.0.0` 依赖
- Patchright 是 Playwright 的反检测补丁，自动移除自动化特征

### 2.3 人类行为模拟
- 随机延迟 (300-800ms) 在每次输入之间
- 模拟鼠标移动到元素再点击
- 随机滚动页面

## 优先级 3: 验证码解决

### 3.1 集成 NopeCHA（免费）
```python
# 安装: pip install nopecha
# 配置: 在 provider_settings 中设置 nopecha_api_key
```

### 3.2 使用本地 Solver
- 项目已有 `services/turnstile_solver/` 基于 Camoufox
- 支持 Turnstile 和部分 hCaptcha

### 3.3 2Captcha/CapSolver 集成
- 项目已有 `providers/captcha/` 支持 2Captcha
- hCaptcha 成本: ~$3/1000 次

## 优先级 4: 代理优化

### 4.1 分区域代理
- 国内站点 (163/QQ/Sina/Sohu): 直连
- 海外站点 (Proton/GMX/AOL/Zoho): 美国/欧洲节点
- 俄罗斯站点 (Yandex/Mail.ru): 俄罗斯节点
- 韩国站点 (Naver/Kakao): 韩国节点

### 4.2 代理健康检查
- 在 heartbeat 中增加代理连通性检测
- 自动切换失效代理

## 优先级 5: 完善缺失提供商

### 5.1 Naver/Kakao
- 需要韩国手机号接码服务
- 推荐: SMS-Activate (已有集成) 的韩国号码

### 5.2 iCloud
- Apple 反机器人极强，需真实设备
- 可尝试: macOS 上用 AppleScript 控制 Safari
- 或使用 Apple ID 网页版 + Camoufox

### 5.3 Zoho
- 切换到 Camoufox 绕过 PageSense
- 或使用 Zoho 的 API 注册（如果有）

## 心跳检查优化

### 当前实现
- 12 分钟间隔检查
- 检测卡死、连续失败、冷却

### 优化项
1. 增加代理健康检查
2. 增加内存使用监控
3. 增加截图对比（检测页面是否变化）
4. 增加自动重试策略（指数退避）
5. 增加微信/邮件通知（注册成功/失败时通知）
