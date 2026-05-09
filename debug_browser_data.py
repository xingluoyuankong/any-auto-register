#!/usr/bin/env python3
"""
调试 browserData 实际生成内容
找出 TES 阻止的真正根本原因
"""

import sys
import os
import json

# 添加项目路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

def debug_browser_data_generation():
    """调试 browserData 生成过程"""
    print("=" * 60)
    print("🔍 调试 browserData 实际生成内容")
    print("=" * 60)
    
    try:
        # 导入必要的模块
        sys.path.insert(0, 'platforms/kiro')
        from core import KiroRegister, gen_fwcim
        
        # 创建模拟实例
        reg = KiroRegister(tag="DEBUG")
        reg._profile_wf_id = "test-workflow-id"
        reg._profile_wf_state = "test-workflow-state"
        reg._profile_ubid = "test-ubid-12345"
        reg._tes_visitor_id = "test-visitor-67890"
        reg._aws_ubid_main = "test-aws-ubid"
        reg._canvas_hash = 1234567890
        reg.wsh = "test-wsh"
        
        print("\n1️⃣ 测试 FWCIM 指纹生成...")
        
        # 测试 signin 上下文
        signin_fp = gen_fwcim(
            location_url="https://us-east-1.signin.aws/platform/d-9067642ac7/login?workflowStateHandle=test",
            ubid_main="test-aws-ubid",
            canvas_hash=1234567890,
            context="signin"
        )
        print(f"  Signin 指纹长度: {len(signin_fp)}")
        print(f"  Signin 指纹前缀: {signin_fp[:20]}...")
        
        # 测试 profile 上下文
        profile_fp = gen_fwcim(
            location_url="https://profile.aws.amazon.com/?workflowID=test-workflow-id",
            ubid_main="test-aws-ubid",
            canvas_hash=1234567890,
            context="profile"
        )
        print(f"  Profile 指纹长度: {len(profile_fp)}")
        print(f"  Profile 指纹前缀: {profile_fp[:20]}...")
        
        print("\n2️⃣ 测试 browserData 生成...")
        
        # 测试 PageLoad
        bd_load = reg._browser_data(
            page_name="EMAIL_COLLECTION",
            event_type="PageLoad",
            context="profile"
        )
        print("  PageLoad browserData:")
        print(f"    - timeSpentOnPage: {bd_load['attributes']['timeSpentOnPage']}")
        print(f"    - eventType: {bd_load['attributes']['eventType']}")
        print(f"    - pageName: {bd_load['attributes'].get('pageName', 'None')}")
        print(f"    - visitorId: {bd_load['attributes'].get('visitorId', 'None')}")
        print(f"    - fingerprint 长度: {len(bd_load['attributes']['fingerprint'])}")
        print(f"    - cookies 数量: {len(bd_load['cookies'])}")
        
        # 测试 PageSubmit
        import time
        reg._profile_load_ts = time.time() - 5  # 5秒前加载
        bd_submit = reg._browser_data(
            page_name="EMAIL_COLLECTION",
            event_type="PageSubmit",
            context="profile"
        )
        print("\n  PageSubmit browserData:")
        print(f"    - timeSpentOnPage: {bd_submit['attributes']['timeSpentOnPage']}")
        print(f"    - eventType: {bd_submit['attributes']['eventType']}")
        print(f"    - pageName: {bd_submit['attributes'].get('pageName', 'None')}")
        print(f"    - visitorId: {bd_submit['attributes'].get('visitorId', 'None')}")
        print(f"    - fingerprint 长度: {len(bd_submit['attributes']['fingerprint'])}")
        print(f"    - cookies 数量: {len(bd_submit['cookies'])}")
        
        print("\n3️⃣ 分析潜在问题...")
        
        # 检查指纹是否相同
        if bd_load['attributes']['fingerprint'] == bd_submit['attributes']['fingerprint']:
            print("  ⚠️ 问题发现: PageLoad 和 PageSubmit 使用相同指纹!")
            print("     这可能是 TES 检测到的异常!")
        else:
            print("  ✅ 指纹不同: PageLoad 和 PageSubmit 使用不同指纹")
        
        # 检查时间是否合理
        load_time = int(bd_load['attributes']['timeSpentOnPage'])
        submit_time = int(bd_submit['attributes']['timeSpentOnPage'])
        
        if load_time > 5000:
            print(f"  ⚠️ 问题发现: PageLoad 时间过长 ({load_time}ms)")
        
        if submit_time < 3000:
            print(f"  ⚠️ 问题发现: PageSubmit 时间过短 ({submit_time}ms)")
            print("     用户不可能在 3 秒内完成邮箱输入!")
        
        # 检查 cookies
        if len(bd_submit['cookies']) == 0:
            print("  ⚠️ 问题发现: 没有 cookies 数据!")
            print("     真实浏览器应该有 cookies")
        
        # 检查 visitorId
        if not bd_submit['attributes'].get('visitorId'):
            print("  ⚠️ 问题发现: 没有 visitorId!")
            print("     TES 可能需要 visitorId 来跟踪会话")
        
        print("\n4️⃣ 生成实际的 send-otp payload...")
        
        # 模拟 send-otp payload
        payload = {
            "workflowState": reg.profile_wf_state,
            "email": "test@example.com",
            "browserData": bd_submit
        }
        
        print("  send-otp payload 结构:")
        print(f"    - workflowState: {payload['workflowState']}")
        print(f"    - email: {payload['email']}")
        print(f"    - browserData 属性数量: {len(payload['browserData']['attributes'])}")
        print(f"    - browserData cookies 数量: {len(payload['browserData']['cookies'])}")
        
        # 保存调试数据
        debug_data = {
            "signin_fingerprint": signin_fp,
            "profile_fingerprint": profile_fp,
            "browser_data_load": bd_load,
            "browser_data_submit": bd_submit,
            "send_otp_payload": payload
        }
        
        with open('debug_browser_data_output.json', 'w', encoding='utf-8') as f:
            json.dump(debug_data, f, indent=2, ensure_ascii=False)
        
        print(f"\n  📄 调试数据已保存到: debug_browser_data_output.json")
        
        return True
        
    except Exception as e:
        print(f"❌ 调试失败: {e}")
        import traceback
        traceback.print_exc()
        return False

