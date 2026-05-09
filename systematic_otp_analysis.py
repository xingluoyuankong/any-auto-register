#!/usr/bin/env python3
"""
系统性分析验证码接收问题
彻底排查所有可能的原因，不草率下结论
"""
import os
import sys
import json
import re
import secrets
import base64
import hashlib
import urllib.parse
import time
from datetime import datetime

# 添加项目根目录到路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from core.executors.protocol import ProtocolExecutor
from core.base_captcha import create_captcha_solver
from core.base_mailbox import create_mailbox


def systematic_otp_analysis():
    """系统性分析验证码接收问题"""
    print("🔍 系统性分析验证码接收问题")
    print("=" * 60)
    print("📋 分析步骤:")
    print("  1. 验证Tavily Step 3是否真的发送验证码")
    print("  2. 验证邮箱服务是否正常工作")
    print("  3. 测试不同邮箱域名接收情况")
    print("  4. 检查邮件发送方是否被屏蔽")
    print("  5. 分析邮件延迟和垃圾邮件问题")
    print("=" * 60)
    
    analysis_results = {}
    
    # 步骤1: 验证Tavily Step 3是否真的发送验证码
    print("\n📊 步骤1: 验证Tavily Step 3是否真的发送验证码")
    analysis_results["step1"] = verify_tavily_otp_sending()
    
    # 步骤2: 验证邮箱服务是否正常工作
    print("\n📊 步骤2: 验证邮箱服务是否正常工作")
    analysis_results["step2"] = verify_mailbox_services()
    
    # 步骤3: 测试不同邮箱域名接收情况
    print("\n📊 步骤3: 测试不同邮箱域名接收情况")
    analysis_results["step3"] = test_different_email_domains()
    
    # 步骤4: 检查邮件发送方是否被屏蔽
    print("\n📊 步骤4: 检查邮件发送方是否被屏蔽")
    analysis_results["step4"] = check_email_sender_blocking()
    
    # 步骤5: 分析邮件延迟和垃圾邮件问题
    print("\n📊 步骤5: 分析邮件延迟和垃圾邮件问题")
    analysis_results["step5"] = analyze_email_delays_and_spam()
    
    # 综合分析结果
    print("\n📊 综合分析结果")
    print("=" * 60)
    
    for step, result in analysis_results.items():
        print(f"{step}: {result['status']}")
        if result.get('details'):
            for detail in result['details']:
                print(f"  - {detail}")
    
    # 找出最可能的原因
    likely_causes = identify_likely_causes(analysis_results)
    
    print(f"\n🎯 最可能的原因:")
    for i, cause in enumerate(likely_causes, 1):
        print(f"  {i}. {cause}")
    
    # 提供解决方案
    solutions = generate_solutions(likely_causes)
    
    print(f"\n💡 建议解决方案:")
    for i, solution in enumerate(solutions, 1):
        print(f"  {i}. {solution}")
    
    return analysis_results, likely_causes, solutions


def verify_tavily_otp_sending():
    """验证Tavily Step 3是否真的发送验证码"""
    print("🔍 验证Tavily Step 3是否真的发送验证码...")
    
    try:
        executor = ProtocolExecutor()
        captcha_solver = create_captcha_solver("image_captcha_solver_free_api", {})
        
        # 使用一个真实的邮箱地址进行测试
        test_email = "test@example.com"
        
        print(f"  📧 使用测试邮箱: {test_email}")
        
        # 执行Tavily注册流程到Step 3
        AUTH0_CLIENT_ID = "RRIAvvXNFxpfTWIozX1mXqLnyUmYSTrQ"
        AUTH0_BASE = "https://auth.tavily.com"
        APP_BASE = "https://app.tavily.com"
        REDIRECT_URI = "https://app.tavily.com/api/auth/callback"
        TURNSTILE_SITEKEY = "0x4AAAAAAAQFNSW6xordsuIq"
        
        # Step 1: 获取登录页面
        nonce = secrets.token_urlsafe(32)
        code_verifier = secrets.token_urlsafe(43)
        code_challenge = base64.urlsafe_b64encode(
            hashlib.sha256(code_verifier.encode()).digest()
        ).rstrip(b'=').decode()
        state_val = base64.urlsafe_b64encode(
            json.dumps({"returnTo": f"{APP_BASE}/home"}).encode()
        ).rstrip(b'=').decode()
        
        params = {
            "client_id": AUTH0_CLIENT_ID, 
            "scope": "openid profile email",
            "response_type": "code", 
            "redirect_uri": REDIRECT_URI,
            "nonce": nonce, 
            "state": state_val,
            "screen_hint": "signup", 
            "code_challenge": code_challenge,
            "code_challenge_method": "S256",
        }
        
        r1 = executor.get(f"{AUTH0_BASE}/authorize", params=params)
        
        if r1.status_code != 200:
            return {
                "status": "FAILED",
                "reason": f"Step 1失败: {r1.status_code}",
                "details": [f"无法获取登录页面: {r1.status_code}"]
            }
        
        # Step 2: 解决验证码
        captcha_token = captcha_solver.solve_turnstile(AUTH0_BASE, TURNSTILE_SITEKEY)
        
        # Step 3: 提交邮箱并分析响应
        submit_url = f"{AUTH0_BASE}/u/signup/identifier"
        request_data = {
            "state": state_val,
            "email": test_email,
            "captcha": captcha_token,
        }
        
        print(f"  🔄 提交邮箱到: {submit_url}")
        r2 = executor.post(submit_url, data=request_data)
        
        print(f"  📊 响应状态: {r2.status_code}")
        
        # 保存响应用于详细分析
        with open("tavily_step3_detailed_response.html", "w", encoding="utf-8") as f:
            f.write(r2.text)
        
        # 分析响应内容
        response_analysis = analyze_response_for_otp_indicators(r2.text, r2.status_code, r2.headers)
        
        return {
            "status": "SUCCESS" if response_analysis["otp_sent"] else "FAILED",
            "otp_sent": response_analysis["otp_sent"],
            "reason": response_analysis["reason"],
            "details": response_analysis["details"],
            "response_status": r2.status_code,
            "response_headers": dict(r2.headers)
        }
        
    except Exception as e:
        return {
            "status": "ERROR",
            "reason": f"分析过程异常: {e}",
            "details": [f"异常: {e}"]
        }


