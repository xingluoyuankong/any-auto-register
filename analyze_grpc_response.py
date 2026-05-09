#!/usr/bin/env python3
"""
分析Grok gRPC响应内容
找到正确的API端点和请求方式
"""
import requests
import re
import time
from curl_cffi import requests as cffi_requests

def analyze_grpc_response():
    print("🔍 分析Grok gRPC响应内容")
    print("=" * 60)
    
    ACCOUNTS_URL = "https://accounts.x.ai"
    
    # 创建会话
    session = cffi_requests.Session(impersonate="chrome131")
    session.headers.update({
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.9",
        "Accept-Encoding": "gzip, deflate, br",
        "Connection": "keep-alive"
    })
    
    # 1. 分析注册页面，找到真实的API端点
    print("📄 分析注册页面...")
    try:
        response = session.get(f'{ACCOUNTS_URL}/sign-up', timeout=15)
        print(f"注册页面状态: {response.status_code}")
        
        if response.status_code == 200:
            # 查找可能的API端点
            content = response.text
            
            # 查找gRPC相关端点
            grpc_patterns = [
                r'/auth_mgmt\.AuthManagement/[^"\']*',
                r'/[^"\']*\.AuthManagement/[^"\']*',
                r'/auth/[^"\']*',
                r'/api/[^"\']*',
                r'grpc[^"\']*',
                r'CreateEmailValidationCode',
                r'send.*code',
                r'verify.*code'
            ]
            
            print("\n🔍 查找API端点...")
            found_endpoints = set()
            for pattern in grpc_patterns:
                matches = re.findall(pattern, content, re.IGNORECASE)
                for match in matches:
                    found_endpoints.add(match)
                    print(f"  📍 发现端点: {match}")
            
            # 查找JavaScript中的API调用
            js_patterns = [
                r'fetch\([^)]*"([^"]*)"[^)]*\)',
                r'post\([^)]*"([^"]*)"[^)]*\)',
                r'url:\s*"([^"]*)"',
                r'endpoint:\s*"([^"]*)"',
                r'path:\s*"([^"]*)"'
            ]
            
            print("\n🔍 查找JavaScript API调用...")
            for pattern in js_patterns:
                matches = re.findall(pattern, content, re.IGNORECASE)
                for match in matches:
                    if 'auth' in match.lower() or 'api' in match.lower() or 'grpc' in match.lower():
                        found_endpoints.add(match)
                        print(f"  📍 发现JS端点: {match}")
            
            # 查找表单action
            form_pattern = r'action=["\']([^"\']*)["\']'
            form_matches = re.findall(form_pattern, content, re.IGNORECASE)
            print("\n🔍 查找表单action...")
            for match in form_matches:
                found_endpoints.add(match)
                print(f"  📍 发现表单: {match}")
            
        else:
            print(f"❌ 无法访问注册页面: {response.status_code}")
            
    except Exception as e:
        print(f"❌ 分析注册页面失败: {e}")
    
    # 2. 测试可能的端点
    print("\n🧪 测试可能的端点...")
    
    # 常见的端点变体
    possible_endpoints = [
        '/auth_mgmt.AuthManagement/CreateEmailValidationCode',
        '/auth/AuthManagement/CreateEmailValidationCode', 
        '/api/auth_mgmt.AuthManagement/CreateEmailValidationCode',
        '/v1/auth_mgmt.AuthManagement/CreateEmailValidationCode',
        '/rpc/AuthManagement/CreateEmailValidationCode',
        '/grpc/AuthManagement/CreateEmailValidationCode',
        '/auth/send-verification-code',
        '/api/auth/send-verification-code',
        '/v1/auth/send-verification-code',
        '/auth/request-code',
        '/api/auth/request-code',
        '/signup/send-code',
        '/api/signup/send-code'
    ]
    
    test_email = "test@example.com"
    
    for endpoint in possible_endpoints:
        try:
            print(f"\n🎯 测试端点: {endpoint}")
            
            # 测试GET请求
            get_response = session.get(f'{ACCOUNTS_URL}{endpoint}', timeout=10)
            print(f"  GET {get_response.status_code} - {len(get_response.content)} bytes")
            
            # 测试POST请求（gRPC格式）
            def _pb_string(field: int, value: str) -> bytes:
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
                import struct
                return b'\x00' + struct.pack('>I', len(body)) + body
            
            body = _pb_string(1, test_email)
            grpc_data = _grpc_frame(body)
            
            post_response = session.post(f'{ACCOUNTS_URL}{endpoint}',
                headers={
                    'content-type': 'application/grpc-web+proto',
                    'x-grpc-web': '1',
                    'origin': 'https://accounts.x.ai',
                    'referer': 'https://accounts.x.ai/sign-up'
                },
                data=grpc_data,
                timeout=10)
            
            print(f"  POST gRPC {post_response.status_code} - {len(post_response.content)} bytes")
            
            # 分析响应
            if post_response.status_code != 403:
                print(f"  🎉 端点 {endpoint} 响应正常!")
                
                # 检查是否是gRPC响应
                if post_response.content and post_response.content[0] == 0:
                    print(f"  ✅ 可能是有效的gRPC响应")
                elif b'grpc-status:' in post_response.content:
                    print(f"  ✅ 包含gRPC状态信息")
                else:
                    content_preview = post_response.content[:200].decode('utf-8', errors='ignore')
                    print(f"  📄 响应预览: {content_preview}")
            
            # 添加延迟避免被限制
            time.sleep(0.5)
            
        except Exception as e:
            print(f"  ❌ 测试失败: {e}")
    
    print("\n" + "=" * 60)
    print("🎯 分析完成！")
    print("💡 如果发现非403响应的端点，可能需要调整gRPC请求格式")

if __name__ == "__main__":
    analyze_grpc_response()
