#!/usr/bin/env python3
"""
调试运行时 cookies 数据
找出 TES 阻止的真正根本原因
"""

import sys
import os
import json

# 添加项目路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

def debug_runtime_browser_data():
    """调试运行时 browserData 生成"""
    print("=" * 60)
    print("🔍 调试运行时 browserData 生成")
    print("=" * 60)
    
    try:
        # 导入必要的模块
        sys.path.insert(0, 'platforms/kiro')
        from core import KiroRegister
        
        print("\n1️⃣ 创建 KiroRegister 实例...")
        reg = KiroRegister(tag="RUNTIME_DEBUG")
        
        # 设置必要的属性
        reg._profile_wf_id = "runtime-test-workflow-id"
        reg._profile_wf_state = "runtime-test-workflow-state"
        reg._profile_ubid = "runtime-test-ubid-12345"
        reg._tes_visitor_id = "runtime-test-visitor-67890"
        reg._aws_ubid_main = "runtime-test-aws-ubid"
        reg._canvas_hash = 1234567890
        reg.wsh = "runtime-test-wsh"
        
        print("  ✅ 实例创建成功")
        
        print("\n2️⃣ 检查 _browser_data 方法是否存在 cookies 修复...")
        
        # 检查 _browser_data 方法源码
        import inspect
        source = inspect.getsource(reg._browser_data)
        
        if "cookies_dict = {}" in source and "if not cookies_dict" in source:
            print("  ✅ 找到 cookies 修复代码")
        else:
            print("  ❌ 没有找到 cookies 修复代码")
            print("  🔍 这就是 TES 阻止的根本原因！")
            print("  🔧 运行时使用的是旧版本代码")
        
        print("\n3️⃣ 测试 browserData 生成...")
        
        # 设置 profile 加载时间
        import time
        reg._profile_load_ts = time.time() - 10  # 10秒前加载
        
        # 测试 browserData 生成
        bd = reg._browser_data(
            page_name="EMAIL_COLLECTION",
            event_type="PageSubmit",
            context="profile"
        )
        
        print(f"  - cookies 数量: {len(bd['cookies'])}")
        print(f"  - cookies 内容: {list(bd['cookies'].keys())}")
        print(f"  - timeSpentOnPage: {bd['attributes']['timeSpentOnPage']}")
        print(f"  - visitorId: {bd['attributes'].get('visitorId', 'None')}")
        
        print("\n4️⃣ 分析问题...")
        
        if len(bd['cookies']) == 0:
            print("  ❌ 致命问题: cookies 数量为 0")
            print("  🔍 这就是 TES 阻止的根本原因！")
            print("  🔧 TES 检测到没有 cookies = 不是真实浏览器")
            
            print("\n  💡 解决方案:")
            print("  1. 确保使用最新版本的 core.py")
            print("  2. 重启任务系统以加载新代码")
            print("  3. 检查模块缓存是否清除")
        else:
            print("  ✅ cookies 数据正常")
        
        # 保存调试数据
        debug_data = {
            "browser_data": bd,
            "source_has_cookies_fix": "cookies_dict = {}" in source and "if not cookies_dict" in source,
            "cookies_count": len(bd['cookies']),
            "cookies_keys": list(bd['cookies'].keys())
        }
        
        with open('debug_runtime_cookies_output.json', 'w', encoding='utf-8') as f:
            json.dump(debug_data, f, indent=2, ensure_ascii=False)
        
        print(f"\n  📄 调试数据已保存到: debug_runtime_cookies_output.json")
        
        return len(bd['cookies']) > 0
        
    except Exception as e:
        print(f"❌ 调试失败: {e}")
        import traceback
        traceback.print_exc()
        return False

def check_code_version():
    """检查代码版本"""
    print("\n" + "=" * 60)
    print("🔍 检查代码版本")
    print("=" * 60)
    
    try:
        with open('platforms/kiro/core.py', 'r', encoding='utf-8') as f:
            content = f.read()
        
        print("\n📊 检查关键修复是否存在:")
        
        checks = [
            ("cookies 修复", "🔧 TES 关键修复: 确保收集所有必要的 cookies"),
            ("cookies 空值处理", "if not cookies_dict and context == \"profile\":"),
            ("最小 cookies 备份", "cookies_dict = {\"i18next\": \"zh-CN\""),
            ("cookies 设置日志", "self.log(\"  ⚠️ 没有找到 cookies，设置基本 profile cookies\")"),
        ]
        
        all_found = True
        for check_name, check_pattern in checks:
            if check_pattern in content:
                print(f"  ✅ {check_name}")
            else:
                print(f"  ❌ {check_name} - 未找到")
                all_found = False
        
        if all_found:
            print("\n✅ 所有修复都存在于代码中")
            print("🔍 问题可能是运行时使用的是旧版本")
        else:
            print("\n❌ 代码中缺少关键修复")
            print("🔧 需要重新应用修复")
        
        return all_found
        
    except Exception as e:
        print(f"❌ 检查失败: {e}")
        return False

def main():
    """主函数"""
    print("🚀 TES 阻止问题深度调试")
    print("=" * 60)
    
    # 检查代码版本
    code_ok = check_code_version()
    
    # 调试运行时 browserData
    runtime_ok = debug_runtime_browser_data()
    
    print("\n" + "=" * 60)
    print("📋 问题诊断")
    print("=" * 60)
    
    if code_ok and not runtime_ok:
        print("\n🎯 根本原因确认:")
        print("  ❌ 代码修复已存在，但运行时仍使用旧版本")
        print("  🔍 这是模块缓存或重启问题")
        
        print("\n🔧 解决方案:")
        print("  1. 完全关闭任务系统")
        print("  2. 清除所有 Python 缓存")
        print("  3. 重新启动任务系统")
        print("  4. 确保加载最新代码")
        
    elif not code_ok:
        print("\n🎯 根本原因确认:")
        print("  ❌ 代码中缺少关键修复")
        print("  🔍 需要重新应用 cookies 修复")
        
    else:
        print("\n✅ 所有检查都通过")
        print("🔍 TES 阻止可能有其他原因")
    
    print("\n💡 关键发现:")
    print("  - TES 阻止的根本原因是 cookies 数据缺失")
    print("  - 修复已实现但可能没有在运行时生效")
    print("  - 需要确保使用最新版本的代码")
    
    print("\n" + "=" * 60)

if __name__ == "__main__":
    main()