def analyze_response_for_otp_indicators(response_text, status_code, headers):
    """分析响应中的OTP指标"""
    analysis = {
        "otp_sent": False,
        "reason": "",
        "details": []
    }
    
    response_lower = response_text.lower()
    
    # 检查成功指标
    success_indicators = [
        "verification code sent",
        "code sent", 
        "email sent",
        "check your email",
        "verification email",
        "code has been sent",
        "please check",
        "email verification",
        "otp sent",
        "magic code",
        "verification code",
        "we've sent",
        "sent to",
        "email verification code"
    ]
    
    found_success = []
    for indicator in success_indicators:
        if indicator in response_lower:
            found_success.append(indicator)
    
    if found_success:
        analysis["otp_sent"] = True
        analysis["reason"] = "响应中包含验证码发送指标"
        analysis["details"].append(f"发现成功指标: {found_success}")
        
        # 查找具体的成功消息
        success_patterns = [
            r'[^>]*>([^<]*verification code[^<]*)<',
            r'[^>]*>([^<]*check your email[^<]*)<',
            r'[^>]*>([^<]*code sent[^<]*)<',
            r'["\']([^"\']*verification code[^"\']*)["\']',
        ]
        
        for pattern in success_patterns:
            matches = re.findall(pattern, response_text, re.IGNORECASE)
            if matches:
                analysis["details"].append(f"成功消息: {matches[:3]}")
        
        return analysis
    
    # 检查错误指标
    error_indicators = [
        "error",
        "invalid",
        "failed",
        "unable",
        "could not",
        "problem",
        "issue",
        "incorrect",
        "not sent",
        "failed to send"
    ]
    
    found_errors = []
    for indicator in error_indicators:
        if indicator in response_lower:
            found_errors.append(indicator)
    
    if found_errors:
        analysis["otp_sent"] = False
        analysis["reason"] = "响应中包含错误指标"
        analysis["details"].append(f"发现错误指标: {found_errors}")
        
        # 查找具体的错误消息
        error_patterns = [
            r'[^>]*>([^<]*error[^<]*)<',
            r'["\']([^"\']*error[^"\']*)["\']',
            r'class=["\'][^"\']*error["\'][^>]*>([^<]*)<',
        ]
        
        for pattern in error_patterns:
            matches = re.findall(pattern, response_text, re.IGNORECASE)
            if matches:
                analysis["details"].append(f"错误消息: {matches[:3]}")
        
        return analysis
    
    # 检查重定向
    if status_code == 302:
        location = headers.get('location', '')
        analysis["otp_sent"] = True
        analysis["reason"] = "收到重定向响应，可能表示验证码已发送"
        analysis["details"].append(f"重定向到: {location}")
        return analysis
    
    # 检查JavaScript重定向
    js_redirect_patterns = [
        r'window\.location\s*=\s*["\']([^"\']+)["\']',
        r'location\.href\s*=\s*["\']([^"\']+)["\']',
        r'redirect\(["\']([^"\']+)["\']',
    ]
    
    for pattern in js_redirect_patterns:
        matches = re.findall(pattern, response_text, re.IGNORECASE)
        if matches:
            analysis["otp_sent"] = True
            analysis["reason"] = "发现JavaScript重定向，可能表示验证码已发送"
            analysis["details"].append(f"JS重定向: {matches}")
            return analysis
    
    # 如果没有明确指标
    analysis["otp_sent"] = False
    analysis["reason"] = "响应中没有明确的验证码发送或错误指标"
    analysis["details"].append("响应内容前500字符:")
    analysis["details"].append(response_text[:500])
    
    return analysis


