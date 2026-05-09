#!/usr/bin/env python3
"""
Cursor 登录问题诊断和修复工具
解决登录卡住的各种问题
"""
import os
import time
import subprocess
from typing import List, Dict

class CursorLoginTroubleshooter:
    def __init__(self):
        self.issues = []
        self.solutions = []
    
    def check_network_connectivity(self) -> bool:
        """检查网络连接"""
        print("🔍 检查网络连接...")
        try:
            import requests
            # 测试 Cursor 服务器连接
            response = requests.get("https://cursor.com", timeout=10)
            if response.status_code == 200:
                print("✅ Cursor.com 可访问")
                return True
            else:
                print(f"❌ Cursor.com 响应异常: {response.status_code}")
                self.issues.append("Cursor.com 服务器响应异常")
                return False
        except Exception as e:
            print(f"❌ 网络连接失败: {e}")
            self.issues.append("网络连接问题")
            return False
    
    def check_dns_resolution(self) -> bool:
        """检查 DNS 解析"""
        print("🔍 检查 DNS 解析...")
        try:
            import socket
            ip = socket.gethostbyname("cursor.com")
            print(f"✅ cursor.com 解析到: {ip}")
            return True
        except Exception as e:
            print(f"❌ DNS 解析失败: {e}")
            self.issues.append("DNS 解析问题")
            return False
    
    def clear_browser_cache(self) -> bool:
        """清理浏览器缓存"""
        print("🧹 清理浏览器缓存...")
        try:
            # 清理 Chrome 缓存
            chrome_paths = [
                os.path.expandvars(r"%LOCALAPPDATA%\Google\Chrome\User Data\Default\Cache"),
                os.path.expandvars(r"%LOCALAPPDATA%\Google\Chrome\User Data\Default\Code Cache"),
            ]
            
            for path in chrome_paths:
                if os.path.exists(path):
                    subprocess.run(['rmdir', '/s', '/q', path], shell=True, check=False)
                    print(f"✅ 已清理: {path}")
            
            # 清理 Edge 缓存
            edge_paths = [
                os.path.expandvars(r"%LOCALAPPDATA%\Microsoft\Edge\User Data\Default\Cache"),
            ]
            
            for path in edge_paths:
                if os.path.exists(path):
                    subprocess.run(['rmdir', '/s', '/q', path], shell=True, check=False)
                    print(f"✅ 已清理: {path}")
            
            return True
        except Exception as e:
            print(f"❌ 清理缓存失败: {e}")
            return False
    
    def check_firewall_antivirus(self) -> List[str]:
        """检查防火墙和杀毒软件"""
        print("🔍 检查防火墙和杀毒软件...")
        issues = []
        
        # 检查 Windows 防火墙
        try:
            result = subprocess.run(['netsh', 'advfirewall', 'show', 'allprofiles'], 
                                  capture_output=True, text=True)
            if "State                                 ON" in result.stdout:
                print("⚠️ Windows 防火墙已启用")
                issues.append("Windows 防火墙可能阻止连接")
        except:
            pass
        
        # 检查常见杀毒软件
        av_processes = ["msmpeng.exe", "avastui.exe", "avgui.exe", "bdagent.exe"]
        for proc in av_processes:
            try:
                result = subprocess.run(['tasklist', '/FI', f'IMAGENAME eq {proc}'], 
                                      capture_output=True, text=True)
                if proc in result.stdout:
                    print(f"⚠️ 检测到杀毒软件: {proc}")
                    issues.append(f"杀毒软件 {proc} 可能阻止连接")
            except:
                pass
        
        return issues
    
    def flush_dns(self) -> bool:
        """刷新 DNS"""
        print("🔄 刷新 DNS...")
        try:
            subprocess.run(['ipconfig', '/flushdns'], capture_output=True, check=True)
            print("✅ DNS 已刷新")
            return True
        except Exception as e:
            print(f"❌ DNS 刷新失败: {e}")
            return False
    
    def check_hosts_file(self) -> bool:
        """检查 hosts 文件"""
        print("🔍 检查 hosts 文件...")
        try:
            hosts_path = r"C:\Windows\System32\drivers\etc\hosts"
            with open(hosts_path, 'r') as f:
                content = f.read()
                if "cursor.com" in content:
                    print("⚠️ hosts 文件中有 cursor.com 相关配置")
                    self.issues.append("hosts 文件配置可能影响访问")
                    return False
                else:
                    print("✅ hosts 文件正常")
                    return True
        except Exception as e:
            print(f"❌ 检查 hosts 文件失败: {e}")
            return False
    
    def suggest_alternative_browsers(self) -> List[str]:
        """建议替代浏览器"""
        browsers = []
        
        # 检查已安装的浏览器
        browser_paths = {
            "Chrome": os.path.expandvars(r"%PROGRAMFILES%\Google\Chrome\Application\chrome.exe"),
            "Firefox": os.path.expandvars(r"%PROGRAMFILES%\Mozilla Firefox\firefox.exe"),
            "Edge": os.path.expandvars(r"%PROGRAMFILES(x86)%\Microsoft\Edge\Application\msedge.exe"),
            "Opera": os.path.expandvars(r"%PROGRAMFILES%\Opera\launcher.exe"),
        }
        
        for name, path in browser_paths.items():
            if os.path.exists(path):
                browsers.append(name)
        
        print(f"🌐 已安装的浏览器: {', '.join(browsers)}")
        return browsers
    
    def generate_solutions(self) -> List[str]:
        """生成解决方案"""
        solutions = []
        
        if "网络连接问题" in self.issues:
            solutions.append("1. 检查网络连接，尝试重启路由器")
            solutions.append("2. 使用 VPN 或代理")
        
        if "DNS 解析问题" in self.issues:
            solutions.append("3. 更换 DNS 服务器（如 8.8.8.8 或 1.1.1.1）")
            solutions.append("4. 刷新 DNS: ipconfig /flushdns")
        
        if "Windows 防火墙可能阻止连接" in self.issues:
            solutions.append("5. 临时关闭防火墙测试")
            solutions.append("6. 在防火墙中添加 cursor.com 白名单")
        
        if any("杀毒软件" in issue for issue in self.issues):
            solutions.append("7. 临时禁用杀毒软件测试")
            solutions.append("8. 在杀毒软件中添加 cursor.com 信任")
        
        solutions.append("9. 尝试使用无痕/隐私模式登录")
        solutions.append("10. 尝试使用其他浏览器（Firefox、Edge）")
        solutions.append("11. 清理浏览器缓存和 Cookie")
        solutions.append("12. 检查系统时间是否正确")
        solutions.append("13. 尝试在不同时间段登录")
        solutions.append("14. 联系 Cursor 官方支持")
        
        return solutions
    
    def run_diagnosis(self) -> Dict[str, any]:
        """运行完整诊断"""
        print("=" * 60)
        print("Cursor 登录问题诊断工具")
        print("=" * 60)
        
        # 网络检查
        network_ok = self.check_network_connectivity()
        dns_ok = self.check_dns_resolution()
        hosts_ok = self.check_hosts_file()
        
        # 系统检查
        firewall_issues = self.check_firewall_antivirus()
        self.issues.extend(firewall_issues)
        
        # 浏览器检查
        browsers = self.suggest_alternative_browsers()
        
        # 生成解决方案
        solutions = self.generate_solutions()
        
        print("\n" + "=" * 60)
        print("诊断结果:")
        print("=" * 60)
        
        if self.issues:
            print(f"发现 {len(self.issues)} 个问题:")
            for i, issue in enumerate(self.issues, 1):
                print(f"  {i}. {issue}")
        else:
            print("✅ 未发现明显问题")
        
        print(f"\n建议尝试的解决方案:")
        for solution in solutions:
            print(f"  {solution}")
        
        return {
            "issues": self.issues,
            "solutions": solutions,
            "network_ok": network_ok,
            "dns_ok": dns_ok,
            "hosts_ok": hosts_ok,
            "browsers": browsers
        }

def main():
    troubleshooter = CursorLoginTroubleshooter()
    result = troubleshooter.run_diagnosis()
    
    print("\n" + "=" * 60)
    print("快速修复建议:")
    print("=" * 60)
    
    # 给出最可能的解决方案
    if not result["network_ok"]:
        print("🔧 首要任务：修复网络连接")
        print("   - 尝试访问其他网站确认网络正常")
        print("   - 重启路由器或更换网络")
    
    if not result["dns_ok"]:
        print("🔧 首要任务：修复 DNS 问题")
        print("   - 运行: ipconfig /flushdns")
        print("   - 更换 DNS 为 8.8.8.8")
    
    if result["issues"]:
        print("🔧 首要任务：清理缓存和 Cookie")
        print("   - 使用 Ctrl+Shift+Delete 清理浏览器数据")
        print("   - 尝试无痕模式登录")
    
    print("🔧 如果以上都无效，尝试:")
    print("   - 使用 Firefox 或 Edge 浏览器")
    print("   - 在不同时间段尝试登录")
    print("   - 联系 Cursor 官方支持")

if __name__ == "__main__":
    main()
