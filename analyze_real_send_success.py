#!/usr/bin/env python3
"""
分析真实的OTP发送成功信号
区分静态页面文案和服务端确认的业务成功
"""
import re
import json
import time
from curl_cffi import requests as cffi_requests

ACCOUNTS_URL = "https://accounts.x.ai"

def analyze_real_send_success():
    print("🔍 分析真实的OTP发送成功信号")
    print("=" * 60)
    print("目标：区分静态页面文案和服务端确认的业务成功")
    
    # 创建会话
    session = cffi_requests.Session(impersonate="chrome133a", timeout=30)
    session.headers.update({
        "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/133.0.0.0 Safari/537.36",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,image/apng,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.9",
        "Accept-Encoding": "gzip, deflate, br",
        "sec-ch-ua": '"Not(A:Brand";v="99", "Google Chrome";v="133", "Chromium";v="133"',
        "sec-ch-ua-mobile": "?0",
        "sec-ch-ua-platform": '"macOS"',
        "sec-fetch-dest": "document",
        "sec-fetch-mode": "navigate",
        "sec-fetch-site": "none",
        "sec-fetch-user": "?1",
        "upgrade-insecure-requests": "1"
    })
    
    # 1. 获取原始注册页面作为基准
    print("\n📄 步骤1: 获取原始注册页面作为基准")
    try:
        response = session.get(f'{ACCOUNTS_URL}/sign-up', timeout=15)
        original_content = response.content.decode('utf-8', errors='ignore')
        
        print(f"  原始页面状态: {response.status_code}")
        print(f"  原始页面大小: {len(original_content)} bytes")
        
        # 分析原始页面的关键词
        original_keywords = _analyze_page_keywords(original_content)
        print(f"  原始页面关键词: {original_keywords}")
        
    except Exception as e:
        print(f"  ❌ 获取原始页面失败: {e}")
        return False
    
    # 2. 测试POST请求并分析变化
    print("\n🚀 步骤2: 测试POST请求并分析页面变化")
    
    test_email = "test@example.com"
    
    # 发送POST请求
    try:
        form_data = f"email={test_email}"
        
        response = session.post(
            f"{ACCOUNTS_URL}/sign-up",
            headers={
                "content-type": "application/x-www-form-urlencoded",
                "origin": ACCOUNTS_URL,
                "referer": f"{ACCOUNTS_URL}/sign-up"
            },
            data=form_data,
            timeout=30
        )
        
        post_content = response.content.decode('utf-8', errors='ignore')
        
        print(f"  POST响应状态: {response.status_code}")
        print(f"  POST响应大小: {len(post_content)} bytes")
        
        # 分析POST后页面的关键词
        post_keywords = _analyze_page_keywords(post_content)
        print(f"  POST页面关键词: {post_keywords}")
        
        # 比较页面变化
        page_changes = _compare_pages(original_content, post_content)
        print(f"  📊 页面变化分析:")
        for change_type, details in page_changes.items():
            print(f"    {change_type}: {details}")
        
    except Exception as e:
        print(f"  ❌ POST请求失败: {e}")
        return False
    
    # 3. 寻找硬证据 - 服务端确认信号
    print("\n🔍 步骤3: 寻找硬证据 - 服务端确认信号")
    
    hard_evidence = _find_hard_evidence(post_content, response.headers)
    
    if hard_evidence:
        print(f"  ✅ 找到硬证据:")
        for evidence_type, evidence in hard_evidence.items():
            print(f"    {evidence_type}: {evidence}")
    else:
        print(f"  ❌ 未找到硬证据")
    
    # 4. 分析响应头中的业务信号
    print("\n📋 步骤4: 分析响应头中的业务信号")
    
    header_signals = _analyze_response_headers(response.headers)
    print(f"  📋 响应头信号:")
    for signal_type, signal in header_signals.items():
        print(f"    {signal_type}: {signal}")
    
    # 5. 检查是否有重定向或状态变化
    print("\n🔄 步骤5: 检查重定向和状态变化")
    
    # 检查是否有重定向
    if response.status_code in [301, 302, 303, 307, 308]:
        location = response.headers.get('location', '')
        print(f"  🔄 重定向到: {location}")
    else:
        print(f"  ✅ 无重定向")
    
    # 检查页面URL是否变化
    final_url = response.url
    if final_url != f"{ACCOUNTS_URL}/sign-up":
        print(f"  🔄 URL变化: {final_url}")
    else:
        print(f"  ✅ URL未变化")
    
    # 6. 测试不同的请求参数
    print("\n🧪 步骤6: 测试不同的请求参数")
    
    test_scenarios = [
        {"email": "nonexistent@test.com", "description": "不存在的邮箱"},
        {"email": "invalid-email", "description": "无效邮箱格式"},
        {"email": "test@alreadyused.com", "description": "可能已使用的邮箱"}
    ]
    
    for scenario in test_scenarios:
        print(f"\n  🧪 测试场景: {scenario['description']}")
        
        try:
            # 创建新会话避免干扰
            test_session = cffi_requests.Session(impersonate="chrome133a", timeout=15)
            test_session.headers.update(session.headers)
            
            # 获取基准页面
            base_response = test_session.get(f'{ACCOUNTS_URL}/sign-up', timeout=10)
            base_content = base_response.content.decode('utf-8', errors='ignore')
            
            # 发送POST请求
            form_data = f"email={scenario['email']}"
            post_response = test_session.post(
                f"{ACCOUNTS_URL}/sign-up",
                headers={
                    "content-type": "application/x-www-form-urlencoded",
                    "origin": ACCOUNTS_URL,
                    "referer": f"{ACCOUNTS_URL}/sign-up"
                },
                data=form_data,
                timeout=15
            )
            
            post_content = post_response.content.decode('utf-8', errors='ignore')
            
            # 分析差异
            changes = _compare_pages(base_content, post_content)
            
            print(f"    状态: {post_response.status_code} | 大小: {len(post_content)}")
            print(f"    变化: {changes}")
            
            # 寻找硬证据
            evidence = _find_hard_evidence(post_content, post_response.headers)
            if evidence:
                print(f"    证据: {evidence}")
            else:
                print(f"    无硬证据")
                
        except Exception as e:
            print(f"    ❌ 测试失败: {e}")
    
    # 7. 结论
    print("\n🎯 结论分析:")
    
    # 判断是否真的发送成功
    real_success = _determine_real_success(
        original_content, 
        post_content, 
        response.headers, 
        hard_evidence, 
        page_changes
    )
    
    if real_success["success"]:
        print(f"  ✅ 真实发送成功:")
        print(f"    依据: {real_success['reason']}")
        print(f"    证据: {real_success['evidence']}")
    else:
        print(f"  ❌ 发送未成功或无法确认:")
        print(f"    原因: {real_success['reason']}")
        print(f"    建议: {real_success['suggestion']}")
    
    return real_success["success"]

