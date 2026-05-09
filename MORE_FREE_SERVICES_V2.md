# 更多免费验证服务集成指南 V2

## 🎉 新增服务概览

本次新增了 **6个完全免费** 的验证服务提供商，覆盖SMS接码、临时邮箱、验证码解决和代理资源四大类别。

### 📊 服务统计

| 类别 | 总服务数 | 免费服务数 | 新增免费服务 |
|------|----------|------------|--------------|
| SMS接码 | 10个 | 7个 | 2个 |
| 临时邮箱 | 26个 | 17个 | 2个 |
| 验证码解决 | 8个 | 4个 | 1个 |
| 代理资源 | 2个 | 2个 | 1个 |
| **总计** | **46个** | **30个** | **6个** |

---

## 📱 新增SMS接码服务

### 1. Receive-SMS-Online.com (免费)
- **服务商**: Receive-SMS-Online.com
- **特点**: 完全免费，无需注册，支持8个国家
- **支持国家**: 美国、英国、加拿大、德国、法国、澳大利亚、瑞典、荷兰
- **使用方式**: 开箱即用，无需API Key
- **配置选项**: 默认国家选择

```python
from providers.sms.receive_sms_online import ReceiveSmsOnlineProvider

provider = ReceiveSmsOnlineProvider(country="united-states")
activation = provider.get_number(service="github")
print(f"手机号: {activation.phone_number}")
```

### 2. SMS-Receive-Free.com (免费)
- **服务商**: SMS-Receive-Free.com
- **特点**: 完全免费，无需注册，支持8个国家
- **支持国家**: 美国、英国、加拿大、德国、法国、澳大利亚、西班牙、意大利
- **使用方式**: 开箱即用，无需API Key
- **配置选项**: 默认国家选择

```python
from providers.sms.sms_receive_free import SmsReceiveFreeProvider

provider = SmsReceiveFreeProvider(country="usa")
activation = provider.get_number(service="github")
print(f"手机号: {activation.phone_number}")
```

---

## 📧 新增临时邮箱服务

### 1. MailPoof (免费)
- **服务商**: MailPoof.com
- **特点**: 完全免费，支持自定义邮箱地址，有效期30分钟
- **可用域名**: mailpoof.com, mpoof.com, mailpoof.org, mpoof.org
- **使用方式**: 开箱即用，无需注册
- **配置选项**: 邮箱域名选择

```python
from providers.mailbox.mailpoof import MailPoofMailbox

mailbox = MailPoofMailbox(domain="mailpoof.com")
account = mailbox.get_email()
print(f"邮箱: {account.email}")
```

### 2. TempMail.plus (免费)
- **服务商**: TempMail.plus
- **特点**: 完全免费，支持自定义邮箱地址，有效期60分钟
- **可用域名**: tempmail.plus, tmpmail.org, 10minutemail.org, tempmail.org, temp-mail.org
- **使用方式**: 开箱即用，无需注册
- **配置选项**: 邮箱域名选择

```python
from providers.mailbox.tempmail_plus import TempMailPlusMailbox

mailbox = TempMailPlusMailbox(domain="tempmail.plus")
account = mailbox.get_email()
print(f"邮箱: {account.email}")
```

---

## 🔐 新增验证码解决服务

### 1. Anti-Captcha (免费)
- **服务商**: Anti-Captcha.com
- **特点**: 提供免费试用额度，支持多种验证码类型
- **支持类型**: reCAPTCHA v2/v3, hCaptcha, Turnstile, FunCaptcha, GeeTest, 图片验证码
- **使用方式**: 需要免费注册获取API Key
- **配置选项**: API Key, 代理地址

```python
from providers.captcha.anti_captcha import AntiCaptcha

captcha = AntiCaptcha(api_key="your-free-api-key")
token = captcha.solve_turnstile(
    page_url="https://example.com/login",
    site_key="0x4AAAAAAA..."
)
print(f"解决结果: {token}")
```

---

## 🌐 新增代理资源服务

### 1. 代理轮换管理器
- **特点**: 完全免费，自动从多个源获取代理，智能轮换和故障转移
- **数据源**: 
  - free-proxy-list.net
  - proxyscan.io
  - github.com/TheSpeedX/PROXY-List
  - github.com/clarketm/proxy-list
- **支持类型**: HTTP, HTTPS, SOCKS4, SOCKS5
- **功能**: 自动健康检查、代理验证、故障转移

```python
from providers.proxy.proxy_rotator import ProxyRotator

proxy_manager = ProxyRotator(proxy_type="http")
proxy = proxy_manager.get_proxy()
print(f"代理: {proxy}")

# 获取多个代理
proxies = proxy_manager.get_multiple_proxies(count=5)
print(f"多个代理: {proxies}")
```

---

## 🚀 快速开始

### 1. 在桌面界面中使用

重启any-auto-register应用后，您可以在以下位置找到新的免费服务：

**SMS接码服务** → 寻找标注"(免费)"的选项：
- Receive-SMS-Online (免费)
- SMS-Receive-Free (免费)