def analyze_tes_detection_patterns():
    """分析 TES 检测模式"""
    print("\n" + "=" * 60)
    print("🎯 分析 TES 检测模式")
    print("=" * 60)
    
    print("\n📊 TES 可能检测的异常模式:")
    print("  1. 指纹重复 - 相同的 fingerprint 在多个请求中使用")
    print("  2. 时间异常 - timeSpentOnPage 不符合人类行为")
    print("  3. 缺少数据 - 没有 visitorId, cookies 等关键信息")
    print("  4. 行为模式 - 请求序列不符合真实用户")
    print("  5. 设备指纹 - canvas, WebGL 等指纹异常")
    
    print("\n🔍 真实用户行为模式:")
    print("  1. 页面加载后会有一定的浏览时间")
    print("  2. 输入邮箱需要 5-15 秒")
    print("  3. 会有多次页面交互")
    print("  4. 指纹应该有细微变化")
    print("  5. cookies 和 visitorId 应该存在")

def main():
    """主函数"""
    print("🚀 TES 阻止问题深度调试")
    print("=" * 60)
    
    # 调试 browserData 生成
    success = debug_browser_data_generation()
    
    # 分析 TES 检测模式
    analyze_tes_detection_patterns()
    
    if success:
        print("\n" + "=" * 60)
        print("📋 调试完成!")
        print("=" * 60)
        print("\n🔍 请检查:")
        print("  1. debug_browser_data_output.json 文件")
        print("  2. browserData 中的异常指标")
        print("  3. 与真实浏览器行为的差异")
        print("\n💡 基于调试结果进行针对性修复")
    else:
        print("\n❌ 调试失败，请检查代码错误")
    
    print("\n" + "=" * 60)

if __name__ == "__main__":
    main()