def _analyze_page_keywords(content):
    """分析页面中的关键词"""
    keywords = []
    
    # 检查成功相关关键词
    success_keywords = [
        'email sent', 'check your email', 'verification sent', 
        'code sent', 'please check', 'inbox', 'spam folder',
        'junk folder', 'few minutes', 'arrive shortly',
        'confirmation sent', 'verification email'
    ]
    
    for keyword in success_keywords:
        if keyword in content.lower():
            keywords.append(keyword)
    
    # 检查错误相关关键词
    error_keywords = [
        'error', 'invalid', 'failed', 'unable', 'cannot',
        'incorrect', 'wrong', 'problem', 'issue'
    ]
    
    for keyword in error_keywords:
        if keyword in content.lower():
            keywords.append(f"ERROR:{keyword}")
    
    return keywords

def _compare_pages(original, new):
    """比较两个页面的差异"""
    changes = {}
    
    # 大小变化
    size_diff = len(new) - len(original)
    changes['size_change'] = f"{size_diff:+d} bytes"
    
    # 内容相似度
    original_set = set(original.lower())
    new_set = set(new.lower())
    similarity = len(original_set & new_set) / len(original_set | new_set)
    changes['similarity'] = f"{similarity:.2%}"
    
    # 检查是否有新增的成功消息
    original_success = _analyze_page_keywords(original)
    new_success = _analyze_page_keywords(new)
    
    added_success = [k for k in new_success if k not in original_success and not k.startswith('ERROR:')]
    if added_success:
        changes['added_success_keywords'] = added_success
    
    # 检查是否有新增的错误消息
    added_errors = [k for k in new_success if k not in original_success and k.startswith('ERROR:')]
    if added_errors:
        changes['added_error_keywords'] = added_errors
    
    # 检查页面结构变化
    if '<form' in original and '<form' not in new:
        changes['form_removed'] = True
    elif '<form' not in original and '<form' in new:
        changes['form_added'] = True
    
    return changes

