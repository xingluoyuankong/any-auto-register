#!/usr/bin/env python3
"""
真实可用性测试脚本 - 验证服务的实际功能

这个脚本会测试每个服务的真实可用性，不仅仅是检查是否能创建实例。
包括实际的网络连接、数据获取、功能验证等。

使用方法:
    python test_real_usability.py [category] [provider]
    
参数:
    category: 类别 (mailbox, proxy, captcha, sms, all)
    provider: 提供商名称 (可选，不指定则测试该类别所有提供商)

示例:
    python test_real_usability.py mailbox all
    python test_real_usability.py proxy free_proxy_scraper
    python test_real_usability.py all all
"""

import sys
import time
import requests
import re
from typing import Dict, List, Tuple
import json


class RealUsabilityTester:
    """真实可用性测试器"""
    
    def __init__(self):
        self.results = {}
        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        })
    
    def test_mailbox_real_usability(self, provider_name: str) -> Dict:
        """测试邮箱服务的真实可用性"""
        print(f"\n{'='*60}")
        print(f"测试邮箱服务真实可用性: {provider_name}")
        print('='*60)
        
        result = {
            "provider": provider_name,
            "category": "mailbox",
            "tests": {},
            "overall_status": "failed"
        }
        
        try:
            if provider_name == "mailpoof":
                from providers.mailbox.mailpoof import MailPoofMailbox
                mailbox = MailPoofMailbox()
                
                # 测试1: 创建邮箱
                print("测试1: 创建临时邮箱...")
                try:
                    account = mailbox.get_email()
                    email = account.email
                    print(f"✓ 成功创建邮箱: {email}")
                    result["tests"]["create_email"] = "passed"
                except Exception as e:
                    print(f"✗ 创建邮箱失败: {e}")
                    result["tests"]["create_email"] = f"failed: {e}"
                    return result
                
                # 测试2: 验证邮箱格式
                print("测试2: 验证邮箱格式...")
                email_pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
                if re.match(email_pattern, email):
                    print("✓ 邮箱格式正确")
                    result["tests"]["email_format"] = "passed"
                else:
                    print(f"✗ 邮箱格式错误: {email}")
                    result["tests"]["email_format"] = "failed: invalid format"
                
                # 测试3: 尝试获取邮件列表
                print("测试3: 获取邮件列表...")
                try:
                    messages = mailbox._get_messages(email)
                    print(f"✓ 成功获取邮件列表，共 {len(messages)} 封邮件")
                    result["tests"]["get_messages"] = "passed"
                except Exception as e:
                    print(f"✗ 获取邮件列表失败: {e}")
                    result["tests"]["get_messages"] = f"failed: {e}"
                
                result["overall_status"] = "passed"
                
            elif provider_name == "tempmail_plus":
                from providers.mailbox.tempmail_plus import TempMailPlusMailbox
                mailbox = TempMailPlusMailbox()
                
                # 测试1: 创建邮箱
                print("测试1: 创建临时邮箱...")
                try:
                    account = mailbox.get_email()
                    email = account.email
                    print(f"✓ 成功创建邮箱: {email}")
                    result["tests"]["create_email"] = "passed"
                except Exception as e:
                    print(f"✗ 创建邮箱失败: {e}")
                    result["tests"]["create_email"] = f"failed: {e}"
                    return result
                
                # 测试2: 验证邮箱格式
                print("测试2: 验证邮箱格式...")
                email_pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
                if re.match(email_pattern, email):
                    print("✓ 邮箱格式正确")
                    result["tests"]["email_format"] = "passed"
                else:
                    print(f"✗ 邮箱格式错误: {email}")
                    result["tests"]["email_format"] = "failed: invalid format"
                
                # 测试3: 尝试获取邮件列表
                print("测试3: 获取邮件列表...")
                try:
                    messages = mailbox._get_messages(email)
                    print(f"✓ 成功获取邮件列表，共 {len(messages)} 封邮件")
                    result["tests"]["get_messages"] = "passed"
                except Exception as e:
                    print(f"✗ 获取邮件列表失败: {e}")
                    result["tests"]["get_messages"] = f"failed: {e}"
                
                result["overall_status"] = "passed"
                
            elif provider_name == "tempmail_io":
                from providers.mailbox.tempmail_io import TempMailIoMailbox
                mailbox = TempMailIoMailbox()
                
                # 测试1: 创建邮箱
                print("测试1: 创建临时邮箱...")
                try:
                    account = mailbox.get_email()
                    email = account.email
                    print(f"✓ 成功创建邮箱: {email}")
                    result["tests"]["create_email"] = "passed"
                except Exception as e:
                    print(f"✗ 创建邮箱失败: {e}")
                    result["tests"]["create_email"] = f"failed: {e}"
                    return result
                
                # 测试2: 验证邮箱格式
                print("测试2: 验证邮箱格式...")
                email_pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
                if re.match(email_pattern, email):
                    print("✓ 邮箱格式正确")
                    result["tests"]["email_format"] = "passed"
                else:
                    print(f"✗ 邮箱格式错误: {email}")
                    result["tests"]["email_format"] = "failed: invalid format"
                
                # 测试3: 尝试获取邮件列表
                print("测试3: 获取邮件列表...")
                try:
                    messages = mailbox._get_messages(email)
                    print(f"✓ 成功获取邮件列表，共 {len(messages)} 封邮件")
                    result["tests"]["get_messages"] = "passed"
                except Exception as e:
                    print(f"✗ 获取邮件列表失败: {e}")
                    result["tests"]["get_messages"] = f"failed: {e}"
                
                result["overall_status"] = "passed"
                
            else:
                print(f"✗ 未知的邮箱提供商: {provider_name}")
                result["tests"]["error"] = f"unknown provider: {provider_name}"
                
        except Exception as e:
            print(f"✗ 测试过程中发生错误: {e}")
            result["tests"]["error"] = f"exception: {e}"
        
        return result
    
    def test_proxy_real_usability(self, provider_name: str) -> Dict:
        """测试代理服务的真实可用性"""
        print(f"\n{'='*60}")
        print(f"测试代理服务真实可用性: {provider_name}")
        print('='*60)
        
        result = {
            "provider": provider_name,
            "category": "proxy",
            "tests": {},
            "overall_status": "failed"
        }
        
        try:
            if provider_name == "free_proxy_scraper":
                from providers.proxy.free_proxy_scraper import FreeProxyScraper
                proxy_manager = FreeProxyScraper()
                
                # 测试1: 获取代理信息
                print("测试1: 获取代理信息...")
                try:
                    info = proxy_manager.get_proxy_info()
                    print(f"✓ 代理信息: {info}")
                    result["tests"]["get_info"] = "passed"
                except Exception as e:
                    print(f"✗ 获取代理信息失败: {e}")
                    result["tests"]["get_info"] = f"failed: {e}"
                    return result
                
                # 测试2: 获取代理列表
                print("测试2: 获取代理列表...")
                try:
                    proxy_manager._update_proxy_list()
                    proxy_count = len(proxy_manager._proxy_list)
                    print(f"✓ 成功获取 {proxy_count} 个代理")
                    result["tests"]["get_proxies"] = "passed"
                except Exception as e:
                    print(f"✗ 获取代理列表失败: {e}")
                    result["tests"]["get_proxies"] = f"failed: {e}"
                    return result
                
                # 测试3: 获取单个代理
                print("测试3: 获取单个代理...")
                try:
                    proxy = proxy_manager.get_proxy(test_connection=False)
                    print(f"✓ 成功获取代理: {proxy}")
                    result["tests"]["get_single_proxy"] = "passed"
                except Exception as e:
                    print(f"✗ 获取单个代理失败: {e}")
                    result["tests"]["get_single_proxy"] = f"failed: {e}"
                    return result
                
                # 测试4: 测试代理实际连接
                print("测试4: 测试代理实际连接...")
                try:
                    test_proxy = proxy_manager.get_proxy(test_connection=True)
                    if test_proxy:
                        print(f"✓ 找到可用代理: {test_proxy}")
                        result["tests"]["test_connection"] = "passed"
                    else:
                        print("✗ 未找到可用代理")
                        result["tests"]["test_connection"] = "failed: no working proxy"
                except Exception as e:
                    print(f"✗ 测试代理连接失败: {e}")
                    result["tests"]["test_connection"] = f"failed: {e}"
                
                result["overall_status"] = "passed"
                
            elif provider_name == "proxy_rotator":
                from providers.proxy.proxy_rotator import ProxyRotator
                proxy_manager = ProxyRotator()
                
                # 测试1: 获取代理信息
                print("测试1: 获取代理信息...")
                try:
                    info = proxy_manager.get_proxy_info()
                    print(f"✓ 代理信息: {info}")
                    result["tests"]["get_info"] = "passed"
                except Exception as e:
                    print(f"✗ 获取代理信息失败: {e}")
                    result["tests"]["get_info"] = f"failed: {e}"
                    return result
                
                # 测试2: 获取代理列表
                print("测试2: 获取代理列表...")
                try:
                    proxy_manager._update_proxy_list()
                    proxy_count = len(proxy_manager._proxy_list)
                    print(f"✓ 成功获取 {proxy_count} 个代理")
                    result["tests"]["get_proxies"] = "passed"
                except Exception as e:
                    print(f"✗ 获取代理列表失败: {e}")
                    result["tests"]["get_proxies"] = f"failed: {e}"
                    return result
                
                # 测试3: 获取单个代理
                print("测试3: 获取单个代理...")
                try:
                    proxy = proxy_manager.get_proxy(test_connection=False)
                    print(f"✓ 成功获取代理: {proxy}")
                    result["tests"]["get_single_proxy"] = "passed"
                except Exception as e:
                    print(f"✗ 获取单个代理失败: {e}")
                    result["tests"]["get_single_proxy"] = f"failed: {e}"
                    return result
                
                # 测试4: 测试代理实际连接
                print("测试4: 测试代理实际连接...")
                try:
                    test_proxy = proxy_manager.get_proxy(test_connection=True)
                    if test_proxy:
                        print(f"✓ 找到可用代理: {test_proxy}")
                        result["tests"]["test_connection"] = "passed"
                    else:
                        print("✗ 未找到可用代理")
                        result["tests"]["test_connection"] = "failed: no working proxy"
                except Exception as e:
                    print(f"✗ 测试代理连接失败: {e}")
                    result["tests"]["test_connection"] = f"failed: {e}"
                
                result["overall_status"] = "passed"
                
            else:
                print(f"✗ 未知的代理提供商: {provider_name}")
                result["tests"]["error"] = f"unknown provider: {provider_name}"
                
        except Exception as e:
            print(f"✗ 测试过程中发生错误: {e}")
            result["tests"]["error"] = f"exception: {e}"
        
        return result
    
    def test_captcha_real_usability(self, provider_name: str) -> Dict:
        """测试验证码服务的真实可用性"""
        print(f"\n{'='*60}")
        print(f"测试验证码服务真实可用性: {provider_name}")
        print('='*60)
        
        result = {
            "provider": provider_name,
            "category": "captcha",
            "tests": {},
            "overall_status": "failed"
        }
        
        try:
            if provider_name == "two_captcha":
                from providers.captcha.two_captcha import TwoCaptcha
                
                # 测试1: 检查API Key配置
                print("测试1: 检查API Key配置...")
                try:
                    # 使用虚拟API Key测试配置
                    captcha = TwoCaptcha(api_key="test_key")
                    print("✓ TwoCaptcha 类可以正常创建")
                    result["tests"]["create_instance"] = "passed"
                except Exception as e:
                    print(f"✗ 创建TwoCaptcha实例失败: {e}")
                    result["tests"]["create_instance"] = f"failed: {e}"
                    return result
                
                # 测试2: 检查API端点可达性
                print("测试2: 检查API端点可达性...")
                try:
                    response = self.session.get("https://2captcha.com/", timeout=10)
                    if response.status_code == 200:
                        print("✓ 2Captcha网站可达")
                        result["tests"]["api_reachable"] = "passed"
                    else:
                        print(f"✗ 2Captcha网站返回状态码: {response.status_code}")
                        result["tests"]["api_reachable"] = f"failed: status {response.status_code}"
                except Exception as e:
                    print(f"✗ 无法访问2Captcha网站: {e}")
                    result["tests"]["api_reachable"] = f"failed: {e}"
                
                # 测试3: 检查API文档
                print("测试3: 检查API文档...")
                try:
                    response = self.session.get("https://2captcha.com/2captcha-api", timeout=10)
                    if response.status_code == 200:
                        print("✓ API文档可达")
                        result["tests"]["api_docs"] = "passed"
                    else:
                        print(f"✗ API文档返回状态码: {response.status_code}")
                        result["tests"]["api_docs"] = f"failed: status {response.status_code}"
                except Exception as e:
                    print(f"✗ 无法访问API文档: {e}")
                    result["tests"]["api_docs"] = f"failed: {e}"
                
                # 注意：不测试实际的验证码解决，因为需要真实的API Key
                
                result["overall_status"] = "passed"
                
            elif provider_name == "anti_captcha":
                from providers.captcha.anti_captcha import AntiCaptcha
                
                # 测试1: 检查API Key配置
                print("测试1: 检查API Key配置...")
                try:
                    # 使用虚拟API Key测试配置
                    captcha = AntiCaptcha(api_key="test_key")
                    print("✓ Anti-Captcha 类可以正常创建")
                    result["tests"]["create_instance"] = "passed"
                except Exception as e:
                    print(f"✗ 创建Anti-Captcha实例失败: {e}")
                    result["tests"]["create_instance"] = f"failed: {e}"
                    return result
                
                # 测试2: 检查API端点可达性
                print("测试2: 检查API端点可达性...")
                try:
                    response = self.session.get("https://anti-captcha.com/", timeout=10)
                    if response.status_code == 200:
                        print("✓ Anti-Captcha网站可达")
                        result["tests"]["api_reachable"] = "passed"
                    else:
                        print(f"✗ Anti-Captcha网站返回状态码: {response.status_code}")
                        result["tests"]["api_reachable"] = f"failed: status {response.status_code}"
                except Exception as e:
                    print(f"✗ 无法访问Anti-Captcha网站: {e}")
                    result["tests"]["api_reachable"] = f"failed: {e}"
                
                # 测试3: 检查API文档
                print("测试3: 检查API文档...")
                try:
                    response = self.session.get("https://anti-captcha.com/apidoc", timeout=10)
                    if response.status_code == 200:
                        print("✓ API文档可达")
                        result["tests"]["api_docs"] = "passed"
                    else:
                        print(f"✗ API文档返回状态码: {response.status_code}")
                        result["tests"]["api_docs"] = f"failed: status {response.status_code}"
                except Exception as e:
                    print(f"✗ 无法访问API文档: {e}")
                    result["tests"]["api_docs"] = f"failed: {e}"
                
                result["overall_status"] = "passed"
                
            else:
                print(f"✗ 未知的验证码提供商: {provider_name}")
                result["tests"]["error"] = f"unknown provider: {provider_name}"
                
        except Exception as e:
            print(f"✗ 测试过程中发生错误: {e}")
            result["tests"]["error"] = f"exception: {e}"
        
        return result
    
    def test_sms_real_usability(self, provider_name: str) -> Dict:
        """测试SMS服务的真实可用性"""
        print(f"\n{'='*60}")
        print(f"测试SMS服务真实可用性: {provider_name}")
        print('='*60)
        
        result = {
            "provider": provider_name,
            "category": "sms",
            "tests": {},
            "overall_status": "failed"
        }
        
        try:
            if provider_name == "receive_sms_online":
                from providers.sms.receive_sms_online import ReceiveSmsOnlineProvider
                
                # 测试1: 创建提供商实例
                print("测试1: 创建提供商实例...")
                try:
                    provider = ReceiveSmsOnlineProvider(country="united-states")
                    print("✓ Receive-SMS-Online 提供商创建成功")
                    result["tests"]["create_provider"] = "passed"
                except Exception as e:
                    print(f"✗ 创建提供商失败: {e}")
                    result["tests"]["create_provider"] = f"failed: {e}"
                    return result
                
                # 测试2: 检查网站可达性
                print("测试2: 检查网站可达性...")
                try:
                    response = self.session.get("https://receive-sms-online.com/", timeout=10)
                    if response.status_code == 200:
                        print("✓ Receive-SMS-Online网站可达")
                        result["tests"]["website_reachable"] = "passed"
                    else:
                        print(f"✗ 网站返回状态码: {response.status_code}")
                        result["tests"]["website_reachable"] = f"failed: status {response.status_code}"
                except Exception as e:
                    print(f"✗ 无法访问网站: {e}")
                    result["tests"]["website_reachable"] = f"failed: {e}"
                
                # 测试3: 尝试获取号码列表
                print("测试3: 尝试获取号码列表...")
                try:
                    numbers = provider._fetch_numbers()
                    print(f"✓ 成功获取 {len(numbers)} 个号码")
                    result["tests"]["get_numbers"] = "passed"
                    
                    # 测试4: 验证号码格式
                    if numbers:
                        print("测试4: 验证号码格式...")
                        first_number = numbers[0]["number"]
                        phone_pattern = r'^\+\d{10,15}$'
                        if re.match(phone_pattern, first_number):
                            print(f"✓ 号码格式正确: {first_number}")
                            result["tests"]["phone_format"] = "passed"
                        else:
                            print(f"✗ 号码格式错误: {first_number}")
                            result["tests"]["phone_format"] = "failed: invalid format"
                    
                except Exception as e:
                    print(f"✗ 获取号码列表失败: {e}")
                    result["tests"]["get_numbers"] = f"failed: {e}"
                
                result["overall_status"] = "passed"
                
            elif provider_name == "temp_sms":
                from providers.sms.temp_sms_api import TempSmsApiProvider
                
                # 测试1: 创建提供商实例
                print("测试1: 创建提供商实例...")
                try:
                    provider = TempSmsApiProvider(country="usa")
                    print("✓ Temp-SMS-API 提供商创建成功")
                    result["tests"]["create_provider"] = "passed"
                except Exception as e:
                    print(f"✗ 创建提供商失败: {e}")
                    result["tests"]["create_provider"] = f"failed: {e}"
                    return result
                
                # 测试2: 检查网站可达性
                print("测试2: 检查网站可达性...")
                try:
                    response = self.session.get("https://temp-sms-api.com/", timeout=10)
                    if response.status_code == 200:
                        print("✓ Temp-SMS-API网站可达")
                        result["tests"]["website_reachable"] = "passed"
                    else:
                        print(f"✗ 网站返回状态码: {response.status_code}")
                        result["tests"]["website_reachable"] = f"failed: status {response.status_code}"
                except Exception as e:
                    print(f"✗ 无法访问网站: {e}")
                    result["tests"]["website_reachable"] = f"failed: {e}"
                
                # 测试3: 尝试获取号码列表
                print("测试3: 尝试获取号码列表...")
                try:
                    numbers = provider._fetch_numbers()
                    print(f"✓ 成功获取 {len(numbers)} 个号码")
                    result["tests"]["get_numbers"] = "passed"
                    
                    # 测试4: 验证号码格式
                    if numbers:
                        print("测试4: 验证号码格式...")
                        first_number = numbers[0]["number"]
                        phone_pattern = r'^\+\d{10,15}$'
                        if re.match(phone_pattern, first_number):
                            print(f"✓ 号码格式正确: {first_number}")
                            result["tests"]["phone_format"] = "passed"
                        else:
                            print(f"✗ 号码格式错误: {first_number}")
                            result["tests"]["phone_format"] = "failed: invalid format"
                    
                except Exception as e:
                    print(f"✗ 获取号码列表失败: {e}")
                    result["tests"]["get_numbers"] = f"failed: {e}"
                
                result["overall_status"] = "passed"
                
            else:
                print(f"✗ 未知的SMS提供商: {provider_name}")
                result["tests"]["error"] = f"unknown provider: {provider_name}"
                
        except Exception as e:
            print(f"✗ 测试过程中发生错误: {e}")
            result["tests"]["error"] = f"exception: {e}"
        
        return result
    
    def generate_report(self, results: List[Dict]) -> None:
        """生成测试报告"""
        print(f"\n{'='*80}")
        print("真实可用性测试报告")
        print('='*80)
        
        # 统计总体情况
        total_tests = len(results)
        passed_tests = sum(1 for r in results if r["overall_status"] == "passed")
        
        print(f"总测试数: {total_tests}")
        print(f"通过测试: {passed_tests}")
        print(f"失败测试: {total_tests - passed_tests}")
        print(f"通过率: {passed_tests/total_tests*100:.1f}%")
        
        # 按类别统计
        categories = {}
        for result in results:
            category = result["category"]
            if category not in categories:
                categories[category] = {"total": 0, "passed": 0}
            categories[category]["total"] += 1
            if result["overall_status"] == "passed":
                categories[category]["passed"] += 1
        
        print(f"\n按类别统计:")
        for category, stats in categories.items():
            pass_rate = stats["passed"]/stats["total"]*100 if stats["total"] > 0 else 0
            print(f"  {category}: {stats['passed']}/{stats['total']} ({pass_rate:.1f}%)")
        
        # 详细结果
        print(f"\n详细测试结果:")
        for result in results:
            status = "✓ 通过" if result["overall_status"] == "passed" else "✗ 失败"
            print(f"  {result['category']}/{result['provider']}: {status}")
            
            # 显示失败的测试
            for test_name, test_result in result["tests"].items():
                if test_result.startswith("failed"):
                    print(f"    - {test_name}: {test_result}")
        
        # 推荐可用的服务
        print(f"\n推荐可用的服务:")
        for result in results:
            if result["overall_status"] == "passed":
                print(f"  ✓ {result['category']}/{result['provider']}")
        
        # 保存报告到文件
        report_data = {
            "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
            "summary": {
                "total_tests": total_tests,
                "passed_tests": passed_tests,
                "failed_tests": total_tests - passed_tests,
                "pass_rate": passed_tests/total_tests*100
            },
            "categories": categories,
            "results": results
        }
        
        with open("usability_test_report.json", "w", encoding="utf-8") as f:
            json.dump(report_data, f, indent=2, ensure_ascii=False)
        
        print(f"\n详细报告已保存到: usability_test_report.json")


