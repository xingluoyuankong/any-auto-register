#!/usr/bin/env python3
"""
测试Grok终极绕过方案
验证多维度gRPC绕过策略是否有效
"""
import os
import sys
import importlib

def test_ultimate_bypass():
    print("🚀 测试Grok终极绕过方案")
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
    
    # 验证终极绕过代码
    print("\n🔍 验证终极绕过代码...")
    
    try:
        import inspect
        
        # 检查_grpc_post_fixed源码
        source_grpc = inspect.getsource(grok_core_fixed.GrokRegisterFixed._grpc_post_fixed)
        
        checks = {
            "包含多策略gRPC": "grpc_strategies" in source_grpc,
            "包含标准gRPC headers": "标准gRPC headers" in source_grpc,
            "包含增强gRPC headers": "增强gRPC headers" in source_grpc,
            "包含完整gRPC headers": "完整gRPC headers" in source_grpc,
            "包含JSON格式尝试": "JSON格式尝试" in source_grpc,
            "包含Form格式尝试": "Form格式尝试" in source_grpc,
            "包含随机延迟": "random.uniform" in source_grpc,
            "包含响应分析": "content_preview" in source_grpc
        }
        
        print("代码检查结果:")
        all_passed = True
        for check_name, result in checks.items():
            status = "✅" if result else "❌"
            print(f"  {status} {check_name}")
            if not result:
                all_passed = False
        
        if all_passed:
            print("\n🎉 所有终极绕过代码检查通过！")
        else:
            print("\n⚠️ 部分代码检查失败")
            print("_grpc_post_fixed源码预览:")
            print(source_grpc[:500])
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
        methods = ['_initialize_session', '_grpc_post_fixed', 'step1_send_otp_fixed', 'step1_send_otp']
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
        
        if session_result:
            # 测试OTP发送（使用临时邮箱）
            print("\n🚀 测试终极gRPC绕过...")
            try:
                import requests
                response = requests.get("http://api.guerrillamail.com/ajax.php?f=get_email_address", timeout=10)
                if response.status_code == 200:
                    data = response.json()
                    test_email = data.get('email_addr', f'test{int(time.time())}@example.com')
                else:
                    test_email = f'test{int(time.time())}@example.com'
            except:
                import time
                test_email = f'test{int(time.time())}@example.com'
            
            print(f"📧 测试邮箱: {test_email}")
            
            try:
                otp_result = grok.step1_send_otp_fixed(test_email)
                print(f"OTP发送结果: {'🎉 成功' if otp_result else '❌ 失败'}")
                return otp_result
            except Exception as e:
                print(f"❌ OTP发送异常: {e}")
                return False
        else:
            print("❌ 会话初始化失败，跳过OTP测试")
            return False
        
    except Exception as e:
        print(f"❌ 功能测试异常: {e}")
        return False

def main():
    success = test_ultimate_bypass()
    
    print("\n" + "=" * 60)
    if success:
        print("🎯 结论: 终极绕过方案测试成功")
        print("✅ 多维度gRPC绕过策略已部署")
        print("✅ 现在可以重新运行Grok注册测试")
        print("💡 预期会看到详细的策略尝试日志:")
        print("   🎯 尝试策略: 标准gRPC headers")
        print("   🎯 尝试策略: 增强gRPC headers")
        print("   🎯 尝试策略: 完整gRPC headers")
        print("   🎯 尝试策略: JSON格式尝试")
        print("   🎯 尝试策略: Form格式尝试")
        print("   🎉 XXX策略 成功!")
    else:
        print("⚠️ 结论: 终极绕过方案需要进一步调试")
        print("可能的原因:")
        print("- 代码部署不完整")
        print("- 网络环境限制")
        print("- 服务器防护升级")
    
    return success

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
