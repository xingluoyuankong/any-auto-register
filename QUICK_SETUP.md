# 🚀 Scrapfly Grok注册 - 快速配置指南

## 📋 3分钟快速配置

### 1️⃣ 获取API密钥 (30秒)
```
🔗 访问: https://scrapfly.io/register
📧 注册邮箱
✅ 验证邮箱
🎁 获取免费1000次请求API密钥
```

### 2️⃣ 运行注册脚本 (1分钟)
```bash
# 进入项目目录
cd "E:\API获取工具\auto-register-tools\any-auto-register"

# 运行脚本
python scrapfly_grok_register.py

# 输入API密钥
🔑 粘贴你的Scrapfly API密钥
```

### 3️⃣ 完成注册 (1分钟)
```
📧 使用脚本生成的邮箱
🔑 使用脚本获取的验证码
🔐 使用脚本生成的密码
✅ 在浏览器中完成注册
```

## 🎯 立即开始

### 命令行快速启动
```bash
# 设置环境变量（可选）
export SCRAPFLY_API_KEY="你的API密钥"

# 运行脚本
python scrapfly_grok_register.py
```

### 或交互式运行
```bash
python scrapfly_grok_register.py
# 然后输入API密钥
```

## ✅ 成功标志

看到以下信息表示配置成功：
```
✅ Scrapfly客户端初始化成功
✅ 成功访问注册页面
✅ OTP发送成功
✅ 获取到验证码: 123456
🎉 注册信息已准备好
```

## 🔧 故障排除

### API密钥无效
```
❌ 请设置有效的Scrapfly API密钥
📋 获取API密钥: https://scrapfly.io/register
```
**解决**: 重新访问 https://scrapfly.io/register 获取正确的API密钥

### 网络连接问题
```
❌ 访问失败: 403
```
**解决**: 检查网络连接，确保API密钥有效

### 验证码未收到
```
❌ 等待验证码超时
```
**解决**: 
1. 检查Guerrilla Mail邮箱
2. 尝试重新发送OTP
3. 使用真实邮箱替代

## 🎉 完成注册

脚本运行成功后，会显示：
```
📋 请在浏览器中完成注册:
1. 访问: https://accounts.x.ai/sign-up
2. 填写邮箱: [生成的邮箱]
3. 填写验证码: [获取的验证码]
4. 填写密码: [生成的密码]
5. 填写姓名: Test User
6. 同意条款并提交
```

## 📞 技术支持

- 📖 Scrapfly文档: https://scrapfly.io/docs
- 🎁 免费额度: 1000次请求
- 💰 价格: $49/月起
- 📧 支持: support@scrapfly.io

---

**🚀 现在开始你的Grok注册之旅！**
