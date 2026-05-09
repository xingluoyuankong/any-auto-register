#!/usr/bin/env python3
"""
精准诊断Cloudflare阻拦问题的根本原因
直接测试不同的绕过方法，找到真正有效的方案
"""
import os
import sys
import time
import json
import requests
from typing import Dict, Any, List

# 添加项目路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# 导入必要的库
LIBRARIES = {
    "requests": requests,
    "curl_cffi": None,
    "cloudscraper": None,
    "botasaurus": None
}

# 测试导入
try:
    from curl_cffi import requests as cffi_requests
    LIBRARIES["curl_cffi"] = cffi_requests
except ImportError:
    pass

try:
    import cloudscraper
    LIBRARIES["cloudscraper"] = cloudscraper
except ImportError:
    pass

try:
    from botasaurus.request import request
    LIBRARIES["botasaurus"] = request
except ImportError:
    pass


class CloudflareDiagnoser:
    """Cloudflare诊断器"""
    
    ACCOUNTS_URL = "https://accounts.x.ai"
    
    def __init__(self, log_fn=print):
        self.log = log_fn
        self.results = {}
    
    def diagnose_all(self) -> Dict[str, Any]:
        """诊断所有方法"""
        self.log("🔍 开始精准诊断Cloudflare阻拦问题...")
        
        # 测试基础requests
        self.test_basic_requests()
        
        # 测试curl_cffi
        self.test_curl_cffi()
        
        # 测试cloudscraper
        self.test_cloudscraper()
        
        # 测试botasaurus
        self.test_botasaurus()
        
        # 分析结果
        self.analyze_results()
        
        return self.results
    
    def test_basic_requests(self):
        """测试基础requests"""
        self.log("\n📡 测试基础requests...")
        
        try:
            session = requests.Session()
            session.headers.update({
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/136.0.0.0 Safari/537.36'
            })
            
            response = session.get(f"{self.ACCOUNTS_URL}/", timeout=10)
            
            result = {
                "status_code": response.status_code,
                "content_length": len(response.content),
                "has_cloudflare": "cloudflare" in response.text.lower(),
                "headers": dict(response.headers)
            }
            
            self.results["basic_requests"] = result
            self.log(f"  状态: {response.status_code}")
            self.log(f"  Cloudflare: {'是' if result['has_cloudflare'] else '否'}")
            
        except Exception as e:
            self.results["basic_requests"] = {"error": str(e)}
            self.log(f"  ❌ 错误: {e}")
    
    def test_curl_cffi(self):
        """测试curl_cffi"""
        self.log("\n🌐 测试curl_cffi...")
        
        if not LIBRARIES["curl_cffi"]:
            self.results["curl_cffi"] = {"error": "库不可用"}
            self.log("  ❌ 库不可用")
            return
        
        try:
            from curl_cffi.requests import BrowserType
            
            # 测试不同的浏览器指纹
            fingerprints = [
                BrowserType.chrome136,
                BrowserType.chrome133a,
                BrowserType.chrome131,
            ]
            
            for fp in fingerprints:
                self.log(f"  测试指纹: {fp}")
                
                try:
                    session = cffi_requests.Session(
                        impersonate=fp,
                        timeout=10,
                        verify=False
                    )
                    
                    response = session.get(f"{self.ACCOUNTS_URL}/", timeout=10)
                    
                    result = {
                        "fingerprint": str(fp),
                        "status_code": response.status_code,
                        "content_length": len(response.content),
                        "has_cloudflare": "cloudflare" in response.text.lower(),
                        "headers": dict(response.headers)
                    }
                    
                    if "curl_cffi_results" not in self.results:
                        self.results["curl_cffi_results"] = []
                    
                    self.results["curl_cffi_results"].append(result)
                    
                    self.log(f"    状态: {response.status_code}")
                    self.log(f"    Cloudflare: {'是' if result['has_cloudflare'] else '否'}")
                    
                    # 如果成功，不再测试其他指纹
                    if response.status_code == 200 and not result['has_cloudflare']:
                        break
                        
                except Exception as e:
                    self.log(f"    ❌ 错误: {e}")
                    continue
            
        except Exception as e:
            self.results["curl_cffi"] = {"error": str(e)}
            self.log(f"  ❌ 错误: {e}")
    
    def test_cloudscraper(self):
        """测试cloudscraper"""
        self.log("\n🛡️ 测试cloudscraper...")
        
        if not LIBRARIES["cloudscraper"]:
            self.results["cloudscraper"] = {"error": "库不可用"}
            self.log("  ❌ 库不可用")
            return
        
        try:
            scraper = cloudscraper.create_scraper(
                browser={
                    'browser': 'chrome',
                    'platform': 'windows',
                    'desktop': True
                }
            )
            
            response = scraper.get(f"{self.ACCOUNTS_URL}/", timeout=10)
            
            result = {
                "status_code": response.status_code,
                "content_length": len(response.content),
                "has_cloudflare": "cloudflare" in response.text.lower(),
                "headers": dict(response.headers)
            }
            
            self.results["cloudscraper"] = result
            self.log(f"  状态: {response.status_code}")
            self.log(f"  Cloudflare: {'是' if result['has_cloudflare'] else '否'}")
            
        except Exception as e:
            self.results["cloudscraper"] = {"error": str(e)}
            self.log(f"  ❌ 错误: {e}")
    
    def test_botasaurus(self):
        """测试botasaurus"""
        self.log("\n🤖 测试botasaurus...")
        
        if not LIBRARIES["botasaurus"]:
            self.results["botasaurus"] = {"error": "库不可用"}
            self.log("  ❌ 库不可用")
            return
        
        try:
            @LIBRARIES["botasaurus"](max_retry=3)
            def test_request(request_handler, data):
                response = request_handler.get(f"{self.ACCOUNTS_URL}/")
                return {
                    "status_code": response.status_code,
                    "content_length": len(response.content),
                    "has_cloudflare": "cloudflare" in response.text.lower(),
                    "headers": dict(response.headers)
                }
            
            result = test_request()
            self.results["botasaurus"] = result
            self.log(f"  状态: {result['status_code']}")
            self.log(f"  Cloudflare: {'是' if result['has_cloudflare'] else '否'}")
            
        except Exception as e:
            self.results["botasaurus"] = {"error": str(e)}
            self.log(f"  ❌ 错误: {e}")
    
    def analyze_results(self):
        """分析结果"""
        self.log("\n📊 分析诊断结果...")
        
        successful_methods = []
        failed_methods = []
        
        for method, result in self.results.items():
            if "error" in result:
                failed_methods.append(f"{method}: {result['error']}")
            elif isinstance(result, list):
                # curl_cffi_results
                for r in result:
                    if r.get("status_code") == 200 and not r.get("has_cloudflare"):
                        successful_methods.append(f"{method} ({r['fingerprint']})")
                        break
                else:
                    failed_methods.append(f"{method}: 所有指纹都失败")
            elif result.get("status_code") == 200 and not result.get("has_cloudflare"):
                successful_methods.append(method)
            else:
                failed_methods.append(f"{method}: 状态{result.get('status_code')} Cloudflare:{result.get('has_cloudflare')}")
        
        self.log(f"\n✅ 成功的方法:")
        for method in successful_methods:
            self.log(f"  - {method}")
        
        self.log(f"\n❌ 失败的方法:")
        for method in failed_methods:
            self.log(f"  - {method}")
        
        # 保存结果
        timestamp = int(time.time())
        result_file = f"cloudflare_diagnosis_{timestamp}.json"
        with open(result_file, "w", encoding="utf-8") as f:
            json.dump(self.results, f, indent=2, ensure_ascii=False)
        self.log(f"\n💾 诊断结果已保存: {result_file}")


def main():
    """主函数"""
    print("🔍 精准诊断Cloudflare阻拦问题的根本原因")
    print("=" * 60)
    
    try:
        # 创建诊断器
        diagnoser = CloudflareDiagnoser(log_fn=print)
        
        # 执行诊断
        results = diagnoser.diagnose_all()
        
        print(f"\n🎯 诊断完成!")
        
    except Exception as e:
        print(f"❌ 诊断异常: {e}")
        import traceback
        print(f"详细错误: {traceback.format_exc()}")


if __name__ == "__main__":
    main()
