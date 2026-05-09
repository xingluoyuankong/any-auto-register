#!/usr/bin/env python3
"""
全量邮箱提供商测试 - 一键测试所有服务
用于Windsurf注册流程的全面邮箱服务评估
"""
import os
import sys
import time
import json
import random
import argparse
from datetime import datetime
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from providers.registry import load_all, list_registered
load_all()


class AllEmailProvidersTest:
    """全量邮箱提供商测试器"""
    
    def __init__(self):
        self.results = []
        
    def discover_all_providers(self) -> dict:
        """发现并分类所有邮箱提供商"""
        registry = list_registered("mailbox")
        
        providers = {
            "free_api": [],      # 免费API服务
            "web_scrape": [],    # 需要网页抓取
            "custom": [],        # 自定义实现
            "unknown": []        # 未分类
        }
        
        for driver_type, cls in registry.items():
            # 跳过测试用
            if "test" in driver_type.lower() or "mock" in driver_type.lower():
                continue
                
            # 根据名称分类
            if any(x in driver_type for x in ["api", "1secmail", "guerrilla", "tempmail"]):
                providers["free_api"].append((driver_type, cls))
            elif any(x in driver_type for x in ["web", "browser", "scrape"]):
                providers["web_scrape"].append((driver_type, cls))
            else:
                providers["free_api"].append((driver_type, cls))  # 默认归为API
        
        return providers
    
    def test_provider_quick(self, name: str, cls) -> dict:
        """快速测试单个提供商"""
        result = {
            "name": name,
            "class": cls.__name__,
            "status": "unknown",
            "email": None,
            "error": None,
            "time": 0
        }
        
        start = time.time()
        try:
            instance = cls()
            account = instance.get_email()
            result["status"] = "success"
            result["email"] = account.email
            result["time"] = time.time() - start
            print(f"  ✅ {name}: {account.email} ({result['time']:.1f}s)")
        except Exception as e:
            result["status"] = "failed"
            result["error"] = str(e)[:100]
            result["time"] = time.time() - start
            print(f"  ❌ {name}: {result['error'][:60]}")
        
        return result
    
    def run_sequential_test(self, max_per_category: int = None):
        """顺序运行测试（用于详细诊断）"""
        providers = self.discover_all_providers()
        
        print("\n" + "=" * 80)
        print("📊 发现的服务分类")
        print("=" * 80)
        for cat, items in providers.items():
            print(f"  {cat}: {len(items)} 个")
        print("-" * 80)
        
        all_results = []
        
        for category, items in providers.items():
            if not items:
                continue
            
            if max_per_category:
                items = items[:max_per_category]
            
            print(f"\n🔍 测试 {category} 类别 ({len(items)} 个服务)...")
            print("-" * 80)
            
            for name, cls in items:
                result = self.test_provider_quick(name, cls)
                all_results.append(result)
                time.sleep(0.5)  # 避免过快请求
        
        self.results = all_results
        return all_results
    
    def run_concurrent_test(self, max_workers: int = 30):
        """并发运行测试"""
        from concurrent.futures import ThreadPoolExecutor, as_completed
        
        providers = self.discover_all_providers()
        all_items = []
        for cat, items in providers.items():
            all_items.extend(items)
        
        print(f"\n🔥 并发测试 {len(all_items)} 个服务 (workers={max_workers})...")
        print("=" * 80)
        
        results = []
        completed = 0
        
        with ThreadPoolExecutor(max_workers=min(max_workers, len(all_items))) as executor:
            future_to_item = {
                executor.submit(self.test_provider_quick, name, cls): (name, cls)
                for name, cls in all_items
            }
            
            for future in as_completed(future_to_item):
                try:
                    result = future.result(timeout=15)
                    results.append(result)
                    completed += 1
                except Exception as e:
                    name, _ = future_to_item[future]
                    results.append({
                        "name": name,
                        "status": "timeout",
                        "error": str(e)
                    })
                    completed += 1
        
        self.results = results
        return results
    
    def generate_report(self) -> str:
        """生成测试报告"""
        if not self.results:
            return "无测试结果"
        
        success = [r for r in self.results if r["status"] == "success"]
        failed = [r for r in self.results if r["status"] != "success"]
        
        lines = []
        lines.append("\n" + "=" * 80)
        lines.append("📊 测试结果汇总")
        lines.append("=" * 80)
        lines.append(f"  总计: {len(self.results)}")
        lines.append(f"  ✅ 成功: {len(success)} ({len(success)/len(self.results)*100:.1f}%)")
        lines.append(f"  ❌ 失败: {len(failed)} ({len(failed)/len(self.results)*100:.1f}%)")
        
        if success:
            avg_time = sum(r["time"] for r in success) / len(success)
            lines.append(f"  ⏱️  平均响应: {avg_time:.2f}s")
        
        # 快速响应排名
        if success:
            lines.append("\n" + "-" * 80)
            lines.append("🏆 最快响应TOP10")
            lines.append("-" * 80)
            sorted_success = sorted(success, key=lambda x: x["time"])[:10]
            for i, r in enumerate(sorted_success, 1):
                lines.append(f"  {i:2d}. {r['name']:35s} {r['time']:5.2f}s {r['email']}")
        
        # 失败分类
        if failed:
            lines.append("\n" + "-" * 80)
            lines.append("🔍 失败分析")
            lines.append("-" * 80)
            
            error_types = {}
            for r in failed:
                err = r.get("error", "Unknown")
                if "timeout" in err.lower() or "connection" in err.lower():
                    cat = "连接问题"
                elif "403" in err or "block" in err.lower():
                    cat = "被阻止"
                elif "json" in err.lower():
                    cat = "解析错误"
                else:
                    cat = "其他"
                
                if cat not in error_types:
                    error_types[cat] = []
                error_types[cat].append(r)
            
            for cat, items in sorted(error_types.items(), key=lambda x: -len(x[1])):
                lines.append(f"\n  📌 {cat} ({len(items)} 个)")
                for r in items[:5]:
                    lines.append(f"      • {r['name']}: {r.get('error', 'N/A')[:50]}")
                if len(items) > 5:
                    lines.append(f"      ... 还有 {len(items) - 5} 个")
        
        # 可用服务列表
        if success:
            lines.append("\n" + "-" * 80)
            lines.append("💾 可用服务配置")
            lines.append("-" * 80)
            lines.append("\nWORKING_MAILBOX_PROVIDERS = [")
            for r in sorted(success, key=lambda x: x["time"]):
                lines.append(f'    "{r["name"]}",  # {r["email"]} ({r["time"]:.1f}s)')
            lines.append("]")
        
        lines.append("\n" + "=" * 80)
        return "\n".join(lines)
    
    def save_results(self):
        """保存测试结果"""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"all_providers_test_{timestamp}.json"
        
        data = {
            "timestamp": timestamp,
            "total": len(self.results),
            "successful": len([r for r in self.results if r["status"] == "success"]),
            "failed": len([r for r in self.results if r["status"] != "success"]),
            "results": self.results
        }
        
        with open(filename, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        
        return filename


def main():
    """主函数"""
    parser = argparse.ArgumentParser(description="全量邮箱提供商测试")
    parser.add_argument("--sequential", "-s", action="store_true", help="顺序测试（更详细）")
    parser.add_argument("--concurrent", "-c", type=int, default=30, help="并发数（默认30）")
    parser.add_argument("--limit", "-l", type=int, help="每类别限制测试数量")
    args = parser.parse_args()
    
    print("=" * 80)
    print("🔥 全量邮箱提供商测试")
    print("=" * 80)
    print(f"⏰ 开始时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("-" * 80)
    
    tester = AllEmailProvidersTest()
    
    if args.sequential:
        tester.run_sequential_test(max_per_category=args.limit)
    else:
        tester.run_concurrent_test(max_workers=args.concurrent)
    
    # 显示报告
    print(tester.generate_report())
    
    # 保存结果
    filename = tester.save_results()
    print(f"\n💾 结果已保存: {filename}\n")


if __name__ == "__main__":
    main()
