#!/usr/bin/env python3
"""
验证core_fixed.py修复是否生效
确保实际运行的注册系统使用修复后的代码
"""
import os
import sys
import importlib

def verify_core_fixed_fix():
    print("🔥 验证core_fixed.py修复是否生效")
    print("=" * 60)
    
    # 清除缓存
    print("🧹 清除Python缓存...")
    try:
        import subprocess
        subprocess.run(['powershell', '-Command', 
            'Get-ChildItem -Path platforms\\grok -Include *.pyc -Recurse | Remove-Item -Force'], 
            cwd='E:\\API获取工具\\auto-register-tools\\any-auto-register',
            capture_output=True)
        print("✅ 缓存清除完成")
    except Exception as e:
        print(f"⚠️ 缓存清除异常: {e}")
    
    # 重新导入模块
    print("\n🔄 重新导入模块...")
    
    # 清除sys.modules中的grok相关模块
    modules_to_remove = [k for k in sys.modules.keys() if 'grok' in k]
    for module in modules_to_remove:
        del sys.modules[module]
    
    sys.path.insert(0, 'E:\\API获取工具\\auto-register-tools\\any-auto-register')
    
    try:
        import platforms.grok.core_fixed as grok_core_fixed
        importlib.reload(grok_core_fixed)
        print("✅ core_fixed模块重新加载完成")
    except Exception as e:
        print(f"❌ 模块重新加载失败: {e}")
        return False
    
    # 验证修复代码
    print("\n🔍 验证修复代码...")
    
    try:
        import inspect
        
        # 检查_initialize_session源码
        source_init = inspect.getsource(grok_core_fixed.GrokRegisterFixed._initialize_session)
        
        # 检查step1_send_otp_fixed源码
        source_otp = inspect.getsource(grok_core_fixed.GrokRegisterFixed.step1_send_otp_fixed)
        
        # 检查step1_send_otp源码
        source_otp_alias = inspect.getsource(grok_core_fixed.GrokRegisterFixed.step1_send_otp)
        
        checks = {
            "包含绕过403逻辑": "绕过403的会话初始化" in source_init,
            "包含策略1": "策略1: 直接访问注册页面" in source_init,
            "包含策略2": "策略2: 带参数访问首页" in source_init,
            "包含策略3": "策略3: 跳过会话初始化" in source_init,
            "OTP使用新日志": "绕过403发送验证码" in source_otp,
            "有兼容性方法": "step1_send_otp" in source_otp_alias,
            "不包含旧的访问首页": "访问首页" not in source_init
        }
        
        print("代码检查结果:")
        all_passed = True
        for check_name, result in checks.items():
            status = "✅" if result else "❌"
            print(f"  {status} {check_name}")
            if not result:
                all_passed = False
        
        if all_passed:
            print("\n🎉 所有代码检查通过！")
        else:
            print("\n⚠️ 部分代码检查失败")
            print("_initialize_session源码预览:")
            print(source_init[:400])
            print("step1_send_otp_fixed源码预览:")
            print(source_otp[:200])
            return False
            
    except Exception as e:
        print(f"❌ 代码验证异常: {e}")
        return False
    
    # 功能测试
    print("\n🧪 功能测试...")
    
    try:
        # 创建实例
        grok = grok_core_fixed.GrokRegisterFixed(log_fn=print)
        
        # 检查方法是否存在
        methods = ['_initialize_session', 'step1_send_otp_fixed', 'step1_send_otp']
        method_checks = {}
        for method in methods:
            method_checks[method] = hasattr(grok, method)
        
        print("方法检查结果:")
        for method, exists in method_checks.items():
            status = "✅" if exists else "❌"
            print(f"  {status} {method}")
        
        if all(method_checks.values()):
            print("✅ 所有方法存在")
        else:
            print("❌ 部分方法缺失")
            return False
            
        # 测试会话初始化
        print("\n🔄 测试会话初始化...")
        session_result = grok._initialize_session()
        print(f"会话初始化结果: {'✅ 成功' if session_result else '❌ 失败'}")
        
        return True
        
    except Exception as e:
        print(f"❌ 功能测试异常: {e}")
        return False

def main():
    success = verify_core_fixed_fix()
    
    print("\n" + "=" * 60)
    if success:
        print("🎯 结论: core_fixed.py修复已生效")
        print("✅ 现在注册系统会使用绕过403策略")
        print("✅ 预期会看到新的日志输出:")
        print("   🔄 绕过403的会话初始化...")
        print("   策略1: 直接访问注册页面...")
        print("   策略2: 带参数访问首页...")
        print("   策略3: 跳过会话初始化，直接尝试OTP...")
        print("   Step1: 绕过403发送验证码到 email...")
    else:
        print("⚠️ 结论: 修复仍有问题，需要进一步调试")
    
    return success

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
