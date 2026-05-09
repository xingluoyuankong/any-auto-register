#!/usr/bin/env python3
"""
深层 TES 阻止原因分析
当所有平面指标正常时，分析更深层次的 TES 检测维度
"""

import sys
import os
import time
import json

# 添加项目路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

def analyze_deep_tes_factors():
    """分析深层 TES 检测因素"""
    print("=" * 60)
    print("🔍 深层 TES 阻止原因分析")
    print("=" * 60)
    
    print("\n📊 当前状态分析:")
    print("  ✅ 所有平面指标正常:")
    print("    - workflowState: 有值")
    print("    - browserData.cookies: 6个，包含关键 cookies")
    print("    - visitorId: 存在")
    print("    - User-Agent: 完整正常")
    print("    - 请求头: 全部正常")
    print("    - Session cookies: 30个")
    
    print("\n❌ 但 TES 仍然阻止:")
    print("  - 说明问题不在平面指标")
    print("  - 而在更深层次的检测维度")
    
    print("\n🎯 深层 TES 检测维度:")
    print("  1. 🕐 请求时序分析")
    print("     - 请求间隔是否过于规律")
    print("     - 是否缺少人类行为的随机性")
    print("     - 页面加载到 send-otp 的时间间隔")
    
    print("  2. 🔐 TLS/SSL 指纹分析")
    print("     - TLS 握手包特征")
    print("     - SSL/TLS 库指纹")
    print("     - 是否被识别为自动化工具")
    
    print("  3. 🌐 网络层特征")
    print("     - IP 地址特征")
    print("     - 网络路径特征")
    print("     - DNS 解析特征")
    
    print("  4. 📊 浏览器指纹深度分析")
    print("     - Canvas 指纹一致性")
    print("     - WebGL 指纹")
    print("     - 字体指纹")
    print("     - 硬件指纹")
    
    print("  5. 🤖 行为模式分析")
    print("     - 鼠标移动模式")
    print("     - 键盘输入模式")
    print("     - 页面交互模式")
    
    print("  6. 🔒 反自动化检测")
    print("     - 是否检测到自动化工具特征")
    print("     - JavaScript 执行环境检测")
    print("     - 浏览器自动化检测")

def analyze_timing_patterns():
    """分析时序模式"""
    print("\n" + "=" * 60)
    print("🕐 请求时序分析")
    print("=" * 60)
    
    print("\n📊 从日志分析的时序:")
    print("  21:39:25 - Step 4: signup workflow...")
    print("  21:39:25 - 4a: signup init...")
    print("  21:39:25 - 4b: signup start...")
    print("  21:39:25 - profile redirect")
    print("  21:39:25 - Step 5: 获取 TES token...")
    print("  21:39:29 - ✅ awsd2c-token (4秒)")
    print("  21:39:29 - ✅ visitorId")
    print("  21:39:29 - Step 6: profile.aws 页面加载...")
    print("  21:39:30 - 6a: GET profile 页面 (1秒)")
    print("  21:39:35 - 6b: POST /api/get-config (5秒)")
    print("  21:39:36 - 6c: POST /api/get-app-context (1秒)")
    print("  21:39:36 - 6d: POST /api/start (1秒)")
    print("  21:39:37 - ✅ workflowState (1秒)")
    print("  21:39:37 - Step 7: send-otp...")
    print("  21:39:50 - TES 阻止 (13秒)")
    
    print("\n🔍 时序分析:")
    print("  ⚠️ 可能的问题:")
    print("    - send-otp 前等待了 13 秒")
    print("    - 这个等待时间可能过于规律")
    print("    - 真实用户通常不会等待这么久")
    
    print("  💡 建议:")
    print("    - 减少 send-otp 前的等待时间")
    print("    - 增加随机性")
    print("    - 模拟真实用户的犹豫时间")

