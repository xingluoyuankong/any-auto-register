#!/usr/bin/env python3
"""
详细调试版本
深入分析gRPC响应，找出失败原因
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


class DetailedGrokDebugger:
    """详细Grok调试器"""
    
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
    
    def _pb_string(self, field: int, value: str) -> bytes:
        """标准protobuf字符串编码"""
        encoded = value.encode('utf-8')
        tag = (field << 3) | 2
        return self._varint(tag) + self._varint(len(encoded)) + encoded
    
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
    
    def debug_grpc_request(self, email: str):
        """详细调试gRPC请求"""
        self.log(f"🔍 详细调试gRPC请求: {email}")
        
        # 构建protobuf
        body = self._pb_string(1, email)
        self.log(f"  Protobuf body: {body}")
        self.log(f"  Body hex: {body.hex()}")
        
        # 构建gRPC帧
        grpc_body = self._grpc_frame(body)
        self.log(f"  gRPC frame: {grpc_body}")
        self.log(f"  Frame hex: {grpc_body.hex()}")
        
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
        
        self.log(f"  Headers: {headers}")
        
        try:
            self._add_delay(2.0, 4.0)
            
            # 发送请求
            response = self.session.post(
                f'{self.ACCOUNTS_URL}/auth_mgmt.AuthManagement/CreateEmailValidationCode',
                headers=headers,
                data=grpc_body,
                timeout=20
            )
            
            # 详细分析响应
            self.log(f"  响应状态: {response.status_code}")
            self.log(f"  响应头: {dict(response.headers)}")
            self.log(f"  响应内容: {response.content}")
            self.log(f"  响应内容hex: {response.content.hex()}")
            
            # 解析gRPC状态
            grpc_status = response.headers.get('grpc-status', '')
            grpc_message = response.headers.get('grpc-message', '')
            
            self.log(f"  gRPC-status: {grpc_status}")
            self.log(f"  gRPC-message: {grpc_message}")
            
            if grpc_message:
                import urllib.parse
                decoded_message = urllib.parse.unquote(grpc_message)
                self.log(f"  解码消息: {decoded_message}")
            
            # 分析响应内容
            if response.content:
                self.log(f"  响应长度: {len(response.content)}")
                
                # 尝试解析gRPC响应
                if len(response.content) >= 5:
                    # gRPC响应格式: [flag][length][message]
                    flag = response.content[0]
                    length = struct.unpack('>I', response.content[1:5])[0]
                    message = response.content[5:5+length]
                    
                    self.log(f"  gRPC flag: {flag}")
                    self.log(f"  gRPC length: {length}")
                    self.log(f"  gRPC message: {message}")
                    self.log(f"  gRPC message hex: {message.hex()}")
                    
                    # 尝试解析protobuf消息
                    if message:
                        try:
                            self._parse_protobuf_message(message)
                        except Exception as e:
                            self.log(f"  Protobuf解析异常: {e}")
            
            # 判断成功
            success = response.status_code == 200 and grpc_status == '0'
            self.log(f"  请求成功: {'✅' if success else '❌'}")
            
            return success
            
        except Exception as e:
            self.log(f"  ❌ gRPC请求异常: {e}")
            import traceback
            self.log(f"  详细异常: {traceback.format_exc()}")
            return False
    
    def _parse_protobuf_message(self, message: bytes):
        """解析protobuf消息"""
        self.log(f"    解析protobuf消息:")
        
        pos = 0
        while pos < len(message):
            if pos >= len(message):
                break
                
            # 读取tag
            tag_byte = message[pos]
            pos += 1
            
            # 解析field number和wire type
            field_number = tag_byte >> 3
            wire_type = tag_byte & 0x07
            
            self.log(f"    Field {field_number}, Wire Type {wire_type}")
            
            if wire_type == 0:  # varint
                value = 0
                shift = 0
                while pos < len(message):
                    byte = message[pos]
                    pos += 1
                    value |= (byte & 0x7F) << shift
                    if not (byte & 0x80):
                        break
                    shift += 7
                self.log(f"      Varint value: {value}")
                
            elif wire_type == 2:  # length-delimited
                if pos >= len(message):
                    break
                    
                # 读取长度
                length = 0
                shift = 0
                while pos < len(message):
                    byte = message[pos]
                    pos += 1
                    length |= (byte & 0x7F) << shift
                    if not (byte & 0x80):
                        break
                    shift += 7
                
                # 读取数据
                if pos + length > len(message):
                    break
                    
                data = message[pos:pos+length]
                pos += length
                
                try:
                    # 尝试解码为字符串
                    string_value = data.decode('utf-8')
                    self.log(f"      String value: {string_value}")
                except:
                    self.log(f"      Binary data: {data.hex()}")
            
            else:
                self.log(f"      Unknown wire type: {wire_type}")
                break
    
    def run_detailed_debug(self):
        """运行详细调试"""
        self.log("🎯 开始详细调试")
        
        # 初始化会话
        if not self._initialize_session():
            return False
        
        # 测试多个邮箱
        test_emails = [
            "test@example.com",
            "user@gmail.com", 
            "demo@outlook.com",
            "sample@yahoo.com",
            "admin@126.com"
        ]
        
        for email in test_emails:
            self.log(f"\n{'='*50}")
            success = self.debug_grpc_request(email)
            if success:
                self.log(f"🎉 {email} 调试成功!")
                return True
            else:
                self.log(f"❌ {email} 调试失败")
        
        return False


def main():
    """主函数"""
    print("🔍 详细Grok调试器")
    print("=" * 60)
    
    if not CURL_CFFI_AVAILABLE:
        print("❌ curl_cffi 不可用，无法运行调试")
        return
    
    try:
        debugger = DetailedGrokDebugger(log_fn=print)
        
        # 运行详细调试
        success = debugger.run_detailed_debug()
        
        if success:
            print("\n🎉 详细调试成功!")
        else:
            print("\n❌ 详细调试失败")
        
    except Exception as e:
        print(f"❌ 调试异常: {e}")
        import traceback
        print(f"详细错误: {traceback.format_exc()}")


if __name__ == "__main__":
    main()
