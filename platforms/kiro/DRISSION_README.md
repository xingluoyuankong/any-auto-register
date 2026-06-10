# Kiro DrissionPage 可视浏览器注册流程

基于 grok/drission_worker.py 最佳实践实现的 Kiro 浏览器注册流程。

## 特性

- **Chrome 扩展自动注入**: TurnstilePatch 扩展自动处理 Cloudflare 验证
- **智能重试机制**: 多阶段注册流程自动处理异常
- **AWS Builder ID 集成**: 完整的 AWS Builder ID 注册流程支持
- **双模式支持**: 可视模式 (headed) 和无头模式 (headless)
- **自动回退**: DrissionPage 失败时自动回退到 Camoufox

## 文件结构

```
platforms/kiro/
├── drission_worker.py       # DrissionPage Worker 实现
├── test_drission_register.py # 测试脚本
├── DRISSION_README.md        # 本文档
├── browser_register.py       # 原有 Camoufox 实现
├── plugin.py                 # 插件 (已集成 DrissionPage 支持)
└── core.py                   # 协议层实现
```

## 使用方法

### 1. 通过主程序使用

DrissionPage 是默认选项，无需额外配置：

```bash
# 启动主程序
python main.py

# 选择 Kiro 平台
# 选择浏览器注册模式 (headless 或 headed)
```

### 2. 强制使用 Camoufox (禁用 DrissionPage)

在配置中设置 `use_drission: false`：

```json
{
  "platform": "kiro",
  "executor_type": "headless",
  "extra": {
    "use_drission": false
  }
}
```

### 3. 直接测试

```bash
cd platforms/kiro
python test_drission_register.py
```

## 依赖安装

```bash
pip install DrissionPage
```

## 实现对比

| 特性 | Camoufox (原有) | DrissionPage (新增) |
|------|-----------------|---------------------|
| 浏览器内核 | Firefox (修改版) | Chrome/Edge |
| Turnstile 处理 | 坐标点击 | 扩展注入 + 多方法 |
| 性能 | 较慢 | 更快 |
| 内存占用 | 较高 | 较低 |
| 兼容性 | 良好 | 优秀 |
| 域质量追踪 | 无 | 有 |
| 自动重试 | 基础 | 智能 |

## 流程说明

1. **打开 Kiro 登录页** (`app.kiro.dev/signin`)
2. **点击 AWS Builder ID** 选项
3. **跳转到 AWS 登录页** (`us-east-1.signin.aws` 或 `profile.aws.amazon.com`)
4. **处理多步注册 SPA**:
   - `enter-email`: 填写邮箱和姓名
   - `enter-name`: 填写姓名
   - `verify-email`: 填写 OTP 验证码
   - `create-password`: 设置密码
5. **跳回 Kiro** 并提取 Cognito tokens

## 故障排除

### DrissionPage 未安装
```bash
pip install DrissionPage
```

### Chrome 未找到
确保 Chrome 或 Edge 已安装，或设置环境变量 `CHROME_PATH`。

### Turnstile 验证失败
- 检查网络连接
- 尝试使用代理
- 切换到可视模式观察验证过程

## 参考实现

本实现基于以下最佳实践：

- `platforms/grok/drission_worker.py` - Grok 的 DrissionPage 实现
- `platforms/cursor/browser_register.py` - Cursor 的 Camoufox 实现
- `platforms/kiro/browser_register.py` - Kiro 原有实现

## 更新日志

- **初始版本**: 集成 DrissionPage Worker，默认启用，失败自动回退到 Camoufox
