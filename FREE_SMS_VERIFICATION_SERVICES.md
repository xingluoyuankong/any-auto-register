# 免费SMS验证服务集成文档

本文档列出了已集成到 any-auto-register 项目中的**免费SMS验证服务**（接码服务）。

⚠️ **重要提示**: 这些服务使用**公共电话号码**，任何人都可以查看收到的短信。请勿用于敏感账户注册！

---

## 已添加的免费SMS验证服务

### 1. Shelex Free OTP API (`free_otp_api`) ⭐ 推荐

**API地址**: https://otp-api.shelex.dev/api/  
**GitHub**: https://github.com/Shelex/free-otp-api

**支持的数据源**:
- ✅ quackr.io
- ✅ receive-sms-free.cc
- ✅ anonymsms.com
- ✅ smstome.com
- ✅ receivesms.co
- ✅ receiveasmsonline.com
- ✅ receive-smss-online.com

**特点**:
- 完全免费，无需API Key
- 聚合多个免费SMS服务
- 支持美国、英国、加拿大、澳大利亚等多个国家
- 通过关键词匹配获取验证码
- 适合测试和教育用途

**使用方法**:
```python
from core.base_sms import create_sms_provider

# 创建提供商
provider = create_sms_provider("free_otp_api", {
    "free_otp_country": "USA",
    "free_otp_source": "quackr.io",
})

# 获取号码
activation = provider.get_number(service="openai")
print(f"手机号: {activation.phone_number}")

# 等待验证码
code = provider.get_code(activation.activation_id, timeout=120)
print(f"验证码: {code}")
```

**配置参数**:
| 参数 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `free_otp_country` | str | "USA" | 国家名称（USA, UK, Canada等） |
| `free_otp_source` | str | "quackr.io" | 数据源名称 |
| `sms_proxy` | str | None | 代理服务器 |

---

### 2. Free SMS Scraper (`free_sms_scraper_api`)

**支持网站**: smstome.com

**特点**:
- 完全免费，无需API Key
- 基于Web爬取技术
- 支持美国、加拿大、英国、澳大利亚
- 自动解析网页获取短信

**使用方法**:
```python
from core.base_sms import create_sms_provider

# 创建提供商
provider = create_sms_provider("free_sms_scraper_api", {
    "free_sms_site": "smstome.com",
    "free_sms_country": "usa",
})

# 获取号码
activation = provider.get_number(service="openai")
print(f"手机号: {activation.phone_number}")

# 等待验证码
code = provider.get_code(activation.activation_id, timeout=120)
```

**配置参数**:
| 参数 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `free_sms_site` | str | "smstome.com" | 网站名称 |
| `free_sms_country` | str | "usa" | 国家代码（usa, canada, uk, australia） |
| `sms_proxy` | str | None | 代理服务器 |

**依赖安装**:
```bash
pip install beautifulsoup4
```

---

## 在注册任务中使用

### 方式1: 直接API调用

```python
from core.base_sms import create_sms_provider

# 配置
config = {
    "free_otp_country": "USA",
    "free_otp_source": "quackr.io",
    "sms_proxy": "http://127.0.0.1:7890",  # 可选
}

# 创建提供商
provider = create_sms_provider("free_otp_api", config)

# 获取号码
activation = provider.get_number(service="openai")
print(f"使用号码: {activation.phone_number}")

# 在目标服务中提交手机号
# ... 提交手机号到OpenAI/ChatGPT注册页面 ...

# 等待验证码
try:
    code = provider.get_code(activation.activation_id, timeout=120)
    print(f"验证码: {code}")
    # 在目标服务中提交验证码
except TimeoutError:
    print("超时未收到验证码")
    provider.cancel(activation.activation_id)
```

### 方式2: 使用 PhoneCallbackController

```python
from core.base_sms import PhoneCallbackController

# 创建配置
config = {
    "free_otp_country": "USA",
    "free_otp_source": "quackr.io",
}

# 创建回调控制器
controller = PhoneCallbackController(
    provider_key="free_otp_api",
    config=config,
    service="openai",
    country="USA",
)

# 获取手机号
phone_number = controller()
print(f"获取到手机号: {phone_number}")

# 在目标服务中提交手机号
# ... 提交手机号 ...

# 再次调用以获取验证码（控制器会自动处理状态）
# 注意: Free OTP提供商不支持此方式，需要直接使用get_code()
```

---

## 服务对比

| 特性 | free_otp_api | free_sms_scraper |
|------|--------------|------------------|
| **费用** | 完全免费 | 完全免费 |
| **API Key** | 不需要 | 不需要 |
| **数据源** | 7个免费服务 | 1个网站 |
| **稳定性** | ⭐⭐⭐⭐ | ⭐⭐⭐ |
| **速度** | ⭐⭐⭐⭐ | ⭐⭐⭐ |
| **支持国家** | 20+ | 4 |
| **可靠性** | ⭐⭐⭐⭐ | ⭐⭐⭐ |
| **维护状态** | 活跃 | 中等 |

---

## 使用限制 ⚠️

### 公共号码风险
1. **公开可见**: 所有短信都是公开的，任何人都可以查看
2. **多人使用**: 同一号码可能被多人同时使用
3. **安全性低**: 不适合敏感账户注册（银行、支付等）
4. **时效性**: 号码可能被服务提供商拉黑

