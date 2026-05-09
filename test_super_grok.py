#!/usr/bin/env python3
"""
快速测试超级Grok协议
直接测试新的403绕过能力
"""
import os
import sys
import time
import secrets

# 添加项目路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

def test_super_grok():
    """测试超级Grok协议"""
    print("🚀 测试超级Grok纯协议注册")
    print("=" * 60)
    print("✨ 新特性:")
    print("  • 3种浏览器配置轮换")
    print("  • 4种会话初始化策略")  
    print("  • 5种gRPC请求格式")
    print("  • 智能Cloudflare绕过")
    print("  • 人类行为模拟")
    print("=" * 60)
    
    try:
        # 导入超级协议
        from platforms.grok.core_fixed import GrokRegisterFixed
        
        # 创建超级协议实例
        grok = GrokRegisterFixed(log_fn=print)
        
        # 生成测试邮箱
        test_email = f"test{secrets.token_hex(4)}{int(time.time())}@example.com"
        print(f"\n📧 测试邮箱: {test_email}")
        print("-" * 60)
        
        # 测试超级OTP发送
        print("\n🎯 开始超级OTP发送测试...")
        start_time = time.time()
        
        success = grok.step1_send_otp_fixed(test_email)
        
        elapsed = time.time() - start_time
        
        print(f"\n📊 测试结果:")
        print(f"耗时: {elapsed:.2f}秒")
        print(f"结果: {'✅ 成功' if success else '❌ 失败'}")
        
        if success:
            print("\n🎉 超级协议成功突破403拦截!")
            print("✨ 多维度绕过策略生效!")
        else:
            print("\n⚠️ 仍需进一步优化...")
            print("🔧 建议: 添加代理或调整延迟")
        
        return success
        
    except ImportError as e:
        print(f"❌ 导入失败: {e}")
        print("请确保已安装所需依赖:")
        print("pip install curl_cffi requests")
        return False
        
    except Exception as e:
        print(f"❌ 测试异常: {e}")
        return False

def main():
    """主函数"""
    print("🎯 超级Grok纯协议注册 - 快速验证")
    print("基于Cloudflare/WAF边缘层拦截的全方位绕过")
    print()
    
    # 运行测试
    success = test_super_grok()
    
    if success:
        print("\n✅ 测试通过! 超级协议已就绪!")
        print("现在可以运行完整的注册流程了。")
    else:
        print("\n❌ 测试失败! 需要进一步调试。")
        print("请检查网络连接或尝试使用代理。")

if __name__ == "__main__":
    main()