def analyze_fingerprint_consistency():
    """分析指纹一致性"""
    print("\n" + "=" * 60)
    print("📊 指纹一致性分析")
    print("=" * 60)
    
    print("\n🔍 当前指纹状态:")
    print("  - fingerprint 长度: 6393")
    print("  - visitorId: cccf03e8-4a37-32ef-6fad-f102cf3adfec")
    print("  - awsd2c-token: 存在")
    
    print("\n🔍 可能的问题:")
    print("  ⚠️ 指纹生成可能过于一致:")
    print("    - 每次生成的 fingerprint 长度相近")
    print("    - 可能缺少足够的随机性")
    print("    - TES 可能检测到指纹生成模式")
    
    print("  💡 建议:")
    print("    - 增加指纹生成的随机性")
    print("    - 模拟不同浏览器的指纹特征")
    print("    - 添加更多环境噪声")

def create_improved_tes_evasion():
    """创建改进的 TES 规避策略"""
    print("\n" + "=" * 60)
    print("🚀 创建改进的 TES 规避策略")
    print("=" * 60)
    
    improved_code = '''
# 🔧 改进的 TES 规避策略

def random_human_delay():
    """模拟真实用户的随机延迟"""
    # 真实用户的犹豫时间：2-8秒
    return random.uniform(2.0, 8.0)

def improved_browser_data_generation():
    """改进的 browserData 生成"""
    # 1. 增加更多随机性
    base_time = random.randint(3000, 15000)  # 3-15秒
    
    # 2. 模拟不同用户行为模式
    user_type = random.choice(['fast', 'normal', 'slow'])
    if user_type == 'fast':
        time_spent = base_time * 0.7
    elif user_type == 'slow':
        time_spent = base_time * 1.5
    else:
        time_spent = base_time
    
    # 3. 添加环境噪声
    noise = random.randint(-500, 500)
    time_spent = max(1000, time_spent + noise)
    
    return str(int(time_spent))

def enhanced_fingerprint_generation():
    """增强的指纹生成"""
    # 1. 添加更多随机因子
    random_factors = [
        random.random(),
        time.time(),
        os.getpid(),
        random.randint(0, 1000000)
    ]
    
    # 2. 模拟不同浏览器
    browser_types = ['chrome', 'firefox', 'safari', 'edge']
    selected_browser = random.choice(browser_types)
    
    # 3. 生成更复杂的指纹
    base_fingerprint = gen_fwcim(loc_url, ubid_main, canvas_hash)
    
    # 4. 添加浏览器特定特征
    if selected_browser == 'chrome':
        base_fingerprint += ":chrome"
    elif selected_browser == 'firefox':
        base_fingerprint += ":firefox"
    
    return base_fingerprint
'''
    
    with open('improved_tes_evasion.py', 'w', encoding='utf-8') as f:
        f.write(improved_code)
    
    print("  ✅ 已创建 improved_tes_evasion.py")

def main():
    """主函数"""
    print("🚀 深层 TES 阻止原因分析")
    print("=" * 60)
    
    # 1. 分析深层 TES 检测因素
    analyze_deep_tes_factors()
    
    # 2. 分析时序模式
    analyze_timing_patterns()
    
    # 3. 分析指纹一致性
    analyze_fingerprint_consistency()
    
    # 4. 创建改进的 TES 规避策略
    create_improved_tes_evasion()
    
    print("\n" + "=" * 60)
    print("📋 深层分析总结")
    print("=" * 60)
    
    print("\n🎯 主要发现:")
    print("  1. ⚠️ send-otp 前等待时间过长 (13秒)")
    print("  2. ⚠️ 请求时序可能过于规律")
    print("  3. ⚠️ 指纹生成可能缺少随机性")
    print("  4. ⚠️ 可能被检测为自动化工具")
    
    print("\n🚀 改进策略:")
    print("  1. 🕐 优化请求时序")
    print("     - 减少 send-otp 前的等待时间")
    print("     - 增加随机性")
    print("     - 模拟真实用户行为")
    
    print("  2. 📊 改进指纹生成")
    print("     - 增加更多随机因子")
    print("     - 模拟不同浏览器特征")
    print("     - 添加环境噪声")
    
    print("  3. 🔐 增强反检测")
    print("     - 模拟真实浏览器环境")
    print("     - 避免自动化特征")
    print("     - 增加行为随机性")
    
    print("\n💡 下一步:")
    print("  1. 应用改进的 TES 规避策略")
    print("  2. 重新测试注册流程")
    print("  3. 观察是否还有 TES 阻止")
    
    print("\n" + "=" * 60)

if __name__ == "__main__":
    main()
