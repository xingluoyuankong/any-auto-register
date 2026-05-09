#!/usr/bin/env python3
"""直接测试 TCP 连接"""
import socket
import sys

PROXY_IP = "165.154.125.202"
PROXY_PORT = 1000

print(f"测试直接 TCP 连接到 {PROXY_IP}:{PROXY_PORT}")
print("=" * 60)

# 方法 1: 标准 socket
try:
    print("\n方法 1: 标准 socket")
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.settimeout(10)
    print(f"  尝试连接...")
    result = sock.connect_ex((PROXY_IP, PROXY_PORT))
    print(f"  connect_ex 返回: {result}")
    if result == 0:
        print(f"  ✅ TCP 连接成功!")
        sock.close()
    else:
        import errno
        print(f"  ❌ 失败，错误: {errno.errorcode.get(result, 'Unknown')} ({result})")
except Exception as e:
    print(f"  ❌ 异常: {e}")

# 方法 2: 检查本机所有 IP 绑定
try:
    print("\n方法 2: 测试绑定到特定 IP")
    import requests
    # 获取本机 IP
    hostname = socket.gethostname()
    ips = socket.getaddrinfo(hostname, None, socket.AF_INET)
    local_ips = list(set([ip[4][0] for ip in ips]))
    print(f"  本机 IP: {local_ips}")
    
    for local_ip in local_ips:
        try:
            print(f"\n  尝试从 {local_ip} 发起连接...")
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            sock.bind((local_ip, 0))  # 绑定到特定本地 IP
            sock.settimeout(5)
            result = sock.connect_ex((PROXY_IP, PROXY_PORT))
            if result == 0:
                print(f"    ✅ 从 {local_ip} 连接成功!")
                sock.close()
                break
            else:
                print(f"    ❌ 从 {local_ip} 失败: {result}")
        except Exception as e:
            print(f"    ❌ 从 {local_ip} 异常: {e}")
except Exception as e:
    print(f"  方法 2 失败: {e}")

# 方法 3: 对比测试其他端口
try:
    print("\n方法 3: 对比测试其他知名端口")
    test_targets = [
        ("httpbin.org", 443),
        ("google.com", 443),
        ("baidu.com", 80),
    ]
    for host, port in test_targets:
        try:
            ip = socket.gethostbyname(host)
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.settimeout(5)
            result = sock.connect_ex((ip, port))
            status = "✅" if result == 0 else "❌"
            print(f"  {status} {host}:{port} ({ip}) -> {result}")
        except Exception as e:
            print(f"  ❌ {host}:{port} 异常: {e}")
except Exception as e:
    print(f"  方法 3 失败: {e}")

print("\n" + "=" * 60)
