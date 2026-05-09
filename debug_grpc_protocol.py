#!/usr/bin/env python3
"""
gRPC协议调试器
深入分析gRPC请求和响应，修复协议问题
"""
import os
import sys
import time
import json
import random
import struct
import secrets
import string
import hashlib
import re
from typing import Optional, Dict, Any, List, Tuple
from pathlib import Path

# 添加项目路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# 导入必要的库
try:
    from curl_cffi import requests as cffi_requests
    from curl_cffi.requests import BrowserType
    CURL_CFFI_AVAILABLE = True
except ImportError:
    CURL_CFFI_AVAILABLE = False


class GRPCProtocolDebugger:
    """gRPC协议调试器"""
    
    # 配置常量
    ACCOUNTS_URL = "https://accounts.x.ai"
    
    # 成功的浏览器指纹
    SUCCESS_FINGERPRINT = {
        "name": "chrome_136",
        "impersonate": BrowserType.chrome136,
        "headers": {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/136.0.0.0 Safari/537.36",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,image/apng,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.9,zh-CN;q=0.8,zh;q=0.7",
            "Accept-Encoding": "gzip, deflate, br, zstd",
            "sec-ch-ua": '"Chromium";v="136", "Google Chrome";v="136", "Not.A/Brand";v="99"',
            "sec-ch-ua-mobile": "?0",
            "sec-ch-ua-platform": '"Windows"',
            "sec-fetch-dest": "document",
            "sec-fetch-mode": "navigate",
            "sec-fetch-site": "none",
            "sec-fetch-user": "?1",
            "upgrade-insecure-requests": "1",
            "Connection": "keep-alive"
        }
    }
    
    def __init__(self, log_fn=print):
        self.log = log_fn
        self.session = None
        
        # 初始化会话
        self._create_session()
    
    def _create_session(self):
        """创建会话"""
        if not CURL_CFFI_AVAILABLE:
            raise Exception("curl_cffi 不可用")
        
        fingerprint = self.SUCCESS_FINGERPRINT
        
        self.log(f"🔄 创建会话: {fingerprint['name']}")
        
        self.session = cffi_requests.Session(
            impersonate=fingerprint["impersonate"],
            timeout=30,
            verify=False
        )
        
        self.session.headers.update(fingerprint["headers"])
    
    def _add_delay(self, min_delay: float = 1.0, max_delay: float = 3.0):
        """添加延迟"""
        delay = random.uniform(min_delay, max_delay)
        time.sleep(delay)
    
    def _initialize_session(self) -> bool:
        """初始化会话"""
        try:
            # 访问首页
            self._add_delay(1.0, 2.0)
            response = self.session.get(f"{self.ACCOUNTS_URL}/", timeout=15)
            self.log(f"  首页状态: {response.status_code}")
            
            if response.status_code == 403:
                self.log("  ❌ 首页被阻止")
                return False
            
            # 访问注册页面
            self._add_delay(2.0, 4.0)
            response = self.session.get(f"{self.ACCOUNTS_URL}/sign-up", timeout=15)
            self.log(f"  注册页面状态: {response.status_code}")
            
            # 检查是否成功
            if response.status_code == 200:
                if "cloudflare" not in response.text.lower():
                    self.log("  ✅ 会话初始化成功")
                    return True
                elif "accounts.x.ai" in response.text or "sign-up" in response.text:
                    self.log("  ✅ 会话初始化成功")
                    return True
                else:
                    self.log("  ❌ 仍在Cloudflare页面")
                    return False
            else:
                self.log(f"  ❌ 注册页面失败: {response.status_code}")
                return False
                
        except Exception as e:
            self.log(f"  ❌ 会话初始化异常: {e}")
            return False
    
    def debug_grpc_protocol(self):
        """调试gRPC协议"""
        self.log("🔄 开始gRPC协议调试")
        
        # 初始化会话
        if not self._initialize_session():
            return False
        
        # 测试邮箱
        test_email = "test@example.com"
        
        # 测试多种protobuf编码方式
        encodings = [
            ("标准编码", self._encode_standard(test_email)),
            ("简化编码", self._encode_simple(test_email)),
            ("原始编码", self._encode_raw(test_email)),
            ("修复编码", self._encode_fixed(test_email)),
        ]
        
        for name, body in encodings:
            self.log(f"\n🔍 测试 {name}:")
            self.log(f"  Body: {body}")
            
            success, status_code, headers, content = self._test_grpc_request(body)
            
            self.log(f"  成功: {'✅' if success else '❌'}")
            self.log(f"  状态码: {status_code}")
            self.log(f"  gRPC状态: {headers.get('grpc-status', 'N/A')}")
            self.log(f"  gRPC消息: {headers.get('grpc-message', 'N/A')}")
            self.log(f"  响应内容: {content}")
            
            if success:
                self.log(f"  🎉 {name} 成功!")
                return True
        
        return False
    
    def _encode_standard(self, email: str) -> bytes:
        """标准protobuf编码"""
        # field 1 (email) - string type
        email_bytes = email.encode('utf-8')
        tag = (1 << 3) | 2  # field number 1, wire type 2 (string)
        return bytes([tag]) + self._varint(len(email_bytes)) + email_bytes
    
    def _encode_simple(self, email: str) -> bytes:
        """简化编码 - 直接编码"""
        return b'\n' + email.encode('utf-8')
    
    def _encode_raw(self, email: str) -> bytes:
        """原始编码 - 最简单形式"""
        return email.encode('utf-8')
    
    def _encode_fixed(self, email: str) -> bytes:
        """修复编码 - 基于之前成功的格式"""
        email_bytes = email.encode('utf-8')
        return b'\n' + bytes([len(email_bytes)]) + email_bytes
    
    def _varint(self, n: int) -> bytes:
        """变长整数编码"""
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
    
    def _grpc_frame(self, body: bytes) -> bytes:
        """gRPC帧格式"""
        return b'\x00' + struct.pack('>I', len(body)) + body
    
    def _test_grpc_request(self, body: bytes) -> Tuple[bool, int, Dict[str, str], bytes]:
        """测试gRPC请求"""
        try:
            # 构建gRPC帧
            grpc_body = self._grpc_frame(body)
            
            # 设置headers
            headers = {
                'content-type': 'application/grpc-web+proto',
                'x-grpc-web': '1',
                'x-user-agent': 'grpc-web-javascript/0.1.0',
                'grpc-timeout': '20000S',
                'Origin': 'https://accounts.x.ai',
                'Referer': 'https://accounts.x.ai/sign-up',
                'X-Client-Data': 'CIa2yQEIo7bJAQiptskBCLqKyQEIo7bJAQiptskB',
                'X-Client-Protocol': 'grpc-web',
                'Accept': '*/*',
                'Accept-Language': 'en-US,en;q=0.9',
                'Cache-Control': 'no-cache',
                'Pragma': 'no-cache',
            }
            
            self.log(f"  发送gRPC请求...")
            self.log(f"  URL: {self.ACCOUNTS_URL}/auth_mgmt.AuthManagement/CreateEmailValidationCode")
            self.log(f"  Headers: {headers}")
            self.log(f"  Body length: {len(grpc_body)}")
            
            # 发送请求
            response = self.session.post(
                f'{self.ACCOUNTS_URL}/auth_mgmt.AuthManagement/CreateEmailValidationCode',
                headers=headers,
                data=grpc_body,
                timeout=20
            )
            
            # 解析响应
            success = response.status_code == 200
            
            # 检查gRPC状态
            grpc_status = response.headers.get('grpc-status', '')
            if grpc_status == '0':
                success = True
            elif grpc_status:
                success = False
            
            return success, response.status_code, dict(response.headers), response.content
            
        except Exception as e:
            return False, 0, {}, str(e).encode()
    
    def analyze_real_request(self):
        """分析真实的浏览器请求"""
        self.log("🔄 分析真实浏览器请求...")
        
        # 这里可以添加对真实浏览器请求的分析
        # 比如使用Wireshark抓包或者浏览器开发者工具
        
        self.log("  📝 建议使用浏览器开发者工具分析gRPC请求")
        self.log("  📝 检查Network面板中的gRPC请求")
        self.log("  📝 对比protobuf编码格式")


def main():
    """主函数"""
    print("🔍 gRPC协议调试器")
    print("=" * 60)
    
    if not CURL_CFFI_AVAILABLE:
        print("❌ curl_cffi 不可用，无法运行调试")
        return
    
    try:
        debugger = GRPCProtocolDebugger(log_fn=print)
        
        # 调试gRPC协议
        success = debugger.debug_grpc_protocol()
        
        if success:
            print("\n🎉 gRPC协议调试成功!")
        else:
            print("\n❌ gRPC协议调试失败")
        
        # 分析真实请求
        debugger.analyze_real_request()
        
    except Exception as e:
        print(f"❌ 调试异常: {e}")
        import traceback
        print(f"详细错误: {traceback.format_exc()}")


if __name__ == "__main__":
    main()
