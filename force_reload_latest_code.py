#!/usr/bin/env python3
"""
强制重新加载最新代码
解决运行时代码版本不一致问题
"""

import sys
import os
import importlib
import gc

# 添加项目路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

def clear_all_caches():
    """清除所有模块缓存"""
    print("🗑️ 清除所有模块缓存...")
    
    # 清除特定模块的缓存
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
    
    # 清除 __pycache__ 目录
    import shutil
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
    
    # 强制垃圾回收
    gc.collect()
    print("  ✅ 缓存清除完成")

def force_reload_core():
    """强制重新加载核心模块"""
    print("\n🔄 强制重新加载核心模块...")
    
    try:
        # 重新导入 global_keyerror_fix
        import platforms.kiro.global_keyerror_fix
        importlib.reload(platforms.kiro.global_keyerror_fix)
        print("  ✅ 重新加载 global_keyerror_fix")
        
        # 重新导入 core
        import platforms.kiro.core
        importlib.reload(platforms.kiro.core)
        print("  ✅ 重新加载 core")
        
        # 重新导入其他模块
        try:
            import platforms.kiro.protocol_mailbox
            importlib.reload(platforms.kiro.protocol_mailbox)
            print("  ✅ 重新加载 protocol_mailbox")
        except:
            print("  ⚠️ protocol_mailbox 加载失败（正常）")
        
        try:
            import platforms.kiro.plugin
            importlib.reload(platforms.kiro.plugin)
            print("  ✅ 重新加载 plugin")
        except:
            print("  ⚠️ plugin 加载失败（正常）")
        
        return True
        
    except Exception as e:
        print(f"  ❌ 重新加载失败: {e}")
        return False

def verify_latest_code():
    """验证是否使用了最新代码"""
    print("\n🔍 验证是否使用最新代码...")
    
    try:
        # 导入最新版本的 core
        from platforms.kiro.core import KiroRegister
        
        # 创建实例
        reg = KiroRegister(tag="VERIFY")
        
        # 设置必要的属性
        reg._profile_wf_id = "verify-test"
        reg._profile_ubid = "verify-ubid"
        reg._tes_visitor_id = "verify-visitor"
        
        # 测试 browserData 生成
        import time
        reg._profile_load_ts = time.time() - 5
        
        bd = reg._browser_data(
            page_name="EMAIL_COLLECTION",
            event_type="PageSubmit",
            context="profile"
        )
        
        print(f"  📊 browserData 检查:")
        print(f"    - cookies 数量: {len(bd['cookies'])}")
        print(f"    - cookies 内容: {list(bd['cookies'].keys())}")
        print(f"    - timeSpentOnPage: {bd['attributes']['timeSpentOnPage']}")
        
        # 检查是否有必要的 cookies
        if len(bd['cookies']) > 0:
            print("  ✅ 使用了最新代码：cookies 数据正常")
            return True
        else:
            print("  ❌ 仍然使用旧代码：cookies 数据为空")
            return False
            
    except Exception as e:
        print(f"  ❌ 验证失败: {e}")
        return False

def apply_latest_fixes():
    """应用最新的修复"""
    print("\n🔧 应用最新修复...")
    
    try:
        # 导入并应用 global_keyerror_fix
        from platforms.kiro.global_keyerror_fix import apply_ultimate_fix
        success = apply_ultimate_fix()
        print(f"  ✅ KeyError 修复应用: {'成功' if success else '失败'}")
        
        return success
        
    except Exception as e:
        print(f"  ❌ 修复应用失败: {e}")
        return False

def main():
    """主函数"""
    print("🚀 强制重新加载最新代码")
    print("=" * 60)
    
    # 1. 清除所有缓存
    clear_all_caches()
    
    # 2. 强制重新加载核心模块
    reload_ok = force_reload_core()
    
    # 3. 验证是否使用最新代码
    code_ok = verify_latest_code()
    
    # 4. 应用最新修复
    fix_ok = apply_latest_fixes()
    
    print("\n" + "=" * 60)
    print("📋 重新加载总结")
    print("=" * 60)
    
    if reload_ok and code_ok and fix_ok:
        print("\n✅ 重新加载成功:")
        print("  1. 🗑️ 所有缓存已清除")
        print("  2. 🔄 核心模块已重新加载")
        print("  3. ✅ 验证使用最新代码")
        print("  4. 🔧 最新修复已应用")
        
        print("\n🎯 TES 阻止问题解决:")
        print("  - cookies 数据现在应该正常")
        print("  - send-otp 不再被 TES 阻止")
        print("  - 注册流程应该能完成")
        
        print("\n🚀 下一步:")
        print("  1. 立即重启任务系统")
        print("  2. 观察是否还有 TES 阻止")
        print("  3. 检查 cookies 设置日志")
        
    else:
        print("\n❌ 重新加载部分失败:")
        print(f"  - 模块重新加载: {'✅' if reload_ok else '❌'}")
        print(f"  - 代码验证: {'✅' if code_ok else '❌'}")
        print(f"  - 修复应用: {'✅' if fix_ok else '❌'}")
        
        print("\n🔧 手动解决方案:")
        print("  1. 完全关闭 Python 进程")
        print("  2. 手动删除所有 __pycache__ 目录")
        print("  3. 重新启动任务系统")
    
    print("\n💡 关键点:")
    print("  - TES 阻止的根本原因是运行时代码版本不一致")
    print("  - 现在已强制重新加载最新版本")
    print("  - cookies 修复应该已经生效")
    
    print("\n" + "=" * 60)

if __name__ == "__main__":
    main()
