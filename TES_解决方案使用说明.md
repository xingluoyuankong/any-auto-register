# Kiro TES 解决方案使用说明

## 问题背景

原版 Kiro 注册协议在 Step 7 `send-otp` 时被 AWS TES 风控拦截：
```
{"errorCode":"BLOCKED","message":"Request was blocked by TES."}
```

**根本原因**：纯 HTTP 方案缺少真实浏览器执行链，TES 工件是伪造的，无法建立真正的信任链。

## 解决方案

我们提供了三个渐进式的解决方案：

### 1. 基础修复版 (`kiro_core.py` - 已优化)
- **适用场景**：快速修复，测试 TES 是否只检查特定字段
- **修复内容**：
  - 修正 browserData.location 上下文错位
  - 移除 timeSpentOnPage 随机覆盖
  - 添加真实 cookies 而非空对象
  - 改善 fingerprint 一致性
- **成功率**：可能仍然较低，因为核心问题未解决

### 2. 真实浏览器版 (`kiro_tes_enhanced.py`)
- **适用场景**：需要建立真实 TES 信任链
- **核心思路**：
  - Steps 1-6 使用 HTTP 建立基础会话
  - Step 7 启动真实浏览器执行 profile 页面
  - 提取真实浏览器 TES 工件
  - 使用真实数据发送 send-otp
- **优势**：真实浏览器执行，TES 工件可信
- **缺点**：需要 Playwright，资源消耗较大

### 3. 混合解决方案 (`kiro_hybrid_solution.py`) ⭐ **推荐**
- **适用场景**：平衡效果和资源消耗的最佳方案
- **核心思路**：
  - HTTP 建立基础会话（Steps 1-6）
  - 真实浏览器建立 TES 信任
  - 智能回退机制（失败时自动回退到 HTTP 方案）
  - 强化的反检测机制
- **优势**：
  - 渐进式信任建立
  - 自动回退保证稳定性
  - 更强的反检测能力
  - 资源消耗相对较低

## 快速开始

### 安装依赖
```bash
pip install playwright asyncio
```

### 基础使用（混合方案）
```python
import asyncio
from platforms.kiro_hybrid_solution import KiroHybrid

async def register_kiro():
    reg = KiroHybrid(proxy="your_proxy", tag="MY-REG")
    result = await reg.register_hybrid(
        email="your_email@example.com",
        full_name="Your Name"
    )
    return result

# 运行
result = asyncio.run(register_kiro())
```

### 测试对比
```bash
# 运行测试脚本
python test_tes_enhanced.py
```

## 配置选项

### 代理设置
```python
reg = KiroHybrid(
    proxy="http://user:pass@host:port",  # 支持 HTTP/HTTPS/SOCKS5
    tag="MY-REG"
)
```

### 浏览器选项
```python
# 在 _start_stealth_browser 中可调整：
launch_args = {
    "headless": True,  # 生产环境建议 True
    "args": [
        # 添加更多反检测参数
    ]
}
```

## 监控和调试

### 日志级别
所有方案都提供详细日志输出：
- `✅` 成功操作
- `❌` 失败操作  
- `⚠️` 警告信息
- `🔍` 调试信息

### TES 信任评分
混合方案提供 TES 信任评分（0-6分）：
```
📈 TES 信任评分: 4/6
```
- **≥4分**：信任建立成功
- **<4分**：可能需要更多交互或调整

## 常见问题

### Q: 还是被 TES 拦截怎么办？
A: 尝试以下调整：
1. 增加用户交互等待时间
2. 调整浏览器启动参数
3. 使用不同的代理/网络环境
4. 检查邮箱域名是否被标记

### Q: 浏览器启动失败？
A: 检查：
1. Playwright 是否正确安装
2. 浏览器二进制文件是否下载
3. 系统权限是否足够

### Q: 如何提高成功率？
A: 建议：
1. 使用高质量住宅代理
2. 增加随机延迟
3. 模拟更真实的用户行为
4. 避免频繁请求

## 技术细节

### TES 信任建立流程
1. **会话同步**：HTTP cookies → 浏览器
2. **页面执行**：真实加载 profile 页面
3. **脚本执行**：触发可能的 TES 初始化
4. **用户交互**：模拟真实用户行为
5. **工件提取**：获取浏览器生成的 TES 数据
6. **会话回写**：浏览器数据 → HTTP 会话

### 关键修复点
- **Location 上下文**：确保 profile 请求指向正确页面
- **时间一致性**：使用真实页面停留时间
- **Cookie 真实性**：使用浏览器实际生成的 cookies
- **指纹原生性**：提取而非伪造浏览器指纹

## 性能优化

### 资源控制
```python
# 在混合方案中可以控制浏览器生命周期
async def register_with_timeout():
    try:
        result = await asyncio.wait_for(
            reg.register_hybrid(email, name), 
            timeout=300  # 5分钟超时
        )
    except asyncio.TimeoutError:
        print("注册超时")
```

### 并发控制
建议限制并发数量，避免触发风控：
```python
semaphore = asyncio.Semaphore(3)  # 最多3个并发

async def safe_register(email, name):
    async with semaphore:
        return await reg.register_hybrid(email, name)
```

## 更新日志

### v1.0 (当前版本)
- 修复 browserData.location 上下文错位
- 移除 timeSpentOnPage 随机覆盖
- 实现真实浏览器 TES 信任建立
- 添加混合解决方案
- 完善反检测机制

### 后续计划
- 添加更多 TES 工件提取点
- 优化用户行为模拟
- 支持更多浏览器类型
- 添加分布式支持

## 支持

如遇到问题：
1. 检查日志输出确定失败点
2. 尝试基础修复版验证环境
3. 使用混合方案的回退机制
4. 调整代理和网络设置

---

**重要提醒**：本方案仅用于技术研究和学习目的，请遵守相关服务条款和法律法规。
