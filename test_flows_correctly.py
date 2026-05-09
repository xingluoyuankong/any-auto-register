#!/usr/bin/env python3
"""
使用正确的参数测试注册流程
"""
import sys
import os

# 添加项目根目录到路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from core.executors.protocol import ProtocolExecutor
from core.base_mailbox import create_mailbox
from core.base_captcha import create_captcha_solver


def test_tavily_correctly():
    """使用正确参数测试Tavily"""
    print("🔍 使用正确参数测试Tavily")
    print("=" * 60)
    
    try:
        from platforms.tavily.core import TavilyRegister
        
        executor = ProtocolExecutor()
        captcha_solver = create_captcha_solver("image_captcha_solver_free_api", {})
        mailbox = create_mailbox("temp_mail_api_new", {})
        email_account = mailbox.get_email()
        email = email_account.email
        
        print(f"📧 使用邮箱: {email}")
        
        # 使用正确的参数名
        tavily = TavilyRegister(executor=executor, captcha=captcha_solver, log_fn=print)
        
        # 测试完整流程
        print("🔄 Step 1: 获取授权...")
        state = tavily.step1_authorize()
        print(f"✅ Step 1成功: {state}")
        
        print("🔄 Step 2: 解决验证码...")
        captcha_token = tavily.step2_solve_captcha()
        print(f"✅ Step 2成功: {captcha_token[:20]}...")
        
        print("🔄 Step 3: 提交邮箱...")
        session_token = tavily.step3_submit_email(email, state, captcha_token)
        print(f"✅ Step 3成功: {session_token}")
        
        print("🔄 Step 4: 等待验证码...")
        import time
        time.sleep(10)
        
        code = mailbox.wait_for_code(email_account, keyword="tavily", timeout=60)
        print(f"✅ 获取验证码: {code}")
        
        print("🔄 Step 5: 验证邮箱...")
        api_key = tavily.step5_verify_email(code, session_token)
        print(f"✅ Step 5成功: {api_key}")
        
        print("🎉 Tavily注册完全成功!")
        return True
        
    except Exception as e:
        print(f"❌ 失败: {e}")
        import traceback
        print(f"❌ 详细错误: {traceback.format_exc()}")
        return False


def test_other_platforms():
    """测试其他平台"""
    print("\n🔍 测试其他平台")
    print("=" * 60)
    
    platforms = {
        "cerebras": "CerebrasRegister",
        "cursor": "CursorRegister", 
        "grok": "GrokRegister",
        "windsurf": "WindsurfRegister"
    }
    
    results = {}
    
    for platform, class_name in platforms.items():
        print(f"\n🔄 测试 {platform}...")
        
        try:
            # 导入模块
            module = __import__(f"platforms.{platform}.core", fromlist=[class_name])
            register_class = getattr(module, class_name)
            
            # 检查构造函数
            import inspect
            sig = inspect.signature(register_class.__init__)
            print(f"  构造函数参数: {list(sig.parameters.keys())}")
            
            # 创建实例
            if 'executor' in sig.parameters:
                instance = register_class(executor=ProtocolExecutor())
            else:
                instance = register_class()
            
            # 检查方法
            methods = [method for method in dir(instance) if method.startswith('step')]
            print(f"  可用方法: {methods}")
            
            if methods:
                print(f"✅ {platform} 类存在且有方法")
                results[platform] = "类存在"
            else:
                print(f"⚠️ {platform} 类存在但无方法")
                results[platform] = "无方法"
                
        except ImportError as e:
            print(f"❌ {platform} 模块不存在: {e}")
            results[platform] = "模块不存在"
        except AttributeError as e:
            print(f"❌ {platform} 类不存在: {e}")
            results[platform] = "类不存在"
        except Exception as e:
            print(f"❌ {platform} 其他错误: {e}")
            results[platform] = f"错误: {str(e)[:50]}"
    
    return results


def main():
    """主函数"""
    print("🎯 使用正确参数测试注册流程")
    print("=" * 80)
    
    # 测试Tavily
    tavily_success = test_tavily_correctly()
    
    # 测试其他平台
    other_results = test_other_platforms()
    
    print(f"\n📊 测试结果总结:")
    print("=" * 80)
    
    print(f"Tavily: {'✅ 成功' if tavily_success else '❌ 失败'}")
    
    for platform, result in other_results.items():
        print(f"{platform}: {result}")
    
    if tavily_success:
        print(f"\n🎉 至少Tavily可以工作!")
        return 0
    else:
        print(f"\n❌ 需要进一步调试")
        return 1


if __name__ == "__main__":
    sys.exit(main())
