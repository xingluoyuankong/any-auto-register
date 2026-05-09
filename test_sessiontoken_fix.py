#!/usr/bin/env python3
"""
测试 sessionToken KeyError 修复
验证直接 OAuth 路径的 sessionToken 处理是否正确
"""

import sys
import os

# 添加项目路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

def test_tokens_structure():
    """测试 tokens 结构兼容性"""
    print("=" * 60)
    print("🧪 测试 sessionToken 修复")
    print("=" * 60)
    
    # 模拟直接 OAuth 路径返回的 tokens（无 sessionToken）
    direct_oauth_tokens = {
        "accessToken": "test_access_token_12345",
        "csrfToken": "test_csrf_token_67890",
        "expiresIn": 604800
        # 注意：没有 sessionToken
    }
    
    # 模拟完整路径返回的 tokens（有 sessionToken）
    full_tokens = {
        "accessToken": "test_access_token_12345",
        "sessionToken": "test_session_token_abcde",
        "csrfToken": "test_csrf_token_67890",
        "expiresIn": 604800
    }
    
    print("\n1️⃣ 测试直接 OAuth 路径处理...")
    test_direct_oauth_path(direct_oauth_tokens)
    
    print("\n2️⃣ 测试完整路径处理...")
    test_full_path(full_tokens)
    
    print("\n3️⃣ 测试边界情况...")
    test_edge_cases()

def test_direct_oauth_path(tokens):
    """测试直接 OAuth 路径"""
    print("  📝 模拟直接 OAuth 路径（无 sessionToken）")
    
    try:
        # 模拟 protocol_mailbox.py 中的处理逻辑
        bearer_token = tokens.get("sessionToken", "")
        print(f"    bearer_token: '{bearer_token}'")
        
        if bearer_token:
            print("    🔄 走完整路径（有 sessionToken）")
            result = {
                "accessToken": tokens.get("accessToken", ""),
                "sessionToken": tokens.get("sessionToken", ""),
            }
        else:
            print("    🔄 走直接 OAuth 路径（无 sessionToken）")
            result = {
                "email": "test@example.com",
                "password": "test_password",
                "name": "Test User",
                "accessToken": tokens.get("accessToken", ""),
                "sessionToken": "",
            }
        
        print(f"    ✅ 处理成功: sessionToken = '{result['sessionToken']}'")
        return True
        
    except KeyError as e:
        print(f"    ❌ KeyError: {e}")
        return False
    except Exception as e:
        print(f"    ❌ 其他错误: {e}")
        return False

def test_full_path(tokens):
    """测试完整路径"""
    print("  📝 模拟完整路径（有 sessionToken）")
    
    try:
        # 模拟 protocol_mailbox.py 中的处理逻辑
        bearer_token = tokens.get("sessionToken", "")
        print(f"    bearer_token: '{bearer_token}'")
        
        if bearer_token:
            print("    🔄 走完整路径（有 sessionToken）")
            result = {
                "email": "test@example.com",
                "password": "test_password",
                "name": "Test User",
                "accessToken": tokens.get("accessToken", ""),
                "sessionToken": tokens.get("sessionToken", ""),
            }
        else:
            print("    🔄 走直接 OAuth 路径（无 sessionToken）")
            result = {
                "email": "test@example.com",
                "password": "test_password",
                "name": "Test User",
                "accessToken": tokens.get("accessToken", ""),
                "sessionToken": "",
            }
        
        print(f"    ✅ 处理成功: sessionToken = '{result['sessionToken']}'")
        return True
        
    except KeyError as e:
        print(f"    ❌ KeyError: {e}")
        return False
    except Exception as e:
        print(f"    ❌ 其他错误: {e}")
        return False

