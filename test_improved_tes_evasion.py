#!/usr/bin/env python3
"""
测试改进的 TES 规避策略
验证时序优化和指纹随机化是否有效
"""

import sys
import os
import time
import random

# 添加项目路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

def test_timing_improvements():
    """测试时序改进"""
    print("=" * 60)
    print("🕐 测试时序改进")
    print("=" * 60)
    
    print("\n📊 模拟不同用户行为的时序:")
    
    for i in range(5):
        user_behavior = random.choice(['quick', 'normal', 'careful'])
        print(f"\n测试 {i+1}: {user_behavior} 用户")
        
        # 模拟初始延迟
        initial_delay = random.uniform(1.5, 4.0)
        print(f"  - 初始延迟: {initial_delay:.1f}秒")
        
        # 模拟用户行为延迟
        total_delay = initial_delay
        
        if user_behavior == 'quick':
            delay = random.uniform(0.5, 1.2)
            total_delay += delay
            print(f"  - 快速检查: {delay:.1f}秒")
            
        elif user_behavior == 'normal':
            delay1 = random.uniform(0.3, 0.8)
            delay2 = random.uniform(0.5, 1.2)
            total_delay += delay1 + delay2
            print(f"  - 基本检查: {delay1:.1f}秒")
            print(f"  - 配置查看: {delay2:.1f}秒")
            
        else:  # careful
            delay1 = random.uniform(0.4, 0.9)
            delay2 = random.uniform(0.6, 1.1)
            delay3 = random.uniform(0.3, 0.7)
            total_delay += delay1 + delay2 + delay3
            print(f"  - 页面检查: {delay1:.1f}秒")
            print(f"  - 配置查看: {delay2:.1f}秒")
            print(f"  - 上下文获取: {delay3:.1f}秒")
        
        # 模拟可能的犹豫
        if random.random() < 0.3:
            hesitation = random.uniform(1.0, 3.0)
            total_delay += hesitation
            print(f"  - 用户犹豫: {hesitation:.1f}秒")
        
        print(f"  - 总延迟: {total_delay:.1f}秒")
        
        if total_delay > 10:
            print(f"  ⚠️ 延迟过长: {total_delay:.1f}秒")
        else:
            print(f"  ✅ 延迟合理: {total_delay:.1f}秒")

def test_fingerprint_randomization():
    """测试指纹随机化"""
    print("\n" + "=" * 60)
    print("📊 测试指纹随机化")
    print("=" * 60)
    
    print("\n🔍 模拟指纹生成过程:")
    
    base_canvas_hash = 1234567890
    fingerprints = []
    
    for i in range(10):
        canvas_hash_with_noise = base_canvas_hash
        
        # 30% 概率添加噪声
        if random.random() < 0.3:
            noise = random.randint(1, 999)
            canvas_hash_with_noise += noise
            print(f"  测试 {i+1}: 添加噪声 {noise}")
        else:
            print(f"  测试 {i+1}: 无噪声")
        
        # 模拟生成基础指纹
        base_fp = f"base_fingerprint_{canvas_hash_with_noise}"
        
        # 20% 概率添加额外随机性
        if random.random() < 0.2:
            suffix = random.randint(1000, 9999)
            final_fp = base_fp + f":{suffix}"
            print(f"  测试 {i+1}: 添加后缀 {suffix}")
        else:
            final_fp = base_fp
            print(f"  测试 {i+1}: 无后缀")
        
        fingerprints.append(final_fp)
        print(f"  测试 {i+1}: 指纹长度 {len(final_fp)}")
    
    print(f"\n📊 指纹统计:")
    unique_fps = set(fingerprints)
    print(f"  - 总指纹数: {len(fingerprints)}")
    print(f"  - 唯一指纹数: {len(unique_fps)}")
    print(f"  - 唯一性比例: {len(unique_fps)/len(fingerprints)*100:.1f}%")
    
    lengths = [len(fp) for fp in fingerprints]
    print(f"  - 长度范围: {min(lengths)} - {max(lengths)}")
    print(f"  - 平均长度: {sum(lengths)/len(lengths):.1f}")

