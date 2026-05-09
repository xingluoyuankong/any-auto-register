# 免费验证服务集成文档

本文档列出了已集成到 any-auto-register 项目中的免费验证服务。

## 已添加的免费临时邮箱服务 (Mailbox)

### 1. 1SecMail (`onesecmail_api`)
- **服务网站**: https://www.1secmail.com
- **API文档**: https://www.1secmail.com/api/
- **特点**:
  - 完全免费，无需注册或API Key
  - 自动生成随机邮箱地址
  - 支持多种域名选择
  - 通过REST API获取邮件
- **配置参数**:
  - `onesecmail_domain`: 可选，指定域名（默认随机选择）
- **使用示例**:
```python
from providers.mailbox.onesecmail import OneSecMailMailbox

mailbox = OneSecMailMailbox()
account = mailbox.get_email()
print(f"邮箱地址: {account.email}")

code = mailbox.wait_for_code(account, keyword="verification", timeout=120)
print(f"验证码: {code}")
```

---

### 2. TempMail.so (`tempmail_so_api`)
- **服务网站**: https://tempmail.so
- **API文档**: https://tempmail.so/temp-mail-api
- **特点**:
  - 免费额度可用
  - 支持API Key认证（可选）
  - 邮箱有效期10分钟
  - 支持WebSocket实时推送
- **配置参数**:
  - `tempmail_so_api_key`: 可选，API Key（免费模式可不填）
  - `tempmail_so_domain`: 可选，指定域名
- **使用示例**:
```python
from providers.mailbox.tempmail_so import TempMailSoMailbox

# 免费模式
mailbox = TempMailSoMailbox()
account = mailbox.get_email()
print(f"邮箱地址: {account.email}")

code = mailbox.wait_for_code(account, keyword="verification", timeout=120)
print(f"验证码: {code}")
```

---

### 3. FakeMail.net (`fakemail_net_api`)
- **服务网站**: https://www.fakemail.net
- **特点**:
  - 完全免费，无需注册
  - 邮箱有效期2周
  - 自动生成随机邮箱地址
  - 简单易用的Web界面
- **配置参数**:
  - 无需额外配置
- **使用示例**:
```python
from providers.mailbox.fakemail_net import FakeMailNetMailbox

mailbox = FakeMailNetMailbox()
account = mailbox.get_email()
print(f"邮箱地址: {account.email}")

code = mailbox.wait_for_code(account, keyword="verification", timeout=120)
print(f"验证码: {code}")
```

---

### 4. Mail.tm (`mailtm_api`) - 已有服务
- **服务网站**: https://mail.tm
- **API文档**: https://docs.mail.tm/
- **特点**:
  - 完全免费，无需API Key
  - 8 QPS速率限制
  - 创建临时邮箱账户并接收邮件
- **配置参数**:
  - `mailtm_api_url`: 可选，自定义API地址
  - `mailtm_password`: 可选，自定义邮箱密码

---

### 5. TempMail.lol (`tempmail_lol_api`) - 已有服务
- **服务网站**: https://tempmail.lol
- **特点**:
  - 免费使用
  - 自动生成邮箱
  - 简单易用的API

---

### 6. Guerrilla Mail (`guerrillamail_api`) - 已有服务
- **服务网站**: https://www.guerrillamail.com
- **特点**:
  - 免费使用
  - API支持
  - 多个域名可选
  - 支持发送邮件（带附件）
  - 邮件保存1小时

---

## 其他可用的免费临时邮箱服务（推荐添加）

以下服务可以通过类似方式集成，欢迎贡献代码：

| 服务名称 | 网站 | 特点 | API可用性 |
|---------|------|------|----------|
| InboxKitten | https://inboxkitten.com | 开源，基于Mailgun | 是 |
| Maildrop | https://maildrop.cc | 开源，基于Haraka | 是 |
| FakeMail | https://www.fakemail.net | 免费，2周有效期 | 需解析 |
| NoEmail.cc | https://noemail.cc | 免费，24小时 | 需确认 |
| Email Generator | https://generator.email | 免费，多域名 | 需解析 |
| Temp-Mail.org | https://temp-mail.org | 免费，API可用 | 是 |

---

## 配置示例

在项目的配置文件中添加以下配置来使用新的免费邮箱服务：

### 1SecMail 配置
```json
{
  "mailbox_provider": "onesecmail_api",
  "onesecmail_domain": "1secmail.com"
}
```

### TempMail.so 配置
```json
{
  "mailbox_provider": "tempmail_so_api",
  "tempmail_so_api_key": "",
  "tempmail_so_domain": "tempmail.so"
}
```

### FakeMail.net 配置
```json
{
  "mailbox_provider": "fakemail_net_api"
}
```

---

## 使用方法

### 在注册任务中使用

在创建注册任务时，选择 `mailbox_provider` 参数：

```python
# 使用 1SecMail
extra = {
    "mailbox_provider": "onesecmail_api",
    "onesecmail_domain": "1secmail.com"
}

# 使用 TempMail.so
extra = {
    "mailbox_provider": "tempmail_so_api"
}

# 使用 FakeMail.net
extra = {
    "mailbox_provider": "fakemail_net_api"
}
```

---

## 验证服务对比表

| 服务 | 免费额度 | 有效期 | API Key | 速率限制 | 可靠性 |
|------|---------|--------|---------|----------|--------|
| 1SecMail | 完全免费 | 1小时 | 不需要 | 无 | ⭐⭐⭐⭐ |
| TempMail.so | 免费额度 | 10分钟 | 可选 | 有 | ⭐⭐⭐⭐ |
| FakeMail.net | 完全免费 | 2周 | 不需要 | 无 | ⭐⭐⭐ |
| Mail.tm | 完全免费 | 临时 | 不需要 | 8 QPS | ⭐⭐⭐⭐⭐ |
| TempMail.lol | 完全免费 | 临时 | 不需要 | 无 | ⭐⭐⭐⭐ |
| Guerrilla Mail | 完全免费 | 1小时 | 不需要 | 无 | ⭐⭐⭐⭐ |

---

## 故障排除

### 1SecMail
- **问题**: 无法获取验证码
- **解决**: 检查邮箱地址是否正确生成，确认目标网站支持该域名

### TempMail.so
- **问题**: API请求失败
- **解决**: 检查是否需要API Key，或尝试不传入API Key使用免费模式

### FakeMail.net
- **问题**: 网页解析失败
- **解决**: 确保安装了 `beautifulsoup4` 依赖：`pip install beautifulsoup4`

---

## 贡献更多服务

如果您想添加更多免费验证服务，请参考以下步骤：

1. 在 `providers/mailbox/` 目录下创建新的提供商文件
2. 继承 `BaseMailbox` 基类并实现必需的方法
3. 在 `core/base_mailbox.py` 中添加工厂函数和注册表项
4. 更新本文档

---

## 相关链接

- [Awesome Disposable Email](https://github.com/philipp-r/awesome-disposable-email) - 临时邮箱服务合集
- [TempMailAPI](https://github.com/TempMailAPI) - 临时邮箱API集合
- [1SecMail API](https://www.1secmail.com/api/) - 1SecMail API文档
- [Mail.tm Docs](https://docs.mail.tm/) - Mail.tm API文档

---

**最后更新**: 2024年
**维护者**: any-auto-register 团队
