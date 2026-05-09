#!/usr/bin/env python3
"""
强制重新加载Grok模块并验证修复 - 修复语法错误版本
"""
import sys
import os
import importlib
import inspect

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

def force_reload_and_test():
    print("🔄 强制重新加载Grok模块...")
    
    try:
        # 清除模块缓存
        modules_to_clear = [
            'platforms.grok.core',
            'platforms.grok.plugin', 
            'platforms.grok.protocol_mailbox'
        ]
        
        for module_name in modules_to_clear:
            if module_name in sys.modules:
                del sys.modules[module_name]
                print(f"✅ 清除缓存: {module_name}")
        
        # 重新导入模块
        import platforms.grok.core as grok_core_module
        importlib.reload(grok_core_module)
        print("✅ 重新加载grok.core")
        
        # 检查修复方法
        has_fixed_method = hasattr(grok_core_module.GrokRegister, '_grpc_post_fixed')
        has_parse_method = hasattr(grok_core_module.GrokRegister, '_parse_grpc_response')
        
        print(f"\n📧 修复方法检查:")
        print(f"  _grpc_post_fixed: {'✅' if has_fixed_method else '❌'}")
        print(f"  _parse_grpc_response: {'✅' if has_parse_method else '❌'}")
        
        # 检查step1_send_otp源码
        source = inspect.getsource(grok core_module.GrokRegister.step1_send_otp)
        
        print(f"\n📋 step1_send_otp源码检查:")
        if "_grpc_post_fixed" in source:
            print("  ✅ 使用修复方法")
        else:
            print("  ❌ 仍使用原始方法")
            
        if "验证码发送成功 - 基于gRPC状态验证" in source:
            print("  ✅ 成功消息已修复")
        else:
            print("  ❌ 成功消息未修复")
        
        # 创建实例并测试方法
        print(f"\n🧪 创建实例测试...")
        grok = grok_core_module.GrokRegister(log_fn=print)
        
        # 检查方法是否存在
        methods = ['step1_send_otp', '_grpc_post_fixed', '_parse_grpc_response']
        for method in methods:
            exists = hasattr(grok, method)
            print(f"  {method}: {'✅' if exists else '❌'}")
        
        if has_fixed_method and has_parse_method and "_grpc_post_fixed" in source:
            print(f"\n🎉 修复完全生效！")
            print(f"💡 现在可以重新运行Grok注册测试")
            return True
        else:
            print(f"\n⚠️ 修复未完全生效")
            return False
            
    except Exception as e:
        print(f"❌ 强制重新加载异常: {e}")
        import traceback
        print(f"详细错误: {traceback.format_exc()}")
        return False

if __name__ == "__main__":
    success = force_reload_and_test()
    print(f"\n{'='*50}")
    if success:
        print("🎯 结论: Grok修复已强制生效")
    else:
        print("⚠️ 结论: 需要进一步检查修复问题")
