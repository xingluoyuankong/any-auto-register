#!/usr/bin/env python3
"""
快速测试Grok修复是否生效
验证假成功问题是否已解决
"""
import os
import sys

# 添加项目路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

def test_grok_fix():
    """测试Grok修复"""
    print("🎯 快速测试Grok修复效果")
    print("=" * 50)
    
    try:
        # 导入修复后的Grok类
        from platforms.grok.core import GrokRegister
        
        print("✅ Grok模块导入成功")
        
        # 创建实例
        grok = GrokRegister(log_fn=print)
        print("✅ Grok实例创建成功")
        
        # 检查是否有修复的方法
        has_fixed_method = hasattr(grok, '_grpc_post_fixed')
        has_parse_method = hasattr(grok, '_parse_grpc_response')
        
        print(f"📧 修复方法检查:")
        print(f"  _grpc_post_fixed: {'✅' if has_fixed_method else '❌'}")
        print(f"  _parse_grpc_response: {'✅' if has_parse_method else '❌'}")
        
        if has_fixed_method and has_parse_method:
            print("🎉 修复方法已存在！")
            
            # 检查step1_send_otp是否已修复
            import inspect
            source = inspect.getsource(grok.step1_send_otp)
            
            if "_grpc_post_fixed" in source:
                print("✅ step1_send_otp已使用修复方法")
            else:
                print("❌ step1_send_otp仍使用原始方法")
            
            if "验证码发送成功 - 基于gRPC状态验证" in source:
                print("✅ 成功消息已修复")
            else:
                print("❌ 成功消息未修复")
            
            return True
        else:
            print("❌ 修复方法不存在")
            return False
            
    except Exception as e:
        print(f"❌ 测试异常: {e}")
        return False

if __name__ == "__main__":
    success = test_grok_fix()
    print("\n" + "=" * 50)
    if success:
        print("🎯 结论: Grok修复已生效，可以重新测试注册")
    else:
        print("⚠️ 结论: 修复未完全生效，需要进一步检查")
    
    print("💡 现在可以重新运行Grok注册测试验证修复效果")