**临时邮箱服务** → 寻找标注"(免费)"的选项：
- MailPoof (免费)
- TempMail.plus (免费)

**验证码解决服务** → 寻找标注"(免费)"的选项：
- Anti-Captcha (免费)

**代理资源服务** → 寻找标注"(免费)"的选项：
- 代理轮换管理器

### 2. 在代码中使用

```python
# SMS接码
from core.base_sms import create_sms_provider
sms_provider = create_sms_provider("receive_sms_online_api", {"receive_sms_online_country": "united-states"})

# 临时邮箱
from core.base_mailbox import create_mailbox
mailbox = create_mailbox("mailpoof_api")

# 验证码解决
from core.base_captcha import create_captcha_solver
captcha_solver = create_captcha_solver("anti_captcha_api", {"anti_captcha_api_key": "your-key"})

# 代理资源
from core.base_proxy import create_proxy_provider
proxy_provider = create_proxy_provider("proxy_rotator_api", {"proxy_type": "http"})
```

---

## 📋 测试验证

使用提供的测试脚本验证服务功能：

```bash
# 测试所有新服务
python test_more_free_services.py all all

# 测试特定类别
python test_more_free_services.py sms all
python test_more_free_services.py mailbox all
python test_more_free_services.py captcha all
python test_more_free_services.py proxy all

# 测试特定服务
python test_more_free_services.py sms receive_sms_online
python test_more_free_services.py mailbox mailpoof
```

---

## ⚠️ 使用说明

### SMS接码服务
- **公共号码警告**: 这些服务使用公共号码，任何人都可以看到短信内容
- **隐私注意**: 不建议用于敏感账户注册
- **成功率**: 取决于网站兼容性和号码可用性

### 临时邮箱服务
- **有效期**: 不同服务有效期不同（30分钟-60分钟）
- **域名选择**: 可以选择不同的邮箱域名
- **自动清理**: 邮件会自动过期删除

### 验证码解决服务
- **API Key**: Anti-Captcha需要免费注册获取API Key
- **免费额度**: 每个服务商提供的免费额度有限
- **使用限制**: 建议用于测试和开发

### 代理资源服务
- **免费代理**: 稳定性和速度可能不如付费代理
- **自动轮换**: 系统会自动切换失效的代理
- **健康检查**: 定期验证代理可用性

---

## 🔄 自动更新机制

### 代理服务
- **更新频率**: 每5分钟自动更新代理列表
- **故障转移**: 自动移除失效代理
- **多源聚合**: 从多个免费源获取代理

### 邮箱服务
- **自动过期**: 邮件按服务设定自动清理
- **域名轮换**: 支持多个域名选择
- **API兼容**: 兼容标准邮箱API

---

## 📝 配置示例

### 完整配置文件示例

```json
{
    "sms_providers": {
        "receive_sms_online_api": {
            "receive_sms_online_country": "united-states"
        },
        "sms_receive_free_api": {
            "sms_receive_free_country": "usa"
        }
    },
    "mailbox_providers": {
        "mailpoof_api": {
            "mailpoof_domain": "mailpoof.com"
        },
        "tempmail_plus_api": {
            "tempmail_plus_domain": "tempmail.plus"
        }
    },
    "captcha_providers": {
        "anti_captcha_api": {
            "anti_captcha_api_key": "your-free-api-key"
        }
    },
    "proxy_providers": {
        "proxy_rotator_api": {
            "proxy_type": "http",
            "proxy_timeout": 10,
            "proxy_max_retries": 3
        }
    }
}
```

---

## 🎯 最佳实践

1. **服务选择**: 根据需求选择合适的服务组合
2. **备用方案**: 配置多个同类型服务作为备用
3. **监控状态**: 定期检查服务可用性
4. **隐私保护**: 避免在公共SMS服务上处理敏感信息
5. **资源管理**: 合理使用免费额度，避免滥用

---

## 🆘 故障排除

### 常见问题

1. **SMS服务连接失败**
   - 检查网络连接
   - 尝试更换国家设置
   - 确认网站可访问性

2. **邮箱服务无法创建**
   - 检查域名可用性
   - 尝试更换域名
   - 确认API端点可访问

3. **验证码服务失败**
   - 确认API Key正确
   - 检查账户余额
   - 验证网络连接

4. **代理服务无响应**
   - 等待自动更新
   - 手动刷新代理列表
   - 检查代理类型设置

---

## 📈 性能优化

1. **并发使用**: 合理控制并发请求数量
2. **缓存机制**: 利用内置缓存减少重复请求
3. **超时设置**: 根据网络环境调整超时时间
4. **重试策略**: 配置合适的重试次数和间隔

---

## 🔮 未来计划

- 持续搜索更多免费服务
- 优化服务稳定性和成功率
- 添加更多国家和服务支持
- 改进自动更新和故障转移机制
- 增强监控和报告功能

---

**🎉 恭喜！您现在拥有46个验证服务提供商，其中30个完全免费！**

享受免费的自动化注册体验吧！ 🚀