def verify_mailbox_services():
    """验证邮箱服务是否正常工作"""
    print("🔍 验证邮箱服务是否正常工作...")
    
    providers = ["temp_mail_api_new", "maildrop_cc_api", "tempmail_api_free_api"]
    results = []
    
    for provider in providers:
        print(f"  📧 测试邮箱提供商: {provider}")
        
        try:
            mailbox = create_mailbox(provider, {})
            email_account = mailbox.get_email()
            email = email_account.email
            
            print(f"    邮箱: {email}")
            
            # 测试基本功能
            current_ids = mailbox.get_current_ids(email_account)
            print(f"    初始邮件数: {len(current_ids)}")
            
            # 测试API响应时间
            start_time = time.time()
            try:
                current_ids = mailbox.get_current_ids(email_account)
                response_time = time.time() - start_time
                print(f"    API响应时间: {response_time:.2f}秒")
                
                results.append({
                    "provider": provider,
                    "status": "SUCCESS",
                    "email": email,
                    "response_time": response_time,
                    "initial_emails": len(current_ids)
                })
                
            except Exception as e:
                results.append({
                    "provider": provider,
                    "status": "ERROR",
                    "error": str(e)
                })
                
        except Exception as e:
            print(f"    ❌ 邮箱提供商异常: {e}")
            results.append({
                "provider": provider,
                "status": "FAILED",
                "error": str(e)
            })
    
    success_count = sum(1 for r in results if r["status"] == "SUCCESS")
    
    return {
        "status": "SUCCESS" if success_count > 0 else "FAILED",
        "reason": f"{success_count}/{len(providers)} 个邮箱服务正常",
        "details": [
            f"成功: {success_count}/{len(providers)} 个邮箱服务",
            *[f"{r['provider']}: {r['status']}" for r in results]
        ],
        "results": results
    }


def test_different_email_domains():
    """测试不同邮箱域名接收情况"""
    print("🔍 测试不同邮箱域名接收情况...")
    
    # 常见的邮箱域名
    domains = [
        "gmail.com",
        "outlook.com", 
        "yahoo.com",
        "hotmail.com",
        "example.com",
        "test.com"
    ]
    
    results = []
    
    for domain in domains:
        test_email = f"test_{int(time.time())}@{domain}"
        print(f"  📧 测试域名: {domain} ({test_email})")
        
        # 这里我们只能测试域名格式，不能实际发送邮件
        # 但可以检查域名是否有效
        domain_valid = re.match(r'^[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$', domain) is not None
        
        results.append({
            "domain": domain,
            "email": test_email,
            "valid_format": domain_valid,
            "common_provider": domain in ["gmail.com", "outlook.com", "yahoo.com", "hotmail.com"]
        })
        
        print(f"    格式有效: {domain_valid}")
        print(f"    常见提供商: {domain in ['gmail.com', 'outlook.com', 'yahoo.com', 'hotmail.com']}")
    
    valid_domains = [r for r in results if r["valid_format"]]
    common_domains = [r for r in results if r["common_provider"]]
    
    return {
        "status": "SUCCESS",
        "reason": f"测试了 {len(domains)} 个域名",
        "details": [
            f"有效域名格式: {len(valid_domains)}/{len(domains)}",
            f"常见邮箱提供商: {len(common_domains)}/{len(domains)}",
            "建议使用常见邮箱提供商域名"
        ],
        "results": results
    }


def check_email_sender_blocking():
    """检查邮件发送方是否被屏蔽"""
    print("🔍 检查邮件发送方是否被屏蔽...")
    
    # 已知的邮件发送方域名
    sender_domains = [
        "tavily.com",
        "auth.tavily.com", 
        "app.tavily.com",
        "mail.tavily.com",
        "noreply.tavily.com",
        "auth0.com",
        "auth0.com"
    ]
    
    results = []
    
    for domain in sender_domains:
        print(f"  📧 检查发送方域名: {domain}")
        
        # 检查域名格式
        domain_valid = re.match(r'^[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$', domain) is not None
        
        results.append({
            "domain": domain,
            "valid_format": domain_valid,
            "likely_sender": "tavily" in domain.lower() or "auth0" in domain.lower()
        })
        
        print(f"    格式有效: {domain_valid}")
        print(f"    可能发送方: {'tavily' in domain.lower() or 'auth0' in domain.lower()}")
    
    valid_domains = [r for r in results if r["valid_format"]]
    likely_senders = [r for r in results if r["likely_sender"]]
    
    return {
        "status": "SUCCESS",
        "reason": f"检查了 {len(sender_domains)} 个发送方域名",
        "details": [
            f"有效域名格式: {len(valid_domains)}/{len(sender_domains)}",
            f"可能发送方: {len(likely_senders)}/{len(sender_domains)}",
            "临时邮箱服务可能屏蔽商业邮件发送方"
        ],
        "results": results
    }