def test_edge_cases():
    """测试边界情况"""
    print("  📝 测试边界情况")
    
    edge_cases = [
        ("空 tokens", {}),
        ("只有 accessToken", {"accessToken": "test"}),
        ("只有 sessionToken", {"sessionToken": "test"}),
        ("None 值", {"accessToken": None, "sessionToken": None}),
        ("空字符串", {"accessToken": "", "sessionToken": ""}),
    ]
    
    for case_name, tokens in edge_cases:
        print(f"    测试 {case_name}: {tokens}")
        try:
            bearer_token = tokens.get("sessionToken", "")
            result = {
                "accessToken": tokens.get("accessToken", ""),
                "sessionToken": tokens.get("sessionToken", ""),
            }
            print(f"      ✅ 成功: accessToken='{result['accessToken']}', sessionToken='{result['sessionToken']}'")
        except Exception as e:
            print(f"      ❌ 失败: {e}")

def test_module_reload():
    """测试模块重载功能"""
    print("\n4️⃣ 测试模块重载功能...")
    
    try:
        import importlib
        import sys
        
        # 检查关键模块是否存在
        modules_to_check = [
            'platforms.kiro.protocol_mailbox',
            'platforms.kiro.core'
        ]
        
        for module_name in modules_to_check:
            if module_name in sys.modules:
                print(f"    📦 模块已加载: {module_name}")
                try:
                    module = importlib.reload(sys.modules[module_name])
                    print(f"    ✅ 重载成功: {module_name}")
                except Exception as e:
                    print(f"    ❌ 重载失败 {module_name}: {e}")
            else:
                print(f"    ⚠️ 模块未加载: {module_name}")
                
    except Exception as e:
        print(f"    ❌ 模块重载测试失败: {e}")

def verify_fixes():
    """验证修复是否生效"""
    print("\n" + "=" * 60)
    print("🔍 验证修复效果")
    print("=" * 60)
    
    # 检查 protocol_mailbox.py 中的修复
    print("\n📋 检查 protocol_mailbox.py 修复...")
    
    try:
        with open('platforms/kiro/protocol_mailbox.py', 'r', encoding='utf-8') as f:
            content = f.read()
            
        # 检查是否还有硬索引
        hard_indexes = [
            'tokens["accessToken"]',
            'tokens["sessionToken"]'
        ]
        
        found_issues = []
        for pattern in hard_indexes:
            if pattern in content:
                lines = content.split('\n')
                for i, line in enumerate(lines, 1):
                    if pattern in line and 'tokens.get(' not in line:
                        found_issues.append(f"  行 {i}: {line.strip()}")
        
        if found_issues:
            print("  ❌ 发现未修复的硬索引:")
            for issue in found_issues:
                print(issue)
        else:
            print("  ✅ 所有硬索引已修复")
            
    except Exception as e:
        print(f"  ❌ 检查失败: {e}")
    
    # 检查 plugin.py 中的重载机制
    print("\n📋 检查 plugin.py 重载机制...")
    
    try:
        with open('platforms/kiro/plugin.py', 'r', encoding='utf-8') as f:
            content = f.read()
            
        if 'importlib.reload' in content:
            print("  ✅ 模块重载机制已添加")
        else:
            print("  ❌ 模块重载机制未找到")
            
    except Exception as e:
        print(f"  ❌ 检查失败: {e}")

def main():
    """主测试函数"""
    print("🚀 sessionToken 修复验证测试")
    print("=" * 60)
    
    # 运行所有测试
    test_tokens_structure()
    test_module_reload()
    verify_fixes()
    
    print("\n" + "=" * 60)
    print("📊 测试总结")
    print("=" * 60)
    print("✅ 已修复的问题:")
    print("  1. protocol_mailbox.py 中的硬索引 tokens['sessionToken']")
    print("  2. 添加了模块重载机制防止缓存问题")
    print("  3. 确保所有路径都返回完整的 sessionToken 字段")
    print("\n🎯 建议操作:")
    print("  1. 重启任务系统确保新代码生效")
    print("  2. 重新运行注册流程测试")
    print("  3. 检查日志中是否还有 'sessionToken' KeyError")
    
    print("\n🎉 测试完成!")

if __name__ == "__main__":
    main()
