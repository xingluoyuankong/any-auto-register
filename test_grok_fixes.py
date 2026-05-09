#!/usr/bin/env python3
"""
测试Grok修复后的根本问题
验证所有修复是否生效
"""
import os
import sys
import time
import json
from typing import Dict, Any

# 添加项目路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

try:
    from platforms.grok.core_fixed import GrokRegisterFixed
    GROK_FIXED_AVAILABLE = True
except ImportError as e:
    print(f"❌ Grok修复版本不可用: {e}")
    GROK_FIXED_AVAILABLE = False

try:
    import requests
    REQUESTS_AVAILABLE = True
except ImportError:
    REQUESTS_AVAILABLE = False


def create_test_email() -> str:
    """创建测试邮箱"""
    try:
        response = requests.get("http://api.guerrillamail.com/ajax.php?f=get_email_address", timeout=10)
        if response.status_code == 200:
            data = response.json()
            return data.get('email_addr', 'test@example.com')
    except:
        pass
    return f"test{int(time.time())}@example.com"


def test_grok_fixes() -> Dict[str, Any]:
    """测试Grok修复效果"""
    print("🎯 测试Grok修复后的根本问题")
    print("=" * 60)
    
    result = {
        "success": False,
        "email": None,
        "fixes_tested": {},
        "errors": []
    }
    
    if not GROK_FIXED_AVAILABLE:
        result["errors"].append("Grok修复版本不可用")
        return result
    
    try:
        # 创建修复后的Grok实例
        grok = GrokRegisterFixed(log_fn=print)
        
        # 创建测试邮箱
        test_email = create_test_email()
        result["email"] = test_email
        print(f"📧 测试邮箱: {test_email}")
        
        # 测试修复1: 会话预热
        print("\n🔧 测试修复1: 会话预热逻辑")
        try:
            session_init = grok._initialize_session()
            result["fixes_tested"]["session_warmup"] = session_init
            if session_init:
                print("  ✅ 会话预热成功")
            else:
                print("  ❌ 会话预热失败")
                result["errors"].append("会话预热失败")
        except Exception as e:
            print(f"  ❌ 会话预热异常: {e}")
            result["fixes_tested"]["session_warmup"] = False
            result["errors"].append(f"会话预热异常: {e}")
        
        # 测试修复2: OTP发送成功校验
        print("\n🔧 测试修复2: OTP发送成功校验")
        try:
            otp_sent = grok.step1_send_otp_fixed(test_email)
            result["fixes_tested"]["otp_validation"] = otp_sent
            if otp_sent:
                print("  ✅ OTP发送成功 - 基于真实校验")
            else:
                print("  ❌ OTP发送失败 - 真实检测到失败")
                result["errors"].append("OTP发送失败")
        except Exception as e:
            print(f"  ❌ OTP发送异常: {e}")
            result["fixes_tested"]["otp_validation"] = False
            result["errors"].append(f"OTP发送异常: {e}")
        
        # 测试修复3: gRPC响应解析
        print("\n🔧 测试修复3: gRPC响应解析")
        try:
            # 创建测试数据进行解析
            test_content = b"grpc-status:0\r\ngrpc-message:OK"
            success, status, error = grok._parse_grpc_response(test_content)
            result["fixes_tested"]["grpc_parsing"] = success and status == 0
            if success and status == 0:
                print("  ✅ gRPC响应解析正确")
            else:
                print("  ❌ gRPC响应解析失败")
                result["errors"].append("gRPC响应解析失败")
        except Exception as e:
            print(f"  ❌ gRPC解析异常: {e}")
            result["fixes_tested"]["grpc_parsing"] = False
            result["errors"].append(f"gRPC解析异常: {e}")
        
        # 测试修复4: 验证码格式限制移除
        print("\n🔧 测试修复4: 验证码格式限制")
        try:
            # 检查插件文件是否已修复
            plugin_file = "platforms/grok/plugin.py"
            if os.path.exists(plugin_file):
                with open(plugin_file, 'r', encoding='utf-8') as f:
                    content = f.read()
                    # 检查是否还有硬编码的3-3格式
                    has_old_pattern = r"[A-Z0-9]{3}-[A-Z0-9]{3}" in content
                    has_new_pattern = "code_pattern=None" in content
                    
                    format_fixed = not has_old_pattern and has_new_pattern
                    result["fixes_tested"]["code_pattern_fixed"] = format_fixed
                    
                    if format_fixed:
                        print("  ✅ 验证码格式限制已移除")
                    else:
                        print("  ❌ 验证码格式限制未完全修复")
                        result["errors"].append("验证码格式限制未完全修复")
            else:
                print("  ❌ 插件文件不存在")
                result["fixes_tested"]["code_pattern_fixed"] = False
                result["errors"].append("插件文件不存在")
        except Exception as e:
            print(f"  ❌ 验证码格式检查异常: {e}")
            result["fixes_tested"]["code_pattern_fixed"] = False
            result["errors"].append(f"验证码格式检查异常: {e}")
        
        # 总结修复效果
        print("\n📊 修复效果总结:")
        fixed_count = sum(1 for v in result["fixes_tested"].values() if v)
        total_count = len(result["fixes_tested"])
        
        print(f"  修复成功: {fixed_count}/{total_count}")
        for fix_name, status in result["fixes_tested"].items():
            status_icon = "✅" if status else "❌"
            print(f"  {status_icon} {fix_name}")
        
        if result["errors"]:
            print(f"\n❌ 发现错误: {len(result['errors'])}")
            for error in result["errors"]:
                print(f"    - {error}")
        
        # 判断整体修复效果
        result["success"] = fixed_count == total_count and not result["errors"]
        
        if result["success"]:
            print("\n🎉 所有根本问题已修复！")
        else:
            print("\n⚠️ 部分问题需要进一步修复")
        
        return result
        
    except Exception as e:
        print(f"❌ 测试异常: {e}")
        result["errors"].append(f"测试异常: {e}")
        return result


def main():
    """主函数"""
    print("🚀 Grok根本问题修复验证")
    print("=" * 60)
    print("验证以下修复:")
    print("1. ✅ Step1发送逻辑假成功 → 真实成功校验")
    print("2. ✅ _grpc_post不验证结果 → HTTP状态和gRPC返回检查")
    print("3. ✅ 缺少会话预热 → 首页和注册页面上下文建立")
    print("4. ✅ 验证码格式限制 → 移除硬编码3-3格式")
    print("")
    
    # 执行测试
    result = test_grok_fixes()
    
    # 保存结果
    timestamp = int(time.time())
    result_file = f"grok_fixes_test_{timestamp}.json"
    with open(result_file, "w", encoding="utf-8") as f:
        json.dump(result, f, indent=2, ensure_ascii=False)
    print(f"\n💾 测试结果已保存: {result_file}")
    
    # 输出最终结论
    print("\n" + "=" * 60)
    if result["success"]:
        print("🎯 结论: Grok注册流程的根本问题已全部修复")
        print("✅ 现在可以可靠地判断OTP发送状态")
        print("✅ 现在可以正确解析gRPC响应")
        print("✅ 现在可以建立正确的会话上下文")
        print("✅ 现在可以支持多种验证码格式")
        print("\n🚀 建议重新运行Grok注册测试")
    else:
        print("⚠️ 结论: 部分问题仍需进一步修复")
        print("请检查上述错误信息并继续调试")
    
    return result["success"]


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
