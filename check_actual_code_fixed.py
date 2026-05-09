#!/usr/bin/env python3
"""
检查实际运行的Grok代码 - 修复语法错误版本
"""
import sys
import os
import inspect

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

def check_actual_code():
    print("=== 检查实际运行的step1_send_otp方法 ===")
    
    try:
        import platforms.grok.core as grok_core_module
        
        # 检查step1_send_otp方法
        source = inspect.getsource(grok_core_module.GrokRegister.step1_send_otp)
        print("step1_send_otp源码:")
        print(source)
        
        # 检查是否有_grpc_post_fixed方法
        has_fixed = hasattr(grok core_module.GrokRegister, '_grpc_post_fixed')
        print(f"\n_grpc_post_fixed存在: {has_fixed}")
        
        if has_fixed:
            fixed_source = inspect.getsource(grok_core_module.GrokRegister._grpc_post_fixed)
            print("_grpc_post_fixed源码:")
            print(fixed_source[:200] + "...")
        
        # 检查实际使用的方法
        if "_grpc_post_fixed" in source:
            print("\n✅ step1_send_otp使用了修复方法")
        else:
            print("\n❌ step1_send_otp仍使用原始方法")
            
        return "_grpc_post_fixed" in source
        
    except Exception as e:
        print(f"检查异常: {e}")
        return False

if __name__ == "__main__":
    check_actual_code()
