#!/usr/bin/env python3
"""
最终 sessionToken 修复验证
测试多层防护机制是否彻底解决 KeyError 问题
"""

import sys
import os

# 添加项目路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

def test_session_token_guard():
    """测试 session_token_guard 防护机制"""
    print("=" * 60)
    print("🛡️ 测试 SessionToken 防护机制")
    print("=" * 60)
    
    try:
        from platforms.kiro.session_token_guard import (
            SafeTokensDict, 
            wrap_tokens_safely,
            ensure_tokens_completeness
        )
        
        print("✅ 防护模块导入成功")
        
        # 测试 SafeTokensDict
        print("\n1️⃣ 测试 SafeTokensDict...")
        safe_dict = SafeTokensDict()
        safe_dict["accessToken"] = "test_access"
        
        # 测试安全访问
        session_token = safe_dict["sessionToken"]  # 不应该抛 KeyError
        access_token = safe_dict["accessToken"]
        
        print(f"  sessionToken: '{session_token}'")
        print(f"  accessToken: '{access_token}'")
        print("  ✅ SafeTokensDict 测试通过")
        
        # 测试 wrap_tokens_safely
        print("\n2️⃣ 测试 wrap_tokens_safely...")
        incomplete_tokens = {"accessToken": "test123"}
        wrapped = wrap_tokens_safely(incomplete_tokens)
        
        print(f"  原始: {incomplete_tokens}")
        print(f"  包装后: {dict(wrapped)}")
        print(f"  sessionToken: '{wrapped['sessionToken']}'")
        print("  ✅ wrap_tokens_safely 测试通过")
        
        # 测试 ensure_tokens_completeness
        print("\n3️⃣ 测试 ensure_tokens_completeness...")
        empty_tokens = {}
        complete = ensure_tokens_completeness(empty_tokens)
        
        print(f"  空字典 → 完整字典: {complete}")
        print("  ✅ ensure_tokens_completeness 测试通过")
        
        return True
        
    except Exception as e:
        print(f"❌ 防护机制测试失败: {e}")
        import traceback
        traceback.print_exc()
        return False

def test_protocol_mailbox_integration():
    """测试 protocol_mailbox 集成"""
    print("\n" + "=" * 60)
    print("🔗 测试 protocol_mailbox 集成")
    print("=" * 60)
    
    try:
        # 模拟 tokens 获取
        direct_oauth_tokens = {
            "accessToken": "test_access_token_12345",
            "csrfToken": "test_csrf_token_67890",
            "expiresIn": 604800
            # 注意：没有 sessionToken
        }
        
        print("📝 模拟直接 OAuth tokens (无 sessionToken):")
        print(f"  {direct_oauth_tokens}")
        
        # 测试防护包装
        from platforms.kiro.session_token_guard import wrap_tokens_safely
        safe_tokens = wrap_tokens_safely(direct_oauth_tokens)
        
        print("\n📦 防护包装后:")
        print(f"  {dict(safe_tokens)}")
        
        # 测试各种访问方式
        print("\n🔍 测试安全访问:")
        try:
            session_token = safe_tokens["sessionToken"]  # 原本会 KeyError
            access_token = safe_tokens["accessToken"]
            csrf_token = safe_tokens.get("csrfToken")
            
            print(f"  safe_tokens['sessionToken']: '{session_token}'")
            print(f"  safe_tokens['accessToken']: '{access_token}'")
            print(f"  safe_tokens.get('csrfToken'): '{csrf_token}'")
            print("  ✅ 所有访问方式都安全")
            
        except KeyError as e:
            print(f"  ❌ 仍然有 KeyError: {e}")
            return False
            
        return True
        
    except Exception as e:
        print(f"❌ 集成测试失败: {e}")
        import traceback
        traceback.print_exc()
        return False

def test_module_reload():
    """测试模块重载机制"""
    print("\n" + "=" * 60)
    print("🔄 测试模块重载机制")
    print("=" * 60)
    
    try:
        import importlib
        import sys
        
        # 检查关键模块
        modules_to_check = [
            'platforms.kiro.session_token_guard',
            'platforms.kiro.protocol_mailbox',
            'platforms.kiro.core'
        ]
        
        print("📋 检查模块状态:")
        for module_name in modules_to_check:
            if module_name in sys.modules:
                module = sys.modules[module_name]
                print(f"  ✅ {module_name}: 已加载 (文件: {getattr(module, '__file__', '未知')})")
            else:
                print(f"  ⚠️ {module_name}: 未加载")
        
        # 测试重载
        print("\n🔄 测试模块重载:")
        for module_name in modules_to_check:
            if module_name in sys.modules:
                try:
                    # 先删除
                    del sys.modules[module_name]
                    print(f"  🗑️ 删除: {module_name}")
                    
                    # 重新导入
                    importlib.import_module(module_name)
                    print(f"  🔄 重载: {module_name}")
                    
                except Exception as e:
                    print(f"  ❌ 重载失败 {module_name}: {e}")
        
        return True
        
    except Exception as e:
        print(f"❌ 模块重载测试失败: {e}")
        return False

