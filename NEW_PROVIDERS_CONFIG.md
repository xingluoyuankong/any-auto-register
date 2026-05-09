# 新验证服务提供商配置指南

本文档展示如何在 any-auto-register 项目中配置和使用新添加的免费验证服务。

## 快速开始

### 1. 测试新提供商

```bash
# 测试所有新提供商
python test_new_mailbox_providers.py all

# 测试单个提供商
python test_new_mailbox_providers.py onesecmail
python test_new_mailbox_providers.py tempmail_so
python test_new_mailbox_providers.py fakemail_net
```

### 2. 在注册任务中使用

#### Python API 方式

```python
from core.base_mailbox import create_mailbox

# 使用 1SecMail
extra = {
    "mailbox_provider": "onesecmail_api",
    "onesecmail_domain": "1secmail.com"  # 可选
}
mailbox = create_mailbox("onesecmail_api", extra=extra)
account = mailbox.get_email()
print(f"邮箱: {account.email}")

# 等待验证码
code = mailbox.wait_for_code(account, keyword="verification", timeout=120)
```

#### 配置文件方式

在 `config.json` 或数据库配置中设置：

```json
{
  "mailbox_provider": "onesecmail_api",
  "mailbox_settings": {
    "onesecmail_domain": "1secmail.com"
  }
}
```

---

## 提供商配置详情

### 1SecMail (onesecmail_api)

**提供商ID**: `onesecmail_api` 或 `onesecmail`

**配置参数**:
```json
{
  "onesecmail_domain": "1secmail.com"  // 可选: 1secmail.com, 1secmail.net, 1secmail.org, wwjmp.com, xojxe.com, yoggm.com
}
```

**使用示例**:
```python
from core.base_mailbox import create_mailbox

extra = {"onesecmail_domain": "1secmail.com"}
mailbox = create_mailbox("onesecmail_api", extra=extra)
account = mailbox.get_email()
```

**特点**:
- 完全免费，无需API Key
- 邮箱有效期约1小时
- 支持6个不同域名
- 无速率限制

---

### TempMail.so (tempmail_so_api)

**提供商ID**: `tempmail_so_api` 或 `tempmail_so`

**配置参数**:
```json
{
  "tempmail_so_api_key": "",        // 可选: API Key（免费模式可不填）
  "tempmail_so_domain": "tempmail.so"  // 可选: 指定域名
}
```

**使用示例**:
```python
from core.base_mailbox import create_mailbox

# 免费模式
extra = {}
mailbox = create_mailbox("tempmail_so_api", extra=extra)
account = mailbox.get_email()

# 带API Key模式
extra = {"tempmail_so_api_key": "your-api-key"}
mailbox = create_mailbox("tempmail_so_api", extra=extra)
```

**特点**:
- 免费额度可用
- 邮箱有效期10分钟
- 可选API Key认证
- 支持WebSocket推送

---

### FakeMail.net (fakemail_net_api)

**提供商ID**: `fakemail_net_api` 或 `fakemail_net`

**配置参数**:
```json
{
  // 无需额外配置
}
```

**依赖安装**:
```bash
pip install beautifulsoup4
```

**使用示例**:
```python
from core.base_mailbox import create_mailbox

mailbox = create_mailbox("fakemail_net_api")
account = mailbox.get_email()
```

**特点**:
- 完全免费，无需API Key
- 邮箱有效期2周
- 简单易用

---

## 在平台注册中使用

### Cursor 注册示例

```python
from platforms.cursor.core import CursorRegister
from core.base_mailbox import create_mailbox

# 创建邮箱
extra = {"mailbox_provider": "onesecmail_api"}
mailbox = create_mailbox("onesecmail_api", extra=extra)
account = mailbox.get_email()

# 注册 Cursor
reg = CursorRegister(proxy="http://proxy:port")
result = reg.register(account.email)
print(f"注册结果: {result}")

# 等待验证码
code = mailbox.wait_for_code(account, keyword="Cursor", timeout=120)
print(f"验证码: {code}")
```

### Windsurf 注册示例

```python
from platforms.windsurf.core import WindsurfClient
from core.base_mailbox import create_mailbox

# 创建邮箱
mailbox = create_mailbox("tempmail_so_api")
account = mailbox.get_email()

# 开始注册
client = WindsurfClient(proxy="http://proxy:port")
token = client.start_email_signup(account.email)

# 等待验证码
code = mailbox.wait_for_code(account, keyword="Windsurf", timeout=120)

# 完成注册
result = client.complete_email_signup(
    email=account.email,
    verification_token=token,
    code=code,
    password="YourPassword123!",
    name="Test User"
)
```

---

## 故障排除

### 常见问题

#### 1. 无法创建邮箱

**错误信息**:
```
RuntimeError: [1SecMail] 创建邮箱失败
```

**解决方案**:
- 检查网络连接
- 检查代理设置（如果使用）
- 查看服务是否可用

#### 2. 验证码超时

**错误信息**:
```
TimeoutError: [1SecMail] 等待验证码超时 (120s)
```

**解决方案**:
- 确认邮件已发送到该邮箱
- 检查关键词是否正确
- 增加超时时间

#### 3. FakeMail.net 缺少依赖

**错误信息**:
```
ModuleNotFoundError: No module named 'bs4'
```

**解决方案**:
```bash
pip install beautifulsoup4
```

---

## 高级用法

### 多提供商备份

```python
from core.base_mailbox import create_mailbox

# 设置主提供商和备用提供商
extra = {
    "mailbox_provider": "onesecmail_api",
    "mail_provider_fallbacks": ["tempmail_so_api", "fakemail_net_api"]
}

# 创建带故障转移的邮箱
mailbox = create_mailbox("onesecmail_api", extra=extra)
account = mailbox.get_email()
```

### 自定义验证码匹配

```python
# 使用自定义正则表达式匹配验证码
code_pattern = r'\b\d{4,8}\b'  # 匹配4-8位数字
code = mailbox.wait_for_code(
    account, 
    keyword="verification",
    code_pattern=code_pattern,
    timeout=120
)
```

### 等待验证链接

```python
# 等待验证链接而不是验证码
link = mailbox.wait_for_link(
    account,
    keyword="confirm",
    timeout=120
)
print(f"验证链接: {link}")
```

---

## 性能对比

| 提供商 | 创建速度 | 接收速度 | 稳定性 | 推荐场景 |
|--------|---------|---------|--------|----------|
| 1SecMail | ⭐⭐⭐⭐⭐ | ⭐⭐⭐⭐ | ⭐⭐⭐⭐ | 快速注册 |
| TempMail.so | ⭐⭐⭐⭐ | ⭐⭐⭐⭐⭐ | ⭐⭐⭐⭐⭐ | 高可靠性需求 |
| FakeMail.net | ⭐⭐⭐ | ⭐⭐⭐ | ⭐⭐⭐ | 长有效期需求 |

---

## 相关文件

- 测试脚本: `test_new_mailbox_providers.py`
- 提供商实现: `providers/mailbox/onesecmail.py`
- 提供商实现: `providers/mailbox/tempmail_so.py`
- 提供商实现: `providers/mailbox/fakemail_net.py`
- 工厂注册: `core/base_mailbox.py`
- 完整文档: `FREE_VERIFICATION_SERVICES.md`

---

如有问题或建议，欢迎提交 Issue 或 Pull Request！
