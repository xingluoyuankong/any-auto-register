#!/usr/bin/env python3
"""
测试请求头分析代码
验证 TES 阻止问题的根本原因是否在请求头
"""

import sys
import os
import importlib
import gc
import shutil

# 添加项目路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

def clear_caches_and_reload():
    """清除缓存并重新加载"""
    print("🗑️ 清除缓存并重新加载...")
    
    # 清除模块缓存
    modules_to_clear = [
        'platforms.kiro.core',
        'platforms.kiro.protocol_mailbox', 
        'platforms.kiro.plugin',
        'platforms.kiro.global_keyerror_fix'
    ]
    
    for module_name in modules_to_clear:
        if module_name in sys.modules:
            del sys.modules[module_name]
    
    # 删除 __pycache__ 目录
    cache_dirs = [
        'platforms/__pycache__',
        'platforms/kiro/__pycache__',
        '__pycache__'
    ]
    
    for cache_dir in cache_dirs:
        if os.path.exists(cache_dir):
            try:
                shutil.rmtree(cache_dir)
            except:
                pass
    
    gc.collect()
    print("  ✅ 缓存清除完成")

def test_headers_analysis():
    """测试请求头分析"""
    print("\n🧪 测试请求头分析...")
    
    try:
        # 重新导入 core
        import platforms.kiro.core
        importlib.reload(platforms.kiro.core)
        
        from platforms.kiro.core import KiroRegister
        
        # 创建实例
        reg = KiroRegister(tag="HEADERS_TEST")
        
        # 设置必要属性
        reg._profile_wf_id = "test-workflow-id"
        reg._profile_wf_state = "test-workflow-state"
        reg._profile_ubid = "test-ubid-12345"
        reg._tes_visitor_id = "test-visitor-67890"
        reg._aws_ubid_main = "test-aws-ubid"
        reg._canvas_hash = 1234567890
        reg.wsh = "test-wsh"
        
        # 设置 profile 加载时间
        import time
        reg._profile_load_ts = time.time() - 5
        
        print("  📊 测试 _profile_headers 方法...")
        
        # 测试请求头生成
        headers = reg._profile_headers()
        
        print("  🔍 请求头分析:")
        print(f"    - User-Agent: {headers.get('User-Agent', 'None')}")
        print(f"    - Accept: {headers.get('accept', 'None')}")
        print(f"    - Content-Type: {headers.get('content-type', 'None')}")
        print(f"    - Origin: {headers.get('origin', 'None')}")
        print(f"    - Referer: {headers.get('referer', 'None')}")
        
        # 检查是否有异常的请求头
        suspicious_headers = []
        if not headers.get('User-Agent'):
            suspicious_headers.append("缺少 User-Agent")
        if not headers.get('accept'):
            suspicious_headers.append("缺少 Accept")
        if not headers.get('origin'):
            suspicious_headers.append("缺少 Origin")
        if not headers.get('referer'):
            suspicious_headers.append("缺少 Referer")
        
        if suspicious_headers:
            print(f"    ❌ 发现可疑请求头: {suspicious_headers}")
            return False
        else:
            print("    ✅ 请求头正常")
            return True
            
    except Exception as e:
        print(f"  ❌ 测试失败: {e}")
        import traceback
        traceback.print_exc()
        return False

def verify_headers_analysis_code():
    """验证请求头分析代码是否已应用"""
    print("\n🔍 验证请求头分析代码是否已应用...")
    
    try:
        import platforms.kiro.core
        import inspect
        
        source = inspect.getsource(platforms.kiro.core.KiroRegister.step7_send_otp)
        
        required_checks = [
            "请求头和网络特征分析开始",
            "User-Agent: {headers.get('User-Agent', 'None')}",
            "发现可疑请求头",
            "Session cookies 数量"
        ]
        
        missing_checks = []
        for check in required_checks:
            if check not in source:
                missing_checks.append(check)
        
        if missing_checks:
            print(f"  ❌ 缺少请求头分析代码: {missing_checks}")
            return False
        else:
            print("  ✅ 请求头分析代码已应用")
            return True
            
    except Exception as e:
        print(f"  ❌ 验证失败: {e}")
        return False

def main():
    """主函数"""
    print("🚀 测试请求头分析代码")
    print("=" * 60)
    
    # 1. 清除缓存并重新加载
    clear_caches_and_reload()
    
    # 2. 验证请求头分析代码是否已应用
    code_ok = verify_headers_analysis_code()
    
    # 3. 测试请求头分析
    test_ok = test_headers_analysis()
    
    print("\n" + "=" * 60)
    print("📋 测试总结")
    print("=" * 60)
    
    if code_ok and test_ok:
        print("\n✅ 请求头分析代码测试成功:")
        print("  1. ✅ 代码已应用")
        print("  2. ✅ 请求头分析正常")
        
        print("\n🎯 现在的状态:")
        print("  - send-otp 会输出详细的请求头分析")
        print("  - 可以检测请求头异常")
        print("  - 进一步定位 TES 阻止原因")
        
        print("\n🚀 下一步:")
        print("  1. 立即重启任务系统")
        print("  2. 观察详细的请求头分析日志")
        print("  3. 根据请求头问题进行针对性修复")
        
    else:
        print("\n❌ 请求头分析代码测试失败:")
        print(f"  - 代码验证: {'✅' if code_ok else '❌'}")
        print(f"  - 测试验证: {'✅' if test_ok else '❌'}")
        
        print("\n🔧 手动解决方案:")
        print("  1. 完全关闭 Python 进程")
        print("  2. 手动删除所有缓存文件")
        print("  3. 重新启动任务系统")
    
    print("\n💡 关键点:")
    print("  - 现在会分析请求头和网络特征")
    print("  - 可以发现 User-Agent、Origin 等问题")
    print("  - 进一步缩小 TES 阻止原因范围")
    
    print("\n" + "=" * 60)

if __name__ == "__main__":
    main()
