#!/usr/bin/env python3
"""
邮箱服务测试可视化仪表板
实时显示测试结果和统计信息
"""
import os
import sys
import json
import glob
from datetime import datetime
from typing import Dict, List, Any

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


class EmailTestDashboard:
    """测试结果仪表板"""
    
    def __init__(self):
        self.data = None
        self.file_path = None
    
    def load_latest_results(self):
        """加载最新的测试结果"""
        files = glob.glob("windsurf_email_test_results_*.json") + glob.glob("email_health_check_*.json")
        if not files:
            print("❌ 未找到测试结果文件")
            return False
        
        self.file_path = max(files, key=os.path.getmtime)
        
        try:
            with open(self.file_path, 'r', encoding='utf-8') as f:
                self.data = json.load(f)
            return True
        except Exception as e:
            print(f"❌ 加载结果失败: {e}")
            return False
    
    def display_header(self):
        """显示头部信息"""
        print("\n" + "=" * 80)
        print("📊  邮箱服务测试结果仪表板")
        print("=" * 80)
        
        if self.file_path:
            mtime = datetime.fromtimestamp(os.path.getmtime(self.file_path))
            print(f"📁 结果文件: {self.file_path}")
            print(f"⏰ 测试时间: {mtime.strftime('%Y-%m-%d %H:%M:%S')}")
        
        config = self.data.get('test_config', {})
        if config:
            print(f"⚙️  并发配置: {config.get('max_workers', 'N/A')} workers")
            print(f"⏱️  测试耗时: {config.get('total_time', 'N/A'):.1f}s")
        
        print("=" * 80)
    
    def display_summary(self):
        """显示汇总统计"""
        summary = self.data.get('summary', {})
        
        total = summary.get('total', 0)
        successful = summary.get('successful', summary.get('alive', 0))
        failed = summary.get('failed', summary.get('dead', 0))
        success_rate = successful / total * 100 if total > 0 else 0
        
        print(f"\n{'─' * 80}")
        print("📈 总体统计")
        print(f"{'─' * 80}")
        
        # 使用彩色条形图显示
        bar_length = 40
        success_bar = int(bar_length * successful / total) if total > 0 else 0
        failed_bar = bar_length - success_bar
        
        bar = "█" * success_bar + "░" * failed_bar
        
        print(f"\n  成功率: [{bar}] {success_rate:.1f}%")
        print(f"  ✅ 可用服务: {successful}/{total}")
        print(f"  ❌ 失败服务: {failed}/{total}")
        
        # 状态分布
        print(f"\n{'─' * 80}")
        print("📊 状态分布")
        print(f"{'─' * 80}")
        
        all_services = (self.data.get('successful_services', []) + 
                       self.data.get('failed_services', []) +
                       self.data.get('alive_services', []) +
                       self.data.get('dead_services', []))
        
        status_count = {}
        for svc in all_services:
            status = svc.get('status', 'unknown')
            status_count[status] = status_count.get(status, 0) + 1
        
        for status, count in sorted(status_count.items(), key=lambda x: -x[1]):
            pct = count / total * 100 if total > 0 else 0
            bar = "█" * int(20 * pct / 100)
            status_icon = {"success": "✅", "failed": "❌", "pending": "⏳"}.get(status, "⚪")
            print(f"  {status_icon} {status:12s}: {count:3d} ({pct:5.1f}%) {bar}")
    
    def display_top_performers(self):
        """显示表现最佳的服务"""
        successful = (self.data.get('successful_services', []) + 
                     self.data.get('alive_services', []))
        
        if not successful:
            return
        
        # 按耗时排序
        sorted_svc = sorted(successful, key=lambda x: x.get('total_time', float('inf')))
        
        print(f"\n{'─' * 80}")
        print("🏆 表现最佳的服务 (按响应时间)")
        print(f"{'─' * 80}")
        
        for i, svc in enumerate(sorted_svc[:10], 1):
            name = svc.get('provider_name', svc.get('provider', 'Unknown'))
            time_val = svc.get('total_time', 0)
            email = svc.get('email_address', svc.get('email', 'N/A'))
            
            time_bar = "█" * min(int(time_val / 5), 20)
            print(f"  {i:2d}. {name:30s} {time_val:6.1f}s {time_bar}")
            if email and email != 'N/A':
                print(f"      └─ {email}")
    
    def display_failed_analysis(self):
        """显示失败分析"""
        failed = (self.data.get('failed_services', []) + 
                 self.data.get('dead_services', []))
        
        if not failed:
            return
        
        print(f"\n{'─' * 80}")
        print("🔍 失败服务分析")
        print(f"{'─' * 80}")
        
        # 按错误类型分组
        error_types = {}
        for svc in failed:
            error = svc.get('error', 'Unknown')
            if 'timeout' in error.lower() or 'connection' in error.lower():
                cat = '连接问题'
            elif '403' in error or 'blocked' in error.lower():
                cat = '访问被阻止'
            elif '429' in error or 'rate' in error.lower():
                cat = '速率限制'
            elif 'json' in error.lower() or 'parse' in error.lower():
                cat = '解析错误'
            else:
                cat = '其他错误'
            
            if cat not in error_types:
                error_types[cat] = []
            error_types[cat].append(svc)
        
        for cat, services in sorted(error_types.items(), key=lambda x: -len(x[1])):
            print(f"\n  📌 {cat} ({len(services)} 个服务)")
            for svc in services[:5]:  # 只显示前5个
                name = svc.get('provider_name', svc.get('provider', 'Unknown'))
                error = svc.get('error', 'Unknown')[:50]
                print(f"      • {name}")
                print(f"        └─ {error}")
            
            if len(services) > 5:
                print(f"      ... 还有 {len(services) - 5} 个服务")
    
    def display_recommendations(self):
        """显示推荐配置"""
        successful = (self.data.get('successful_services', []) + 
                     self.data.get('alive_services', []))
        
        if not successful:
            return
        
        print(f"\n{'─' * 80}")
        print("💡 推荐配置")
        print(f"{'─' * 80}")
        
        # 生成优先级列表
        priority_services = sorted(successful, key=lambda x: x.get('total_time', float('inf')))
        
        print("\n  建议的邮箱服务优先级列表 (复制到配置文件):")
        print()
        print("  MAILBOX_PRIORITY_LIST = [")
        for svc in priority_services:
            name = svc.get('provider_name', svc.get('provider', 'Unknown'))
            print(f'    "{name}",')
        print("  ]")
        
        print("\n  或者使用 Fallback 模式:")
        print()
        print("  MAILBOX_FALLBACK_ORDER = [")
        for svc in priority_services[:5]:
            name = svc.get('provider_name', svc.get('provider', 'Unknown'))
            print(f'    ("{name}", {name.upper().replace(".", "_")}_API),')
        print("  ]")
    
    def display(self):
        """显示完整仪表板"""
        if not self.load_latest_results():
            return
        
        self.display_header()
        self.display_summary()
        self.display_top_performers()
        self.display_failed_analysis()
        self.display_recommendations()
        
        print(f"\n{'=' * 80}")
        print("✨ 仪表板显示完成")
        print(f"{'=' * 80}\n")


