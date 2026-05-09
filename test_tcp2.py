#!/usr/bin/env python3
"""测试 TCP 连接 - 修复阻塞模式"""
import socket
import select
import time

PROXY_IP = "165.154.125.202"
PROXY_PORT = 1000

print(f"测试 TCP 连接到 {PROXY_IP}:{PROXY_PORT}")
print("=" * 60)

# 修复方法: 使用 select 等待连接完成
def test_connect_blocking():
    try:
        print("\n使用阻塞 socket + select 等待...")
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.setblocking(True)  # 确保是阻塞模式
        sock.settimeout(15)     # 设置超时
        
        print(f"  连接中...")
        sock.connect((PROXY_IP, PROXY_PORT))
        print(f"  ✅ TCP 连接成功!")
        sock.close()
        return True
    except socket.timeout:
        print(f"  ❌ 连接超时")
        return False
    except Exception as e:
        print(f"  ❌ 异常: {e}")
        return False

# 方法 2: 使用非阻塞 + select
def test_connect_nonblock():
    try:
        print("\n使用非阻塞 socket + select...")
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.setblocking(False)
        
        print(f"  开始非阻塞连接...")
        err = sock.connect_ex((PROXY_IP, PROXY_PORT))
        
        if err == 0:
            print(f"  ✅ 立即连接成功!")
            return True
        elif err == 10035:  # WSAEWOULDBLOCK
            print(f"  连接进行中 (10035)，等待 select...")
            # 等待可写（连接完成）
            _, writable, _ = select.select([], [sock], [], 15)
            if writable:
                # 检查实际连接状态
                err = sock.getsockopt(socket.SOL_SOCKET, socket.SO_ERROR)
                if err == 0:
                    print(f"  ✅ select 后连接成功!")
                    return True
                else:
                    print(f"  ❌ select 后连接失败: {err}")
                    return False
            else:
                print(f"  ❌ select 超时")
                return False
        else:
            print(f"  ❌ connect_ex 返回错误: {err}")
            return False
    except Exception as e:
        print(f"  ❌ 异常: {e}")
        return False
    finally:
        try:
            sock.close()
        except:
            pass

# 方法 3: 对比其他端口
def test_other_ports():
    print("\n对比测试其他代理端口...")
    targets = [
        ("gate-jp.kookeey.info", 1000),
        ("gate.kookeey.info", 1000),
        ("127.0.0.1", 7897),
    ]
    
    for host, port in targets:
        try:
            print(f"\n  测试 {host}:{port}...")
            ip = socket.gethostbyname(host) if not host.replace('.', '').isdigit() else host
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.settimeout(10)
            start = time.time()
            sock.connect((ip, port))
            elapsed = time.time() - start
            print(f"    ✅ 连接成功! ({elapsed:.2f}s)")
            sock.close()
        except socket.timeout:
            print(f"    ❌ 超时")
        except Exception as e:
            print(f"    ❌ 失败: {e}")

# 方法 4: 检查系统是否全局拦截
def check_system_wide_blocking():
    print("\n检查是否全局拦截特定端口...")
    # 测试 1000 端口是否被特殊处理
    test_ports = [80, 443, 1000, 1080, 8080, 3128]
    
    for port in test_ports:
        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.settimeout(5)
            result = sock.connect_ex((PROXY_IP, port))
            status = "✅" if result == 0 else "❌"
            print(f"  {status} 端口 {port}: {result}")
        except Exception as e:
            print(f"  ❌ 端口 {port} 异常: {e}")

if __name__ == "__main__":
    test_connect_blocking()
    test_connect_nonblock()
    test_other_ports()
    check_system_wide_blocking()
    
    print("\n" + "=" * 60)
    print("结论:")
    print("如果所有方法都失败，可能是:")
    print("  1. 防火墙/杀毒软件拦截了 Python 进程")
    print("  2. 网络策略限制了对该端口的访问")
    print("  3. 该 IP:端口 实际上不可达")
    print("=" * 60)
