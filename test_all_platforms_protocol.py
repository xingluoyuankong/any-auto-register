#!/usr/bin/env python3
"""
测试所有平台（除了windsurf）的协议注册流程
用于验证各平台的协议邮箱注册功能是否正常
"""

import sys
import traceback
from typing import Dict, List, Tuple


def test_platform_imports() -> Dict[str, bool]:
    """测试所有平台的模块导入"""
    platforms = [
        "cursor",
        "cerebras", 
        "grok",
        "chatgpt",
        "kiro",
        "trae",
        "tavily",
        "openblocklabs",
        "blink",
        "anything",
    ]
    
    results = {}
    
    for platform in platforms:
        try:
            # 测试核心模块导入
            core_module = __import__(f"platforms.{platform}.core", fromlist=["core"])
            
            # 测试协议邮箱模块导入
            protocol_module = __import__(f"platforms.{platform}.protocol_mailbox", fromlist=["protocol_mailbox"])
            
            # 测试插件模块导入
            plugin_module = __import__(f"platforms.{platform}.plugin", fromlist=["plugin"])
            
            print(f"✅ {platform}: 模块导入成功")
            results[platform] = True
            
        except Exception as e:
            print(f"❌ {platform}: 模块导入失败 - {e}")
            results[platform] = False
            traceback.print_exc()
    
    return results


def test_core_classes() -> Dict[str, bool]:
    """测试各平台核心注册类"""
    results = {}
    
    # 各平台核心类映射（有些用Register，有些用Client）
    test_cases = [
        ("cursor", "CursorRegister", "platforms.cursor.core"),
        ("cerebras", "CerebrasRegister", "platforms.cerebras.core"),
        ("grok", "GrokRegister", "platforms.grok.core"),
        ("trae", "TraeRegister", "platforms.trae.core"),
        ("tavily", "TavilyRegister", "platforms.tavily.core"),
        ("openblocklabs", "OpenBlockLabsRegister", "platforms.openblocklabs.core"),
        ("blink", "BlinkRegister", "platforms.blink.core"),
        ("anything", "AnythingClient", "platforms.anything.core"),
        ("kiro", "KiroRegister", "platforms.kiro.core"),
        # chatgpt 特殊处理 - 核心注册类在 register.py 中
        ("chatgpt", "RegistrationEngine", "platforms.chatgpt.register"),
    ]
    
    for platform, class_name, module_path in test_cases:
        try:
            module = __import__(module_path, fromlist=[class_name])
            cls = getattr(module, class_name)
            print(f"✅ {platform}: 核心类 {class_name} 可访问")
            results[platform] = True
        except Exception as e:
            print(f"❌ {platform}: 核心类 {class_name} 访问失败 - {type(e).__name__}: {e}")
            import traceback
            traceback.print_exc()
            results[platform] = False
    
    return results


def test_protocol_workers() -> Dict[str, bool]:
    """测试各平台协议邮箱注册Worker"""
    results = {}
    
    worker_cases = [
        ("cursor", "CursorProtocolMailboxWorker", "platforms.cursor.protocol_mailbox"),
        ("cerebras", "CerebrasProtocolMailboxWorker", "platforms.cerebras.protocol_mailbox"),
        ("grok", "GrokProtocolMailboxWorker", "platforms.grok.protocol_mailbox"),
        ("chatgpt", "ChatGPTProtocolMailboxWorker", "platforms.chatgpt.protocol_mailbox"),
        ("kiro", "KiroProtocolMailboxWorker", "platforms.kiro.protocol_mailbox"),
        ("trae", "TraeProtocolMailboxWorker", "platforms.trae.protocol_mailbox"),
        ("tavily", "TavilyProtocolMailboxWorker", "platforms.tavily.protocol_mailbox"),
        ("openblocklabs", "OpenBlockLabsProtocolMailboxWorker", "platforms.openblocklabs.protocol_mailbox"),
        ("blink", "BlinkProtocolMailboxWorker", "platforms.blink.protocol_mailbox"),
        ("anything", "AnythingProtocolMailboxWorker", "platforms.anything.protocol_mailbox"),
    ]
    
    for platform, worker_name, module_path in worker_cases:
        try:
            module = __import__(module_path, fromlist=[worker_name])
            worker_cls = getattr(module, worker_name)
            
            # 检查run方法是否存在
            if hasattr(worker_cls, 'run'):
                print(f"✅ {platform}: Worker {worker_name} 可访问且包含 run 方法")
                results[platform] = True
            else:
                print(f"⚠️ {platform}: Worker {worker_name} 缺少 run 方法")
                results[platform] = False
                
        except Exception as e:
            print(f"❌ {platform}: Worker {worker_name} 访问失败 - {e}")
            results[platform] = False
    
    return results