### 适用场景
✅ 临时测试账户  
✅ 开发者测试  
✅ 教育用途  
✅ 非敏感服务注册  

### 不适用场景
❌ 银行账户  
❌ 支付平台  
❌ 重要社交账户  
❌ 涉及隐私的服务  

---

## 故障排除

### 常见问题

#### 1. 获取号码失败

**错误信息**:
```
RuntimeError: [FreeOTP] 未找到可用的电话号码
```

**解决方案**:
- 检查网络连接
- 尝试更换国家
- 检查代理设置
- 稍后重试（号码可能被用完）

#### 2. 验证码超时

**错误信息**:
```
TimeoutError: [FreeOTP] 等待验证码超时 (120s)
```

**解决方案**:
- 确认短信已发送到该号码
- 检查目标服务是否支持该号码
- 尝试其他号码
- 号码可能被服务提供商拉黑

#### 3. Web Scraper 解析失败

**错误信息**:
```
RuntimeError: [FreeSmsScraper] 获取号码列表失败
```

**解决方案**:
- 安装依赖: `pip install beautifulsoup4`
- 检查目标网站是否可用
- 网页结构可能已改变，需要更新爬虫
- 使用 `free_otp_api` 替代

---

## 测试方法

### 运行测试脚本

```bash
# 测试所有免费SMS提供商
python test_free_sms_providers.py all

# 测试单个提供商
python test_free_sms_providers.py free_otp
python test_free_sms_providers.py free_sms_scraper
```

### 预期输出

```
============================================================
测试 Shelex Free OTP API 免费SMS服务
============================================================

[1] 创建 Free OTP 提供商实例...

[2] 获取可用的国家列表...
✓ 支持的国家: USA, UK, Canada, Australia...

[3] 获取临时电话号码...
✓ 成功获取号码: +1234567890
  国家: USA
  来源: quackr.io
  激活ID: USA:1234567890:quackr.io

[4] 等待验证码（60秒超时，仅测试）...
  ⚠️ 提示: 这是公共号码，任何人都可以看到短信
  ! 超时未收到验证码（这是正常的）

✓ Free OTP 提供商测试完成!
```

---

## 配置文件示例

### JSON配置

```json
{
  "sms_provider": "free_otp_api",
  "free_otp_country": "USA",
  "free_otp_source": "quackr.io",
  "sms_proxy": "http://127.0.0.1:7890"
}
```

### Python配置

```python
config = {
    "sms_provider": "free_otp_api",
    "free_otp_country": "USA",
    "free_otp_source": "quackr.io",
    # "free_otp_source": "smstome.com",
    # "free_otp_source": "anonymsms.com",
}
```

---

## 可用数据源对比

| 数据源 | 国家数 | 稳定性 | 速度 | 推荐度 |
|--------|--------|--------|------|--------|
| quackr.io | 20+ | ⭐⭐⭐⭐ | ⭐⭐⭐⭐⭐ | ⭐⭐⭐⭐⭐ |
| smstome.com | 4 | ⭐⭐⭐⭐ | ⭐⭐⭐⭐ | ⭐⭐⭐⭐ |
| anonymsms.com | 10+ | ⭐⭐⭐ | ⭐⭐⭐ | ⭐⭐⭐ |
| receive-sms-free.cc | 15+ | ⭐⭐⭐ | ⭐⭐⭐ | ⭐⭐⭐ |
| receivesms.co | 10+ | ⭐⭐⭐ | ⭐⭐⭐ | ⭐⭐⭐ |

---

## 与其他SMS服务对比

| 服务类型 | 费用 | 可靠性 | 隐私性 | 适用场景 |
|----------|------|--------|--------|----------|
| **免费SMS (本文档)** | 免费 | ⭐⭐⭐ | ⭐ | 测试、教育 |
| SMS-Activate | 付费 | ⭐⭐⭐⭐⭐ | ⭐⭐⭐⭐⭐ | 生产环境 |
| HeroSMS | 付费 | ⭐⭐⭐⭐⭐ | ⭐⭐⭐⭐⭐ | 生产环境 |
| SMSBower | 付费 | ⭐⭐⭐⭐⭐ | ⭐⭐⭐⭐⭐ | 生产环境 |

---

## 相关文件

- 测试脚本: `test_free_sms_providers.py`
- 提供商实现: `providers/sms/free_otp.py`
- 提供商实现: `providers/sms/free_sms_scraper.py`
- 工厂注册: `core/base_sms.py`
- 本文档: `FREE_SMS_VERIFICATION_SERVICES.md`

---

## 相关链接

- [Shelex Free OTP API](https://github.com/Shelex/free-otp-api)
- [quackr.io](https://quackr.io)
- [smstome.com](https://smstome.com)
- [anonymsms.com](https://anonymsms.com)
- [Awesome Disposable Email](https://github.com/philipp-r/awesome-disposable-email)

---

## 免责声明

⚠️ **使用风险自负**

1. 这些免费服务使用**公共电话号码**
2. 任何人都可以查看收到的短信
3. 不适合敏感账户注册
4. 仅供**测试和教育用途**
5. 服务可用性和稳定性不保证
6. 遵守当地法律法规

---

**最后更新**: 2024年  
**维护者**: any-auto-register 团队  
**状态**: ✅ 已完成并集成
