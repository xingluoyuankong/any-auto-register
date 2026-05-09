#!/usr/bin/env python3
"""深度网络诊断"""
import socket
import ssl
import sys

PROXY_IP = "165.154.125.202"
PROXY_PORT = 1000

print("=" * 60)
print("网络诊断测试")
print("=" * 60)

# 测试 1: 原始 TCP 连接
print("\n1. 测试原始 TCP 连接到代理...")
try:
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.settimeout(10)
    result = sock.connect_ex((PROXY_IP, PROXY_PORT))
    if result == 0:
        print(f"   ✅ TCP 连接成功!")
        sock.close()
    else:
        print(f"   ❌ TCP 连接失败，错误码: {result}")
        print(f"   错误含义: {socket.errorcode.get(result, 'Unknown')}")
except Exception as e:
    print(f"   ❌ 异常: {e}")

# 测试 2: 使用不同源地址
print("\n2. 检查本地网络接口...")
try:
    hostname = socket.gethostname()
    print(f"   主机名: {hostname}")
    
    # 获取所有 IP
    ips = socket.getaddrinfo(hostname, None, socket.AF_INET)
    for ip in ips:
        print(f"   本机 IP: {ip[4][0]}")
except Exception as e:
    print(f"   获取 IP 失败: {e}")

# 测试 3: 对比 127.0.0.1:7897 是否可连
print("\n3. 测试本地代理连通性 (对比)...")
try:
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.settimeout(5)
    result = sock.connect_ex(("127.0.0.1", 7897))
    if result == 0:
        print(f"   ✅ 127.0.0.1:7897 可连接")
    else:
        print(f"   ⚠️ 127.0.0.1:7897 也无法连接 (可能没开)")
    sock.close()
except Exception as e:
    print(f"   测试失败: {e}")

# 测试 4: 检测安全软件
print("\n4. 检测可能的安全软件...")
import os
import subprocess

try:
    # 检查常见安全软件进程
    result = subprocess.run(['tasklist'], capture_output=True, text=True)
    security_software = [
        '360', '360Safe', '360Tray',
        'HipsMain', 'HipsTray',  # 火绒
        'avp', 'avpui',  # 卡巴斯基
        'MsMpEng', 'MpCmdRun',  # Windows Defender
        'QQPCRTP',  # 腾讯电脑管家
    ]
    found = []
    for software in security_software:
        if software.lower() in result.stdout.lower():
            found.append(software)
    
    if found:
        print(f"   ⚠️ 发现安全软件进程: {', '.join(found)}")
        print(f"   这些软件可能拦截了 Python 的网络连接!")
    else:
        print(f"   未发现常见安全软件进程")
except Exception as e:
    print(f"   无法检测: {e}")

# 测试 5: Python 版本信息
print("\n5. Python 环境信息...")
print(f"   Python 版本: {sys.version}")
print(f"   可执行文件: {sys.executable}")
print(f"   平台: {sys.platform}")

print("\n" + "=" * 60)
print("诊断建议:")
print("=" * 60)
print("如果 TCP 测试失败，说明底层网络被拦截:")
print("  1. 检查 360/火绒/腾讯管家等安全软件")
print("  2. 尝试完全退出这些软件后测试")
print("  3. 或在安全软件中添加 Python 为信任程序")
print("=" * 60)
