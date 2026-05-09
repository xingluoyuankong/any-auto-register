#!/usr/bin/env python3
"""
实时调试 send-otp 请求
找出 TES 阻止的真正根本原因
"""

import sys
import os
import json

# 添加项目路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

def debug_real_send_otp_process():
    """调试真实的 send-otp 过程"""
    print("=" * 60)
    print("🔍 实时调试 send-otp 过程")
    print("=" * 60)
    
    try:
        # 导入必要的模块
        sys.path.insert(0, 'platforms/kiro')
        from core import KiroRegister
        
        print("\n1️⃣ 创建真实的 KiroRegister 实例...")
        reg = KiroRegister(tag="REAL_DEBUG")
        
        print("  ✅ 实例创建成功")
        
        print("\n2️⃣ 模拟真实的注册流程...")
        
        # 模拟真实的注册流程
        email = "debug@test.com"
        
        print(f"  📧 邮箱: {email}")
        
        # 模拟 Step 1-6 的关键数据设置
        reg._profile_wf_id = "real-debug-workflow-id"
        reg._profile_wf_state = "real-debug-workflow-state"
        reg._profile_ubid = "real-debug-ubid-12345"
        reg._tes_visitor_id = "real-debug-visitor-67890"
        reg._aws_ubid_main = "real-debug-aws-ubid"
        reg._canvas_hash = 1234567890
        reg.wsh = "real-debug-wsh"
        
        # 设置 profile 加载时间（模拟真实情况）
        import time
        reg._profile_load_ts = time.time() - 8  # 8秒前加载
        
        print("  ✅ 关键数据设置完成")
        
        print("\n3️⃣ 检查实际的 cookies 状态...")
        
        # 检查 session cookies
        print(f"  📊 Session cookies 数量: {len(reg.s.cookies.jar)}")
        for cookie in reg.s.cookies.jar:
            if "amazon.com" in (cookie.domain or ""):
                print(f"    - {cookie.name}: {cookie.value[:20]}...")
        
        print("\n4️⃣ 生成真实的 send-otp browserData...")
        
        # 生成真实的 browserData
        bd = reg._browser_data(
            page_name="EMAIL_COLLECTION",
            event_type="PageSubmit",
            context="profile"
        )
        
        print(f"  📊 browserData 分析:")
        print(f"    - cookies 数量: {len(bd['cookies'])}")
        print(f"    - cookies 内容: {list(bd['cookies'].keys())}")
        print(f"    - timeSpentOnPage: {bd['attributes']['timeSpentOnPage']}")
        print(f"    - visitorId: {bd['attributes'].get('visitorId', 'None')}")
        print(f"    - fingerprint 长度: {len(bd['attributes']['fingerprint'])}")
        
        print("\n5️⃣ 生成真实的 send-otp payload...")
        
        # 生成真实的 payload
        payload = {
            "workflowState": reg.profile_wf_state,
            "email": email,
            "browserData": bd
        }
        
        print(f"  📊 payload 分析:")
        print(f"    - workflowState: {payload['workflowState']}")
        print(f"    - email: {payload['email']}")
        print(f"    - browserData.cookies 数量: {len(payload['browserData']['cookies'])}")
        
        print("\n6️⃣ 分析 TES 阻止的可能原因...")
        
        problems = []
        
        # 检查 cookies
        if len(bd['cookies']) == 0:
            problems.append("❌ 致命问题: browserData 中 cookies 为空")
        elif len(bd['cookies']) < 3:
            problems.append("⚠️ cookies 数量过少，可能不够真实")
        
        # 检查 visitorId
        if not bd['attributes'].get('visitorId'):
            problems.append("❌ 缺少 visitorId")
        
        # 检查指纹
        if len(bd['attributes']['fingerprint']) < 1000:
            problems.append("⚠️ 指纹过短，可能不够真实")
        
        # 检查时间
        time_spent = int(bd['attributes']['timeSpentOnPage'])
        if time_spent < 5000:
            problems.append(f"⚠️ timeSpentOnPage 过短: {time_spent}ms")
        elif time_spent > 60000:
            problems.append(f"⚠️ timeSpentOnPage 过长: {time_spent}ms")
        
        # 检查必要的 cookies
        required_cookies = ["i18next", "aws-user-profile-ubid", "aws-ubid-main"]
        for cookie in required_cookies:
            if cookie not in bd['cookies']:
                problems.append(f"❌ 缺少关键 cookie: {cookie}")
        
        if problems:
            print(f"  🚨 发现 {len(problems)} 个问题:")
            for i, problem in enumerate(problems, 1):
                print(f"    {i}. {problem}")
        else:
            print("  ✅ 没有发现明显问题")
        
        print("\n7️⃣ 保存调试数据...")
        
        # 保存完整的调试数据
        debug_data = {
            "email": email,
            "browser_data": bd,
            "payload": payload,
            "session_cookies": [
                {"name": c.name, "value": c.value, "domain": c.domain}
                for c in reg.s.cookies.jar
                if "amazon.com" in (c.domain or "")
            ],
            "problems": problems,
            "analysis": {
                "cookies_count": len(bd['cookies']),
                "has_visitor_id": bool(bd['attributes'].get('visitorId')),
                "fingerprint_length": len(bd['attributes']['fingerprint']),
                "time_spent": int(bd['attributes']['timeSpentOnPage'])
            }
        }
        
        with open('debug_real_send_otp_output.json', 'w', encoding='utf-8') as f:
            json.dump(debug_data, f, indent=2, ensure_ascii=False)
        
        print(f"  📄 完整调试数据已保存到: debug_real_send_otp_output.json")
        
        return len(problems) == 0
        
    except Exception as e:
        print(f"❌ 调试失败: {e}")
        import traceback
        traceback.print_exc()
        return False

