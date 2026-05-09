#!/usr/bin/env python3
"""测试裸 TCP 连接"""
import socket
import ssl
import time

PROXY_IP = "165.154.125.202"
PROXY_PORT = 1000

def test_tcp():
    print("测试裸 TCP 连接...")
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.settimeout(10)
    try:
        sock.connect((PROXY_IP, PROXY_PORT))
        print("✅ TCP 连接成功!")
        
        # 尝试发送 HTTP CONNECT
        connect_req = f"CONNECT httpbin.org:443 HTTP/1.1\r\nHost: httpbin.org:443\r\n\r\n"
        sock.send(connect_req.encode())
        
        response = sock.recv(1024)
        print(f"响应: {response}")
        
        return True
    except Exception as e:
        print(f"❌ 失败: {e}")
        return False
    finally:
        sock.close()

def test_socks5():
    print("\n测试 SOCKS5 协议...")
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.settimeout(10)
    try:
        sock.connect((PROXY_IP, PROXY_PORT))
        
        # SOCKS5 握手
        sock.send(b'\x05\x01\x00')  # ver 5, 1 auth method, no auth
        resp = sock.recv(2)
        print(f"SOCKS5 握手响应: {resp.hex()}")
        
        if resp[0] == 0x05:
            print("✅ SOCKS5 握手成功")
        
        return True
    except Exception as e:
        print(f"❌ SOCKS5 失败: {e}")
        return False
    finally:
        sock.close()

if __name__ == "__main__":
    test_tcp()
    test_socks5()