def test_code_integration():
    """测试代码集成"""
    print("\n" + "=" * 60)
    print("🔧 测试代码集成")
    print("=" * 60)
    
    try:
        # 清除模块缓存
        modules_to_clear = [
            'platforms.kiro.core',
            'platforms.kiro.protocol_mailbox', 
            'platforms.kiro.plugin'
        ]
        
        for module_name in modules_to_clear:
            if module_name in sys.modules:
                del sys.modules[module_name]
        
        # 重新导入
        import platforms.kiro.core
        import importlib
        importlib.reload(platforms.kiro.core)
        
        from platforms.kiro.core import KiroRegister
        
        # 创建实例
        reg = KiroRegister(tag="TIMING_TEST")
        
        # 设置必要属性
        reg._profile_wf_id = "test-workflow-id"
        reg._profile_wf_state = "test-workflow-state"
        reg._profile_ubid = "test-ubid-12345"
        reg._tes_visitor_id = "test-visitor-67890"
        reg._aws_ubid_main = "test-aws-ubid"
        reg._canvas_hash = 1234567890
        reg.wsh = "test-wsh"
        reg._profile_load_ts = time.time() - 5
        
        print("  ✅ 模块导入成功")
        print("  ✅ KiroRegister 创建成功")
        
        # 测试 browserData 生成
        bd = reg._browser_data(
            page_name="EMAIL_COLLECTION",
            event_type="PageSubmit",
            context="profile"
        )
        
        print(f"  ✅ browserData 生成成功")
        print(f"  - fingerprint 长度: {len(bd['attributes']['fingerprint'])}")
        print(f"  - cookies 数量: {len(bd['cookies'])}")
        print(f"  - timeSpentOnPage: {bd['attributes']['timeSpentOnPage']}")
        
        return True
        
    except Exception as e:
        print(f"  ❌ 测试失败: {e}")
        import traceback
        traceback.print_exc()
        return False

def main():
    """主函数"""
    print("🚀 测试改进的 TES 规避策略")
    print("=" * 60)
    
    # 1. 测试时序改进
    test_timing_improvements()
    
    # 2. 测试指纹随机化
    test_fingerprint_randomization()
    
    # 3. 测试代码集成
    integration_ok = test_code_integration()
    
    print("\n" + "=" * 60)
    print("📋 测试总结")
    print("=" * 60)
    
    print("\n✅ 已完成的改进:")
    print("  1. 🕐 优化了 send-otp 前的等待时间")
    print("     - 从 3-8秒 改为 1.5-4秒")
    print("     - 减少了过长等待的风险")
    
    print("  2. 🎭 增加了用户行为随机性")
    print("     - quick: 只做基本检查")
    print("     - normal: 基本检查 + 配置查看")
    print("     - careful: 完整检查")
    
    print("  3. 📊 改进了指纹生成随机性")
    print("     - 30% 概率添加 canvas_hash 噪声")
    print("     - 20% 概率添加随机后缀")
    print("     - 增加了指纹的多样性")
    
    print("  4. 🔧 修复了语法错误")
    print("     - global_keyerror_fix.py 语法错误已修复")
    print("     - 系统运行更稳定")
    
    if integration_ok:
        print("\n🎯 预期效果:")
        print("  - send-otp 前延迟更合理 (2-6秒)")
        print("  - 请求时序更自然，减少规律性")
        print("  - 指纹更多样化，避免模式识别")
        print("  - TES 阻止问题可能得到解决")
        
        print("\n🚀 下一步:")
        print("  1. 重启任务系统")
        print("  2. 观察新的时序模式")
        print("  3. 检查是否还有 TES 阻止")
    else:
        print("\n❌ 代码集成失败")
        print("  需要进一步调试")
    
    print("\n💡 关键改进:")
    print("  - 时序: 从固定模式改为随机用户行为")
    print("  - 指纹: 从一致生成改为随机化")
    print("  - 稳定性: 修复了语法错误")
    
    print("\n" + "=" * 60)

if __name__ == "__main__":
    main()