def _find_hard_evidence(content, headers):
    """寻找硬证据 - 服务端确认信号"""
    evidence = {}
    
    # 1. 查找session ID或token
    session_patterns = [
        r'session["\']?\s*[:=]\s*["\']([^"\']+)["\']',
        r'token["\']?\s*[:=]\s*["\']([^"\']+)["\']',
        r'verification["\']?\s*[:=]\s*["\']([^"\']+)["\']',
        r'id["\']?\s*[:=]\s*["\']([a-f0-9-]{36})["\']',  # UUID
    ]
    
    for pattern in session_patterns:
        matches = re.findall(pattern, content, re.IGNORECASE)
        if matches:
            evidence['session/token'] = matches[0][:50]
            break
    
    # 2. 查找响应头中的业务信息
    for header, value in headers.items():
        if any(key in header.lower() for key in ['session', 'token', 'verification', 'id']):
            evidence[f'header_{header}'] = value[:50]
    
    # 3. 查找JavaScript中的状态变化
    js_patterns = [
        r'success["\']?\s*[:=]\s*true',
        r'sent["\']?\s*[:=]\s*true',
        r'verified["\']?\s*[:=]\s*true',
        r'status["\']?\s*[:=]\s*["\']sent["\']',
        r'status["\']?\s*[:=]\s*["\']success["\']'
    ]
    
    for pattern in js_patterns:
        if re.search(pattern, content, re.IGNORECASE):
            evidence['js_success_state'] = pattern
            break
    
    # 4. 查找特定的成功消息（不是静态文案）
    dynamic_success_patterns = [
        r'verification.*?sent.*?to.*?' + re.escape('test@example.com'),
        r'code.*?sent.*?to.*?' + re.escape('test@example.com'),
        r'email.*?sent.*?to.*?' + re.escape('test@example.com')
    ]
    
    for pattern in dynamic_success_patterns:
        if re.search(pattern, content, re.IGNORECASE):
            evidence['dynamic_success_message'] = "Found personalized success message"
            break
    
    return evidence

def _analyze_response_headers(headers):
    """分析响应头中的业务信号"""
    signals = {}
    
    # 检查重要的业务头
    business_headers = [
        'x-session-id', 'x-verification-id', 'x-transaction-id',
        'x-request-id', 'x-correlation-id', 'set-cookie'
    ]
    
    for header in business_headers:
        if header in headers:
            signals[header] = headers[header][:100]
    
    # 检查缓存控制
    cache_control = headers.get('cache-control', '')
    if 'no-cache' in cache_control or 'must-revalidate' in cache_control:
        signals['dynamic_content'] = True
    
    # 检查内容类型变化
    content_type = headers.get('content-type', '')
    signals['content_type'] = content_type
    
    return signals

def _determine_real_success(original, new, headers, evidence, changes):
    """判断是否真的发送成功"""
    
    # 硬证据优先
    if evidence:
        if 'session/token' in evidence or 'js_success_state' in evidence:
            return {
                "success": True,
                "reason": "找到服务端确认信号",
                "evidence": evidence
            }
    
    # 页面变化分析
    if changes.get('similarity') == '100.00%' and not changes.get('added_success_keywords'):
        return {
            "success": False,
            "reason": "页面完全相同，无任何变化",
            "suggestion": "请求可能被忽略，需要检查请求格式"
        }
    
    # 检查是否有动态内容指示
    dynamic_indicators = [
        changes.get('size_change', '0') != '0 bytes',
        changes.get('similarity', '100%') != '100.00%',
        evidence.get('dynamic_content')
    ]
    
    if any(dynamic_indicators):
        if changes.get('added_success_keywords'):
            return {
                "success": True,
                "reason": "页面有变化且新增成功关键词",
                "evidence": changes
            }
    
    # 如果只有静态关键词，无法确认
    if changes.get('added_success_keywords') and not any(dynamic_indicators):
        return {
            "success": False,
            "reason": "只有静态关键词匹配，无动态变化",
            "suggestion": "可能是误判，需要寻找更可靠的确认信号"
        }
    
    return {
        "success": False,
        "reason": "无法确认发送成功",
        "suggestion": "需要寻找其他验证方式或API端点"
    }

def main():
    success = analyze_real_send_success()
    
    print("\n" + "=" * 60)
    if success:
        print("🎯 确认真实发送成功!")
    else:
        print("🎯 发送成功无法确认，需要优化检测机制")
    print("💡 根据分析结果优化代码逻辑")

if __name__ == "__main__":
    main()
