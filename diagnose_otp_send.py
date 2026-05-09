#!/usr/bin/env python3
"""
诊断OTP发送失败问题
精确定位空响应的根本原因
"""
import os
import sys
import json
import time
import random
import re
import struct
from curl_cffi import requests as cffi_requests

ACCOUNTS_URL = "https://accounts.x.ai"

def _pb_string(field: int, value: str) -> bytes:
    """生成protobuf字符串"""
    encoded = value.encode('utf-8')
    tag = (field << 3) | 2
    def _varint(n: int) -> bytes:
        buf = []
        while True:
            b = n & 0x7F
            n >>= 7
            if n:
                buf.append(b | 0x80)
            else:
                buf.append(b)
                break
        return bytes(buf)
    return _varint(tag) + _varint(len(encoded)) + encoded

def _grpc_frame(body: bytes) -> bytes:
    """生成gRPC帧"""
    return b'\x00' + struct.pack('>I', len(body)) + body

def diagnose_otp_send():
    print("🔍 诊断OTP发送失败问题")
    print("=" * 60)
    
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
    
    # 1. 初始化会话
    print("\n📋 步骤1: 初始化会话")
    try:
        response = session.get(f'{ACCOUNTS_URL}/sign-up', timeout=15)
        print(f"  注册页面状态: {response.status_code}")
        print(f"  响应大小: {len(response.content)} bytes")
        print(f"  Cookies数量: {len(response.cookies)}")
        
        if response.status_code == 200:
            print("  ✅ 会话初始化成功")
        else:
            print("  ❌ 会话初始化失败")
            return False
            
    except Exception as e:
        print(f"  ❌ 会话初始化异常: {e}")
        return False
    
    # 2. 测试邮箱
    test_email = "test@example.com"
    print(f"\n📧 步骤2: 测试OTP发送到 {test_email}")
    
    # 3. 生成protobuf请求体
    print("\n🔧 步骤3: 分析请求格式")
    body = _pb_string(1, test_email)
    grpc_data = _grpc_frame(body)
    
    print(f"  原始email: {test_email}")
    print(f"  protobuf长度: {len(body)} bytes")
    print(f"  gRPC帧长度: {len(grpc_data)} bytes")
    print(f"  protobuf内容 (hex): {body.hex()}")
    print(f"  gRPC帧内容 (hex): {grpc_data[:50].hex()}...")
    
    # 4. 测试多种端点和格式
    print("\n🎯 步骤4: 测试多种发送策略")
    
    strategies = [
        {
            "name": "标准gRPC-Web",
            "endpoint": "/auth_mgmt.AuthManagement/CreateEmailValidationCode",
            "headers": {
                "content-type": "application/grpc-web+proto",
                "x-grpc-web": "1",
                "accept": "application/grpc-web-text",
                "origin": ACCOUNTS_URL,
                "referer": f"{ACCOUNTS_URL}/sign-up",
                "x-user-agent": "grpc-web-javascript/0.1.0"
            },
            "data": grpc_data
        },
        {
            "name": "JSON格式",
            "endpoint": "/auth_mgmt.AuthManagement/CreateEmailValidationCode",
            "headers": {
                "content-type": "application/json",
                "accept": "application/json",
                "origin": ACCOUNTS_URL,
                "referer": f"{ACCOUNTS_URL}/sign-up",
                "x-requested-with": "XMLHttpRequest"
            },
            "data": json.dumps({"email": test_email}).encode()
        },
        {
            "name": "Form表单",
            "endpoint": "/auth_mgmt.AuthManagement/CreateEmailValidationCode",
            "headers": {
                "content-type": "application/x-www-form-urlencoded",
                "accept": "application/json",
                "origin": ACCOUNTS_URL,
                "referer": f"{ACCOUNTS_URL}/sign-up"
            },
            "data": f"email={test_email}".encode()
        },
        {
            "name": "备用端点1",
            "endpoint": "/api/auth_mgmt.AuthManagement/CreateEmailValidationCode",
            "headers": {
                "content-type": "application/grpc-web+proto",
                "x-grpc-web": "1",
                "accept": "application/grpc-web-text",
                "origin": ACCOUNTS_URL,
                "referer": f"{ACCOUNTS_URL}/sign-up"
            },
            "data": grpc_data
        },
        {
            "name": "备用端点2",
            "endpoint": "/auth/send-verification-code",
            "headers": {
                "content-type": "application/json",
                "accept": "application/json",
                "origin": ACCOUNTS_URL,
                "referer": f"{ACCOUNTS_URL}/sign-up"
            },
            "data": json.dumps({"email": test_email}).encode()
        }
    ]
    
    for strategy in strategies:
        print(f"\n  🔧 测试策略: {strategy['name']}")
        print(f"    端点: {strategy['endpoint']}")
        print(f"    数据格式: {strategy['headers']['content-type']}")
        print(f"    数据大小: {len(strategy['data'])} bytes")
        
        try:
            # 添加延迟
            time.sleep(random.uniform(0.5, 1.5))
            
            response = session.post(
                f"{ACCOUNTS_URL}{strategy['endpoint']}",
                headers=strategy['headers'],
                data=strategy['data'],
                timeout=30
            )
            
            print(f"    HTTP状态: {response.status_code}")
            print(f"    响应大小: {len(response.content)} bytes")
            print(f"    响应headers: {dict(response.headers)}")
            
            # 详细分析响应
            if len(response.content) == 0:
                print(f"    ⚠️ 空响应")
                
                # 检查响应头中的gRPC状态
                grpc_status = response.headers.get('grpc-status', '')
                grpc_message = response.headers.get('grpc-message', '')
                
                if grpc_status:
                    print(f"    📊 gRPC状态: {grpc_status}")
                    print(f"    📊 gRPC消息: {grpc_message}")
                    
                    if grpc_status == '0':
                        print(f"    🎉 gRPC成功! (状态0)")
                        return True
                    else:
                        print(f"    ❌ gRPC失败: {grpc_status}")
                else:
                    print(f"    ❓ 无gRPC状态信息")
                    
            elif len(response.content) > 0:
                content_preview = response.content[:200].decode('utf-8', errors='ignore')
                print(f"    📄 响应预览: {content_preview}")
                
                # 检查是否是gRPC响应
                if b'grpc-status:' in response.content:
                    print(f"    📊 包含gRPC状态信息")
                    status_match = re.search(b'grpc-status:\\s*(\\d+)', response.content)
                    if status_match:
                        grpc_status = int(status_match.group(1))
                        print(f"    📊 gRPC状态: {grpc_status}")
                        if grpc_status == 0:
                            print(f"    🎉 gRPC成功!")
                            return True
                
                # 检查是否是JSON响应
                try:
                    json_data = json.loads(response.content.decode('utf-8', errors='ignore'))
                    print(f"    📊 JSON响应: {json_data}")
                    if json_data.get('success') or json_data.get('status') == 0:
                        print(f"    🎉 JSON成功!")
                        return True
                except:
                    pass
            
        except Exception as e:
            print(f"    ❌ 请求异常: {e}")
    
    print(f"\n❌ 所有策略都失败")
    return False

def main():
    success = diagnose_otp_send()
    
    print("\n" + "=" * 60)
    if success:
        print("🎯 结论: 找到有效的OTP发送策略")
        print("✅ 需要更新代码使用成功的策略")
    else:
        print("🎯 结论: 所有OTP发送策略都失败")
        print("❌ 可能的原因:")
        print("  - API端点已变更")
        print("  - 请求格式不正确")
        print("  - 需要额外的认证或参数")
        print("  - 服务器端逻辑变更")
    
    return success

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
