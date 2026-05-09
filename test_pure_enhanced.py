#!/usr/bin/env python3
"""
测试纯协议增强版 Kiro 注册
验证深度优化的纯协议方案是否能解决 TES 拦截问题
"""

import sys
import os
import time

# 添加当前目录到路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from platforms.kiro_pure_enhanced import KiroPureEnhanced

def test_pure_enhanced():
    """测试纯协议增强版"""
    print("=" * 60)
    print("🧪 测试纯协议增强版 Kiro 注册")
    print("=" * 60)
    
    # 创建增强版注册器
    reg = KiroPureEnhanced(tag="PURE-TEST")
    
    # 测试邮箱
    email = "puretest12345@fengzheng.qzz.io"
    full_name = "Pure Test User"
    
    try:
        print(f"\n📧 测试邮箱: {email}")
        print(f"👤 用户名: {full_name}")
        print(f"🏷️  标签: {reg.tag}")
        
        # 执行注册流程
        start_time = time.time()
        result = reg.register_enhanced(email, full_name)
        end_time = time.time()
        
        print(f"\n⏱️  执行时间: {end_time - start_time:.2f} 秒")
        
        if result:
            print("\n✅ 注册成功!")
            print(f"结果: {result}")
            
            # 检查关键指标
            if result.get("success"):
                print("🎯 send-otp 成功发送!")
            elif not result.get("errorCode"):
                print("🎯 send-otp 请求成功!")
            else:
                print(f"⚠️  响应包含错误码: {result.get('errorCode')}")
                
        else:
            print("\n❌ 注册失败")
            
    except Exception as e:
        print(f"\n💥 测试异常: {e}")
        import traceback
        traceback.print_exc()

def test_fingerprint_generation():
    """测试指纹生成"""
    print("\n" + "=" * 60)
    print("🔍 测试增强指纹生成")
    print("=" * 60)
    
    from platforms.kiro_pure_enhanced import gen_fwcim_enhanced
    
    # 测试不同上下文的指纹
    contexts = ["signin", "profile"]
    
    for context in contexts:
        print(f"\n📝 测试 {context} 上下文指纹...")
        
        location_url = f"https://{'signin' if context == 'signin' else 'profile.aws.amazon.com'}/test"
        ubid = "123-4567890-1234567"
        
        fingerprint = gen_fwcim_enhanced(location_url, ubid, context=context)
        
        print(f"  长度: {len(fingerprint)}")
        print(f"  前缀: {fingerprint[:20]}...")
        print(f"  后缀: ...{fingerprint[-20:]}")
        
        # 验证指纹格式
        if fingerprint.startswith("ECdITeCs:"):
            print("  ✅ 指纹格式正确")
        else:
            print("  ❌ 指纹格式错误")

def test_browser_data_generation():
    """测试浏览器数据生成"""
    print("\n" + "=" * 60)
    print("🖥️  测试浏览器数据生成")
    print("=" * 60)
    
    from platforms.kiro_pure_enhanced import generate_enhanced_browser_data
    
    # 模拟会话状态
    session_state = {
        'cookies': {
            'aws-ubid-main': '123-4567890-1234567',
            'awsd2c-token': 'test-token-123',
            'i18next': 'zh-CN'
        },
        'fingerprint': 'ECdITeCs:test-fingerprint-123',
        'visitor_id': 'visitor-123',
        'profile_ubid': '456-7890123-4567890',
        'profile_load_ts': time.time() - 10  # 10秒前加载
    }
    
    contexts = ["signin", "profile"]
    
    for context in contexts:
        print(f"\n📝 测试 {context} 上下文 browserData...")
        
        browser_data = generate_enhanced_browser_data(session_state, context=context)
        
        print(f"  属性数量: {len(browser_data.get('attributes', {}))}")
        print(f"  Cookie 数量: {len(browser_data.get('cookies', {}))}")
        print(f"  时间戳: {browser_data.get('attributes', {}).get('eventTimestamp')}")
        print(f"  停留时间: {browser_data.get('attributes', {}).get('timeSpentOnPage')}ms")
        print(f"  页面名称: {browser_data.get('attributes', {}).get('pageName')}")
        
        # 检查关键字段
        required_attrs = ['fingerprint', 'eventTimestamp', 'timeSpentOnPage', 'eventType', 'ubid']
        missing_attrs = [attr for attr in required_attrs if attr not in browser_data.get('attributes', {})]
        
        if not missing_attrs:
            print("  ✅ 所有必要属性都存在")
        else:
            print(f"  ❌ 缺少属性: {missing_attrs}")

def benchmark_performance():
    """性能基准测试"""
    print("\n" + "=" * 60)
    print("⚡ 性能基准测试")
    print("=" * 60)
    
    from platforms.kiro_pure_enhanced import gen_fwcim_enhanced, generate_enhanced_browser_data
    
    # 测试指纹生成性能
    print("\n🔍 指纹生成性能测试...")
    iterations = 100
    
    start_time = time.time()
    for i in range(iterations):
        gen_fwcim_enhanced(
            f"https://profile.aws.amazon.com/test{i}",
            f"123-4567890-{i:07d}",
            context="profile"
        )
    end_time = time.time()
    
    avg_time = (end_time - start_time) / iterations * 1000
    print(f"  {iterations} 次生成平均耗时: {avg_time:.2f}ms")
    
    # 测试浏览器数据生成性能
    print("\n🖥️ 浏览器数据生成性能测试...")
    
    session_state = {
        'cookies': {'test': 'value'},
        'fingerprint': 'ECdITeCs:test',
        'profile_load_ts': time.time()
    }
    
    start_time = time.time()
    for i in range(iterations):
        generate_enhanced_browser_data(session_state, context="profile")
    end_time = time.time()
    
    avg_time = (end_time - start_time) / iterations * 1000
    print(f"  {iterations} 次生成平均耗时: {avg_time:.2f}ms")

def main():
    """主测试函数"""
    print("🚀 纯协议增强版测试套件")
    print("=" * 60)
    
    tests = [
        ("完整注册流程测试", test_pure_enhanced),
        ("指纹生成测试", test_fingerprint_generation),
        ("浏览器数据生成测试", test_browser_data_generation),
        ("性能基准测试", benchmark_performance)
    ]
    
    print("可用测试:")
    for i, (name, _) in enumerate(tests, 1):
        print(f"  {i}. {name}")
    
    print("\n选择测试模式:")
    print("1. 完整注册流程测试")
    print("2. 指纹生成测试")
    print("3. 浏览器数据生成测试")
    print("4. 性能基准测试")
    print("5. 运行所有测试")
    
    try:
        choice = input("请输入选择 (1-5): ").strip()
    except KeyboardInterrupt:
        print("\n\n👋 测试取消")
        return
    
    if choice == "1":
        test_pure_enhanced()
    elif choice == "2":
        test_fingerprint_generation()
    elif choice == "3":
        test_browser_data_generation()
    elif choice == "4":
        benchmark_performance()
    elif choice == "5":
        for name, test_func in tests:
            print(f"\n{'='*20} {name} {'='*20}")
            test_func()
    else:
        print("❌ 无效选择，运行完整注册流程测试")
        test_pure_enhanced()
    
    print("\n🎉 测试完成!")

if __name__ == "__main__":
    main()