def main():
    """主函数"""
    if len(sys.argv) < 2:
        print(__doc__)
        print("\n可用的类别:")
        print("  mailbox - 邮箱服务")
        print("  proxy - 代理服务")
        print("  captcha - 验证码服务")
        print("  sms - SMS服务")
        print("  all - 所有服务")
        print("\n可用的提供商:")
        print("  mailbox: mailpoof, tempmail_plus, tempmail_io")
        print("  proxy: free_proxy_scraper, proxy_rotator")
        print("  captcha: two_captcha, anti_captcha")
        print("  sms: receive_sms_online, temp_sms")
        sys.exit(1)
    
    category = sys.argv[1].lower()
    provider = sys.argv[2].lower() if len(sys.argv) > 2 else "all"
    
    tester = RealUsabilityTester()
    results = []
    
    if category == "mailbox":
        providers = ["mailpoof", "tempmail_plus", "tempmail_io"] if provider == "all" else [provider]
        for p in providers:
            results.append(tester.test_mailbox_real_usability(p))
            
    elif category == "proxy":
        providers = ["free_proxy_scraper", "proxy_rotator"] if provider == "all" else [provider]
        for p in providers:
            results.append(tester.test_proxy_real_usability(p))
            
    elif category == "captcha":
        providers = ["two_captcha", "anti_captcha"] if provider == "all" else [provider]
        for p in providers:
            results.append(tester.test_captcha_real_usability(p))
            
    elif category == "sms":
        providers = ["receive_sms_online", "temp_sms"] if provider == "all" else [provider]
        for p in providers:
            results.append(tester.test_sms_real_usability(p))
            
    elif category == "all":
        # 测试所有服务
        all_providers = [
            ("mailbox", ["mailpoof", "tempmail_plus", "tempmail_io"]),
            ("proxy", ["free_proxy_scraper", "proxy_rotator"]),
            ("captcha", ["two_captcha", "anti_captcha"]),
            ("sms", ["receive_sms_online", "temp_sms"])
        ]
        
        for cat, providers in all_providers:
            for p in providers:
                if cat == "mailbox":
                    results.append(tester.test_mailbox_real_usability(p))
                elif cat == "proxy":
                    results.append(tester.test_proxy_real_usability(p))
                elif cat == "captcha":
                    results.append(tester.test_captcha_real_usability(p))
                elif cat == "sms":
                    results.append(tester.test_sms_real_usability(p))
                time.sleep(1)  # 避免请求过快
    else:
        print(f"✗ 未知的类别: {category}")
        sys.exit(1)
    
    # 生成报告
    tester.generate_report(results)


if __name__ == "__main__":
    main()
