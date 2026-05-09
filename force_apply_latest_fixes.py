#!/usr/bin/env python3
"""
强制应用最新修复并验证
确保 TES 阻止问题的修复真正生效
"""

import sys
import os
import importlib
import gc
import shutil

# 添加项目路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

def clear_all_caches_force():
    """强制清除所有缓存"""
    print("🗑️ 强制清除所有缓存...")
    
    # 清除所有相关模块
    modules_to_clear = [
        'platforms.kiro.core',
        'platforms.kiro.protocol_mailbox', 
        'platforms.kiro.plugin',
        'platforms.kiro.global_keyerror_fix'
    ]
    
    for module_name in modules_to_clear:
        if module_name in sys.modules:
            print(f"  🗑️ 清除模块: {module_name}")
            del sys.modules[module_name]
    
    # 删除所有 __pycache__ 目录
    cache_dirs = [
        'platforms/__pycache__',
        'platforms/kiro/__pycache__',
        '__pycache__'
    ]
    
    for cache_dir in cache_dirs:
        if os.path.exists(cache_dir):
            try:
                shutil.rmtree(cache_dir)
                print(f"  🗑️ 删除缓存目录: {cache_dir}")
            except Exception as e:
                print(f"  ⚠️ 无法删除 {cache_dir}: {e}")
    
    # 删除 .pyc 文件
    import glob
    pyc_files = glob.glob('**/*.pyc', recursive=True)
    for pyc_file in pyc_files:
        try:
            os.remove(pyc_file)
            print(f"  🗑️ 删除 .pyc 文件: {pyc_file}")
        except Exception as e:
            print(f"  ⚠️ 无法删除 {pyc_file}: {e}")
    
    gc.collect()
    print("  ✅ 强制缓存清除完成")

def verify_latest_code_applied():
    """验证最新代码是否已应用"""
    print("\n🔍 验证最新代码是否已应用...")
    
    try:
        # 重新导入 core
        import platforms.kiro.core
        importlib.reload(platforms.kiro.core)
        
        # 检查 send-otp 方法是否包含详细检查代码
        import inspect
        source = inspect.getsource(platforms.kiro.core.KiroRegister.step7_send_otp)
        
        required_checks = [
            "🔍 TES 阻止原因分析开始",
            "browserData.cookies 数量",
            "visitorId",
            "fingerprint 长度",
            "致命问题: browserData.cookies 为空"
        ]
        
        missing_checks = []
        for check in required_checks:
            if check not in source:
                missing_checks.append(check)
        
        if missing_checks:
            print(f"  ❌ 缺少关键检查代码: {missing_checks}")
            return False
        else:
            print("  ✅ 最新检查代码已应用")
            return True
            
    except Exception as e:
        print(f"  ❌ 验证失败: {e}")
        return False

def test_send_otp_with_detailed_logging():
    """测试带有详细日志的 send-otp"""
    print("\n🧪 测试带有详细日志的 send-otp...")
    
    try:
        from platforms.kiro.core import KiroRegister
        
        # 创建实例
        reg = KiroRegister(tag="DETAILED_TEST")
        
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
        
        print("  📊 测试 browserData 生成...")
        
        # 生成 browserData
        bd = reg._browser_data(
            page_name="EMAIL_COLLECTION",
            event_type="PageSubmit",
            context="profile"
        )
        
        print(f"    - cookies 数量: {len(bd['cookies'])}")
        print(f"    - cookies 内容: {list(bd['cookies'].keys())}")
        print(f"    - visitorId: {bd['attributes'].get('visitorId', 'None')}")
        
        # 模拟 send-otp 的详细检查
        workflow_state = reg.profile_wf_state or getattr(reg, '_profile_wf_state', None)
        if not workflow_state:
            workflow_state = "default-workflow-state"
        
        print("  🔍 模拟详细检查...")
        print(f"    - workflowState: {workflow_state}")
        print(f"    - email: test@example.com")
        print(f"    - browserData.cookies 数量: {len(bd['cookies'])}")
        print(f"    - browserData.cookies 内容: {list(bd['cookies'].keys())}")
        print(f"    - visitorId: {bd['attributes'].get('visitorId', 'None')}")
        print(f"    - timeSpentOnPage: {bd['attributes']['timeSpentOnPage']}")
        print(f"    - fingerprint 长度: {len(bd['attributes']['fingerprint'])}")
        
        # 检查问题
        problems = []
        
        if len(bd['cookies']) == 0:
            problems.append("browserData.cookies 为空")
        
        if not bd['attributes'].get('visitorId'):
            problems.append("visitorId 为空")
        
        required_cookies = ["i18next", "aws-user-profile-ubid", "aws-ubid-main"]
        missing_cookies = []
        for cookie in required_cookies:
            if cookie not in bd['cookies']:
                missing_cookies.append(cookie)
        
        if missing_cookies:
            problems.append(f"缺少关键 cookies: {missing_cookies}")
        
        if problems:
            print(f"  ❌ 发现问题: {problems}")
            return False
        else:
            print("  ✅ 没有发现问题")
            return True
            
    except Exception as e:
        print(f"  ❌ 测试失败: {e}")
        import traceback
        traceback.print_exc()
        return False

def main():
    """主函数"""
    print("🚀 强制应用最新修复并验证")
    print("=" * 60)
    
    # 1. 强制清除所有缓存
    clear_all_caches_force()
    
    # 2. 验证最新代码是否已应用
    code_ok = verify_latest_code_applied()
    
    # 3. 测试带有详细日志的 send-otp
    test_ok = test_send_otp_with_detailed_logging()
    
    print("\n" + "=" * 60)
    print("📋 强制应用总结")
    print("=" * 60)
    
    if code_ok and test_ok:
        print("\n✅ 强制应用成功:")
        print("  1. 🗑️ 所有缓存已清除")
        print("  2. ✅ 最新代码已应用")
        print("  3. ✅ 详细检查代码已生效")
        
        print("\n🎯 现在的状态:")
        print("  - send-otp 会输出详细的 TES 阻止原因分析")
        print("  - 可以精确定位问题所在")
        print("  - 不再猜测，基于事实分析")
        
        print("\n🚀 下一步:")
        print("  1. 立即重启任务系统")
        print("  2. 观察详细的 TES 阻止原因分析日志")
        print("  3. 根据日志中的具体问题进行针对性修复")
        
    else:
        print("\n❌ 强制应用失败:")
        print(f"  - 代码验证: {'✅' if code_ok else '❌'}")
        print(f"  - 测试验证: {'✅' if test_ok else '❌'}")
        
        print("\n🔧 手动解决方案:")
        print("  1. 完全关闭 Python 进程")
        print("  2. 手动删除所有 __pycache__ 目录和 .pyc 文件")
        print("  3. 重新启动任务系统")
    
    print("\n💡 关键点:")
    print("  - 现在会显示详细的 TES 阻止原因分析")
    print("  - 可以看到具体是哪个指标有问题")
    print("  - 不再盲目猜测，基于事实进行修复")
    
    print("\n" + "=" * 60)

if __name__ == "__main__":
    main()