def main():
    """主函数"""
    import argparse
    
    parser = argparse.ArgumentParser(description="邮箱测试结果仪表板")
    parser.add_argument("--file", "-f", help="指定结果文件路径")
    parser.add_argument("--export", "-e", help="导出推荐配置到文件")
    args = parser.parse_args()
    
    dashboard = EmailTestDashboard()
    
    if args.file:
        dashboard.file_path = args.file
        try:
            with open(args.file, 'r', encoding='utf-8') as f:
                dashboard.data = json.load(f)
        except Exception as e:
            print(f"❌ 加载失败: {e}")
            return
    else:
        if not dashboard.load_latest_results():
            return
    
    dashboard.display()
    
    # 导出配置
    if args.export:
        successful = (dashboard.data.get('successful_services', []) + 
                     dashboard.data.get('alive_services', []))
        
        config = {
            "generated_at": datetime.now().isoformat(),
            "source_file": dashboard.file_path,
            "mailbox_priority_list": [
                svc.get('provider_name', svc.get('provider', ''))
                for svc in sorted(successful, key=lambda x: x.get('total_time', 0))
            ]
        }
        
        with open(args.export, 'w', encoding='utf-8') as f:
            json.dump(config, f, indent=2, ensure_ascii=False)
        
        print(f"✅ 配置已导出到: {args.export}\n")


if __name__ == "__main__":
    main()