def test_platform_plugins() -> Dict[str, bool]:
    """测试各平台插件注册"""
    results = {}
    
    plugin_cases = [
        ("cursor", "CursorPlatform"),
        ("cerebras", "CerebrasPlatform"),
        ("grok", "GrokPlatform"),
        ("chatgpt", "ChatGPTPlatform"),  # 注意大小写：ChatGPTPlatform
        ("kiro", "KiroPlatform"),
        ("trae", "TraePlatform"),
        ("tavily", "TavilyPlatform"),
        ("openblocklabs", "OpenBlockLabsPlatform"),  # 注意大小写：OpenBlockLabsPlatform
        ("blink", "BlinkPlatform"),
        ("anything", "AnythingPlatform"),
    ]
    
    for platform, plugin_name in plugin_cases:
        try:
            module = __import__(f"platforms.{platform}.plugin", fromlist=[plugin_name])
            plugin_cls = getattr(module, plugin_name)
            
            # 检查必需的方法
            required_methods = ['build_protocol_mailbox_adapter', 'check_valid']
            missing_methods = [m for m in required_methods if not hasattr(plugin_cls, m)]
            
            if missing_methods:
                print(f"⚠️ {platform}: 插件 {plugin_name} 缺少方法: {missing_methods}")
                results[platform] = False
            else:
                print(f"✅ {platform}: 插件 {plugin_name} 可访问且方法完整")
                results[platform] = True
                
        except Exception as e:
            print(f"❌ {platform}: 插件 {plugin_name} 访问失败 - {e}")
            results[platform] = False
    
    return results


def test_protocol_adapter_builders() -> Dict[str, bool]:
    """测试各平台的协议适配器构建器"""
    results = {}
    
    # 平台名称到类名的映射
    platform_class_map = {
        "cursor": "CursorPlatform",
        "cerebras": "CerebrasPlatform",
        "grok": "GrokPlatform",
        "chatgpt": "ChatGPTPlatform",
        "kiro": "KiroPlatform",
        "trae": "TraePlatform",
        "tavily": "TavilyPlatform",
        "openblocklabs": "OpenBlockLabsPlatform",
        "blink": "BlinkPlatform",
        "anything": "AnythingPlatform",
    }
    
    for platform, class_name in platform_class_map.items():
        try:
            plugin_module = __import__(f"platforms.{platform}.plugin", fromlist=[class_name])
            plugin_cls = getattr(plugin_module, class_name)
            
            # 检查是否支持协议邮箱注册
            if hasattr(plugin_cls, 'build_protocol_mailbox_adapter'):
                print(f"✅ {platform}: 支持 protocol_mailbox 注册")
                results[platform] = True
            else:
                print(f"⚠️ {platform}: 不支持 protocol_mailbox 注册")
                results[platform] = False
                
        except Exception as e:
            print(f"❌ {platform}: 检查失败 - {e}")
            results[platform] = False
    
    return results


def main():
    """主测试流程"""
    print("=" * 70)
    print("测试所有平台（除了windsurf）的协议注册流程")
    print("=" * 70)
    
    # 测试1: 模块导入
    print("\n📦 测试1: 模块导入")
    print("-" * 50)
    import_results = test_platform_imports()
    
    # 测试2: 核心类
    print("\n🔧 测试2: 核心注册类")
    print("-" * 50)
    core_results = test_core_classes()
    
    # 测试3: 协议Worker
    print("\n👷 测试3: 协议邮箱注册Worker")
    print("-" * 50)
    worker_results = test_protocol_workers()
    
    # 测试4: 平台插件
    print("\n🔌 测试4: 平台插件")
    print("-" * 50)
    plugin_results = test_platform_plugins()
    
    # 测试5: 协议适配器
    print("\n🔌 测试5: 协议适配器构建器")
    print("-" * 50)
    adapter_results = test_protocol_adapter_builders()
    
    # 汇总结果
    print("\n" + "=" * 70)
    print("📊 测试结果汇总")
    print("=" * 70)
    
    all_platforms = set(import_results.keys()) | set(core_results.keys()) | set(worker_results.keys()) | set(plugin_results.keys()) | set(adapter_results.keys())
    
    total_tests = 0
    passed_tests = 0
    
    for platform in sorted(all_platforms):
        scores = [
            import_results.get(platform, False),
            core_results.get(platform, False),
            worker_results.get(platform, False),
            plugin_results.get(platform, False),
            adapter_results.get(platform, False),
        ]
        
        platform_passed = sum(scores)
        platform_total = len([s for s in scores if s is not None])
        total_tests += platform_total
        passed_tests += platform_passed
        
        status = "✅ 通过" if all(scores) else "⚠️ 部分通过" if any(scores) else "❌ 失败"
        print(f"{platform:20} {status} ({platform_passed}/{platform_total})")
    
    print("-" * 70)
    print(f"总计: {passed_tests}/{total_tests} 项测试通过")
    
    # 返回退出码
    failed_platforms = [p for p in all_platforms if not all([
        import_results.get(p, False),
        core_results.get(p, False),
        worker_results.get(p, False),
        plugin_results.get(p, False),
        adapter_results.get(p, False),
    ])]
    
    if failed_platforms:
        print(f"\n❌ 以下平台需要修复: {', '.join(failed_platforms)}")
        return 1
    else:
        print("\n🎉 所有平台的协议注册流程已跑通！")
        return 0


if __name__ == "__main__":
    sys.exit(main())