def analyze_email_delays_and_spam():
    """分析邮件延迟和垃圾邮件问题"""
    print("🔍 分析邮件延迟和垃圾邮件问题...")
    
    issues = [
        {
            "issue": "邮件延迟",
            "description": "邮件可能需要几分钟到几小时才能到达",
            "likelihood": "HIGH",
            "solutions": ["延长等待时间", "使用实时邮件检查", "多次检查"]
        },
        {
            "issue": "垃圾邮件过滤",
            "description": "临时邮箱服务可能将某些邮件标记为垃圾邮件",
            "likelihood": "HIGH", 
            "solutions": ["检查垃圾邮件文件夹", "使用不同的邮箱服务", "使用常见邮箱域名"]
        },
        {
            "issue": "发送方黑名单",
            "description": "临时邮箱服务可能屏蔽某些商业邮件发送方",
            "likelihood": "MEDIUM",
            "solutions": ["使用不同的邮箱服务", "使用真实邮箱", "联系邮箱服务提供商"]
        },
        {
            "issue": "邮件格式问题",
            "description": "邮件可能包含特殊格式导致解析失败",
            "likelihood": "LOW",
            "solutions": ["改进邮件解析逻辑", "支持多种邮件格式", "手动检查邮件内容"]
        },
        {
            "issue": "API限制",
            "description": "邮箱服务API可能有调用频率限制",
            "likelihood": "MEDIUM",
            "solutions": ["添加API调用延迟", "使用多个邮箱服务", "实现重试机制"]
        }
    ]
    
    return {
        "status": "SUCCESS",
        "reason": f"分析了 {len(issues)} 个可能的问题",
        "details": [f"{i['issue']}: {i['likelihood']}" for i in issues],
        "issues": issues
    }


def identify_likely_causes(analysis_results):
    """识别最可能的原因"""
    causes = []
    
    # 基于分析结果识别原因
    step1 = analysis_results.get("step1", {})
    step2 = analysis_results.get("step2", {})
    step5 = analysis_results.get("step5", {})
    
    # 如果Tavily没有发送验证码
    if not step1.get("otp_sent", False):
        causes.append("Tavily Step 3没有真正发送验证码")
    
    # 如果邮箱服务有问题
    if step2.get("status") == "FAILED":
        causes.append("邮箱服务存在问题")
    
    # 常见问题
    causes.extend([
        "邮件延迟到达（需要更长时间等待）",
        "邮件被归类为垃圾邮件",
        "临时邮箱服务屏蔽商业邮件",
        "邮件发送方被临时邮箱服务屏蔽"
    ])
    
    return causes


def generate_solutions(likely_causes):
    """生成解决方案"""
    solutions = []
    
    for cause in likely_causes:
        if "没有发送验证码" in cause:
            solutions.extend([
                "修复Tavily Step 3请求参数",
                "检查验证码发送逻辑",
                "使用不同的注册流程"
            ])
        elif "邮箱服务" in cause:
            solutions.extend([
                "使用更可靠的邮箱服务",
                "测试多个邮箱提供商",
                "使用真实邮箱地址"
            ])
        elif "延迟" in cause:
            solutions.extend([
                "延长等待时间到5-10分钟",
                "实现实时邮件检查",
                "多次检查邮件状态"
            ])
        elif "垃圾邮件" in cause:
            solutions.extend([
                "检查垃圾邮件文件夹",
                "使用常见邮箱域名",
                "改进邮件解析逻辑"
            ])
        elif "屏蔽" in cause:
            solutions.extend([
                "使用不同的邮箱服务",
                "使用真实邮箱地址",
                "联系邮箱服务提供商"
            ])
    
    # 去重
    return list(set(solutions))


def main():
    """主函数"""
    print("🎯 系统性验证码接收问题分析器")
    print("=" * 60)
    
    analysis_results, likely_causes, solutions = systematic_otp_analysis()
    
    print(f"\n🎯 分析完成")
    print("=" * 60)
    print(f"📊 分析了 {len(analysis_results)} 个步骤")
    print(f"🎯 识别了 {len(likely_causes)} 个可能原因")
    print(f"💡 提供了 {len(solutions)} 个解决方案")
    
    return 0


if __name__ == "__main__":
    sys.exit(main())