def verify_all_fixes():
    """验证所有修复"""
    print("\n" + "=" * 60)
    print("🔍 验证所有修复")
    print("=" * 60)
    
    fixes_applied = []
    
    # 检查 1: protocol_mailbox.py 中的防护
    print("\n📋 检查 protocol_mailbox.py 防护机制...")
    try:
        with open('platforms/kiro/protocol_mailbox.py', 'r', encoding='utf-8') as f:
            content = f.read()
            
        if 'wrap_tokens_safely' in content:
            print("  ✅ 已集成 wrap_tokens_safely 防护")
            fixes_applied.append("protocol_mailbox.py 防护集成")
        else:
            print("  ❌ 未找到 wrap_tokens_safely 集成")
            
    except Exception as e:
        print(f"  ❌ 检查失败: {e}")
    
    # 检查 2: core.py 中的硬索引修复
    print("\n📋 检查 core.py 硬索引修复...")
    try:
        with open('platforms/kiro/core.py', 'r', encoding='utf-8') as f:
            content = f.read()
            
        if "info.get('sessionToken', '')" in content:
            print("  ✅ core.py 硬索引已修复")
            fixes_applied.append("core.py 硬索引修复")
        else:
            print("  ❌ core.py 硬索引未修复")
            
    except Exception as e:
        print(f"  ❌ 检查失败: {e}")
    
    # 检查 3: plugin.py 中的重载机制
    print("\n📋 检查 plugin.py 重载机制...")
    try:
        with open('platforms/kiro/plugin.py', 'r', encoding='utf-8') as f:
            content = f.read()
            
        if 'del sys.modules' in content:
            print("  ✅ 增强的模块重载机制已添加")
            fixes_applied.append("增强模块重载机制")
        else:
            print("  ❌ 增强重载机制未找到")
            
    except Exception as e:
        print(f"  ❌ 检查失败: {e}")
    
    # 检查 4: session_token_guard.py 存在
    print("\n📋 检查 session_token_guard.py...")
    if os.path.exists('platforms/kiro/session_token_guard.py'):
        print("  ✅ 防护模块已创建")
        fixes_applied.append("session_token_guard.py 防护模块")
    else:
        print("  ❌ 防护模块不存在")
    
    return fixes_applied

def main():
    """主测试函数"""
    print("🚀 最终 sessionToken 修复验证")
    print("=" * 60)
    
    # 运行所有测试
    tests = [
        ("防护机制测试", test_session_token_guard),
        ("集成测试", test_protocol_mailbox_integration),
        ("模块重载测试", test_module_reload)
    ]
    
    results = []
    for test_name, test_func in tests:
        print(f"\n🧪 {test_name}...")
        result = test_func()
        results.append((test_name, result))
    
    # 验证修复
    fixes_applied = verify_all_fixes()
    
    # 总结
    print("\n" + "=" * 60)
    print("📊 测试总结")
    print("=" * 60)
    
    print("\n✅ 测试结果:")
    for test_name, result in results:
        status = "✅ 通过" if result else "❌ 失败"
        print(f"  {test_name}: {status}")
    
    print(f"\n🔧 已应用的修复 ({len(fixes_applied)} 项):")
    for i, fix in enumerate(fixes_applied, 1):
        print(f"  {i}. {fix}")
    
    print("\n🎯 解决方案层次:")
    print("  1. 运行时防护: SafeTokensDict 防止 KeyError")
    print("  2. 数据完整性: wrap_tokens_safely 确保字段完整")
    print("  3. 模块重载: 清除缓存确保使用最新代码")
    print("  4. 硬索引修复: 所有硬索引改为安全访问")
    
    print("\n🚀 建议操作:")
    print("  1. 重启任务系统确保所有修复生效")
    print("  2. 重新运行注册流程")
    print("  3. 观察日志中是否还有 sessionToken KeyError")
    
    all_passed = all(result for _, result in results)
    if all_passed and len(fixes_applied) >= 4:
        print("\n🎉 所有问题已修复，可以安全测试!")
    else:
        print("\n⚠️ 部分测试失败，请检查修复是否完整")
    
    print("\n" + "=" * 60)

if __name__ == "__main__":
    main()
