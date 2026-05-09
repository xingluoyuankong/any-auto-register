#!/usr/bin/env python3
"""
强制验证Grok修复是否生效
确保实际运行使用修复后的代码
"""
import os
import sys
import importlib
import subprocess

def force_verify():
    print("🔥 强制验证Grok修复是否生效")
    print("=" * 60)
    
    # 步骤1: 清除所有Python缓存
    print("🧹 步骤1: 清除所有Python缓存...")
    try:
        subprocess.run(['powershell', '-Command', 
            'Get-ChildItem -Path . -Include *.pyc -Recurse | Remove-Item -Force; ' +
            'Get-ChildItem -Path . -Include __pycache__ -Recurse | Remove-Item -Recurse -Force'], 
            cwd='E:\\API获取工具\\auto-register-tools\\any-auto-register',
            capture_output=True)
        print("✅ 缓存清除完成")
    except Exception as e:
        print(f"⚠️ 缓存清除异常: {e}")
    
    # 步骤2: 强制重新加载模块
    print("\n🔄 步骤2: 强制重新加载模块...")
    
    # 清除sys.modules中的grok相关模块
    modules_to_remove = [k for k in sys.modules.keys() if 'grok' in k]
    for module in modules_to_remove:
        del sys.modules[module]
    
    # 重新导入
    sys.path.insert(0, 'E:\\API获取工具\\auto-register-tools\\any-auto-register')
    
    try:
        import platforms.grok.core as grok_core
        importlib.reload(grok_core)
        print("✅ 模块重新加载完成")
    except Exception as e:
        print(f"❌ 模块重新加载失败: {e}")
        return False
    
    # 步骤3: 验证修复代码
    print("\n🔍 步骤3: 验证修复代码...")
    
    try:
        import inspect
        
        # 检查step1_send_otp源码
        source = inspect.getsource(grok_core.GrokRegister.step1_send_otp)
        
        checks = {
            "包含绕过403逻辑": "绕过403" in source,
            "使用_grpc_post_fixed": "_grpc_post_fixed" in source,
            "包含会话初始化": "_initialize_session" in source,
            "不包含旧的验证码已发送": "验证码已发送" not in source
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
            print("源码预览:")
            print(source[:400])
            return False
            
    except Exception as e:
        print(f"❌ 代码验证异常: {e}")
        return False
    
    # 步骤4: 实际功能测试
    print("\n🧪 步骤4: 实际功能测试...")
    
    try:
        # 创建实例
        grok = grok_core.GrokRegister(log_fn=print)
        
        # 检查方法是否存在
        methods = ['_initialize_session', '_grpc_post_fixed', 'step1_send_otp']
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
    success = force_verify()
    
    print("\n" + "=" * 60)
    if success:
        print("🎯 结论: Grok修复已强制生效")
        print("✅ 现在可以重新运行Grok注册测试")
        print("💡 预期会看到新的日志输出而不是'验证码已发送'")
    else:
        print("⚠️ 结论: 修复仍有问题，需要进一步调试")
        print("可能的原因:")
        print("- 系统使用了其他代码路径")
        print("- 有多个Grok实现版本")
        print("- 注册系统使用了不同的导入路径")
    
    return success

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
