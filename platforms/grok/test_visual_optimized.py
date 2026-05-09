"""
测试优化后的 Grok 可视化注册流程
"""
import sys
import os
import time

# 添加项目路径
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

try:
    from core_visual_optimized import create_grok_visual_register, RegistrationConfig
    VISUAL_AVAILABLE = True
except ImportError as e:
    VISUAL_AVAILABLE = False
    print(f"可视化模块不可用: {e}")

def mock_code_getter(email):
    """模拟验证码获取函数"""
    print(f"📧 模拟获取邮箱 {email} 的验证码...")
    time.sleep(2)
    return "123456"  # 模拟验证码

def test_visual_registration():
    """测试可视化注册流程"""
    if not VISUAL_AVAILABLE:
        print("❌ 可视化模块不可用，跳过测试")
        return False
    
    print("🧪 开始测试优化后的可视化注册流程...")
    
    # 创建注册器
    try:
        register = create_grok_visual_register(
            headless=False,  # 显示浏览器以便观察
            log_fn=print
        )
        
        print("✅ 注册器创建成功")
        
        # 使用上下文管理器
        with register as grok:
            print("🚀 测试浏览器启动和页面访问...")
            
            # 测试打开注册页面
            if grok.open_signup_page():
                print("✅ 注册页面打开成功")
                
                # 测试表单检测
                has_email = grok._has_email_form()
                has_verify = grok._has_verify_form()
                has_profile = grok._has_profile_form()
                
                print(f"📊 表单状态: 邮箱={has_email}, 验证={has_verify}, 资料={has_profile}")
                
                if has_email:
                    print("✅ 邮箱表单检测正常")
                    
                    # 测试邮箱填写（使用测试邮箱）
                    test_email = f"test.user.{int(time.time())}@gmail.com"
                    if grok.fill_email_and_submit(test_email):
                        print("✅ 邮箱填写和提交测试成功")
                        return True
                    else:
                        print("❌ 邮箱填写和提交测试失败")
                else:
                    print("❌ 未检测到邮箱表单")
            else:
                print("❌ 注册页面打开失败")
        
    except Exception as e:
        print(f"❌ 测试异常: {e}")
        import traceback
        traceback.print_exc()
    
    return False

def test_turnstile_patcher():
    """测试 Turnstile 绕过器"""
    if not VISUAL_AVAILABLE:
        print("❌ 可视化模块不可用，跳过 Turnstile 测试")
        return False
    
    print("🔧 测试 Turnstile 绕过器...")
    
    try:
        from core_visual_optimized import TurnstilePatcher
        
        # 创建扩展
        ext_dir = TurnstilePatcher.create_extension()
        print(f"✅ Turnstile 扩展创建成功: {ext_dir}")
        
        # 清理
        import shutil
        shutil.rmtree(ext_dir, ignore_errors=True)
        print("✅ 扩展清理完成")
        
        return True
        
    except Exception as e:
        print(f"❌ Turnstile 测试失败: {e}")
        return False

def main():
    """主测试函数"""
    print("=" * 60)
    print("🧪 Grok 可视化注册流程优化测试")
    print("=" * 60)
    
    # 测试1: Turnstile 绕过器
    print("\n1️⃣ 测试 Turnstile 绕过器...")
    turnstile_ok = test_turnstile_patcher()
    
    # 测试2: 可视化注册流程
    print("\n2️⃣ 测试可视化注册流程...")
    visual_ok = test_visual_registration()
    
    # 总结
    print("\n" + "=" * 60)
    print("📊 测试结果总结:")
    print(f"  Turnstile 绕过器: {'✅ 通过' if turnstile_ok else '❌ 失败'}")
    print(f"  可视化注册流程: {'✅ 通过' if visual_ok else '❌ 失败'}")
    
    if turnstile_ok and visual_ok:
        print("🎉 所有测试通过！优化后的可视化注册流程可用")
        return True
    else:
        print("❌ 部分测试失败，需要进一步调试")
        return False

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
