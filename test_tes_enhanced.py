"""
测试 TES 增强版 Kiro 注册
验证真实浏览器方案是否能解决 TES 拦截问题
"""

import asyncio
import sys
import os

# 添加当前目录到路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from platforms.kiro_tes_enhanced import KiroTSEnhanced

async def test_tes_enhanced():
    """测试 TES 增强版注册"""
    print("=" * 60)
    print("🧪 测试 TES 增强版 Kiro 注册")
    print("=" * 60)
    
    # 创建增强版注册器
    reg = KiroTSEnhanced(tag="TEST-TES")
    
    # 测试邮箱
    email = "testuser12345@fengzheng.qzz.io"
    full_name = "Test User"
    
    try:
        print(f"\n📧 测试邮箱: {email}")
        print(f"👤 用户名: {full_name}")
        
        # 执行注册流程
        result = await reg.register_with_real_browser(email, full_name)
        
        if result:
            print("\n✅ 注册成功!")
            print(f"结果: {result}")
        else:
            print("\n❌ 注册失败")
            
    except Exception as e:
        print(f"\n💥 测试异常: {e}")
        import traceback
        traceback.print_exc()

def test_comparison():
    """对比测试：原版 vs 增强版"""
    print("=" * 60)
    print("🔄 对比测试: 原版 vs 增强版")
    print("=" * 60)
    
    email = "comparetest123@fengzheng.qzz.io"
    
    # 测试原版
    print("\n📋 测试原版 HTTP 方案...")
    try:
        from platforms.kiro_core import KiroRegister
        reg_original = KiroRegister(tag="ORIG")
        
        # 执行前6步
        redir = reg_original.step1_kiro_init()
        if redir and reg_original.step2_get_wsh(redir):
            if reg_original.step3_signin_flow(email):
                if reg_original.step4_signup_flow(email):
                    if reg_original.step5_get_tes_token():
                        if reg_original.step6_profile_load():
                            # 测试 send-otp
                            result = reg_original.step7_send_otp(email)
                            if result and result.get("success"):
                                print("✅ 原版 send-otp 成功")
                            else:
                                print("❌ 原版 send-otp 失败")
                                print(f"响应: {result}")
    except Exception as e:
        print(f"❌ 原版测试异常: {e}")
    
    # 测试增强版
    print("\n🚀 测试增强版方案...")
    asyncio.run(test_tes_enhanced())

if __name__ == "__main__":
    print("选择测试模式:")
    print("1. 仅测试增强版")
    print("2. 对比测试（原版 vs 增强版）")
    
    choice = input("请输入选择 (1 或 2): ").strip()
    
    if choice == "1":
        asyncio.run(test_tes_enhanced())
    elif choice == "2":
        test_comparison()
    else:
        print("❌ 无效选择，默认运行增强版测试")
        asyncio.run(test_tes_enhanced())