def analyze_tes_blocking_patterns():
    """分析 TES 阻止模式"""
    print("\n" + "=" * 60)
    print("🎯 分析 TES 阻止模式")
    print("=" * 60)
    
    print("\n📊 TES 检测的可能维度:")
    print("  1. 🍪 Cookies 数据:")
    print("     - 数量: 真实浏览器通常有 5-15 个 cookies")
    print("     - 内容: 必须包含 AWS 特定的 cookies")
    print("     - 域名: 必须来自 amazon.com 域")
    
    print("\n  2. 🖱️ 用户行为:")
    print("     - timeSpentOnPage: 输入邮箱需要 8-25 秒")
    print("     - 交互序列: 必须有合理的页面操作")
    print("     - 请求间隔: 不能太快也不能太规律")
    
    print("\n  3. 🔍 设备指纹:")
    print("     - fingerprint: 必须动态生成，每次不同")
    print("     - visitorId: 必须存在且一致")
    print("     - 浏览器特征: 必须符合真实浏览器")
    
    print("\n  4. 🌐 网络特征:")
    print("     - User-Agent: 必须真实且一致")
    print("     - 请求头: 必须包含必要的浏览器头")
    print("     - TLS 指纹: 必须符合真实浏览器")
    
    print("\n💡 关键发现:")
    print("  - TES 可能检测多个维度的异常")
    print("  - 单一修复可能不够，需要综合优化")
    print("  - 需要模拟完整的真实用户行为")

def main():
    """主函数"""
    print("🚀 TES 阻止问题终极调试")
    print("=" * 60)
    
    # 实时调试 send-otp 过程
    success = debug_real_send_otp_process()
    
    # 分析 TES 阻止模式
    analyze_tes_blocking_patterns()
    
    print("\n" + "=" * 60)
    print("📋 终极诊断")
    print("=" * 60)
    
    if success:
        print("\n✅ 调试成功:")
        print("  - 没有发现明显问题")
        print("  - TES 阻止可能有其他原因")
        print("  - 需要更深入的分析")
    else:
        print("\n❌ 调试发现问题:")
        print("  - browserData 存在问题")
        print("  - 这就是 TES 阻止的根本原因")
        print("  - 需要针对性修复")
    
    print("\n🔍 下一步行动:")
    print("  1. 检查 debug_real_send_otp_output.json")
    print("  2. 分析具体的问题点")
    print("  3. 实施针对性的修复")
    print("  4. 验证修复效果")
    
    print("\n💡 关键结论:")
    print("  - 必须彻底解决 browserData 的问题")
    print("  - TES 检测比想象中更严格")
    print("  - 需要更激进的规避策略")
    
    print("\n" + "=" * 60)

if __name__ == "__main__":
    main()
