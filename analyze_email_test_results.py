#!/usr/bin/env python3
"""
邮箱测试结果分析器
分析测试结果并提供详细的修复建议
"""
import os
import sys
import json
import glob
from typing import Dict, Any, List
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


class EmailTestAnalyzer:
    """测试结果分析器"""
    
    # 常见错误模式和修复建议
    ERROR_PATTERNS = {
        "connection": {
            "patterns": ["connection", "timeout", "connect", "refused", "unreachable", "errno"],
            "category": "连接问题",
            "fixes": [
                "检查API端点URL是否已变更",
                "添加备用API端点列表",
                "实施连接重试机制（指数退避）",
                "检查是否需要代理访问",
                "验证SSL/TLS证书问题"
            ]
        },
        "rate_limit": {
            "patterns": ["rate limit", "429", "too many requests", "throttled"],
            "category": "速率限制",
            "fixes": [
                "添加请求间隔（建议1-3秒）",
                "实施指数退避策略",
                "轮换多个API密钥",
                "使用代理池轮换IP",
                "降低并发请求数"
            ]
        },
        "blocked": {
            "patterns": ["403", "blocked", "banned", "forbidden", "access denied", "unauthorized"],
            "category": "访问被阻止",
            "fixes": [
                "更新User-Agent到最新版本",
                "添加更多的浏览器指纹特征",
                "使用curl_cffi进行TLS指纹伪装",
                "添加合理的请求头（Accept-Language, Referer等）",
                "检查IP是否被列入黑名单"
            ]
        },
        "parse_error": {
            "patterns": ["json", "decode", "parse", "unexpected", "invalid", "format"],
            "category": "数据解析错误",
            "fixes": [
                "更新API响应解析逻辑",
                "添加响应内容类型检查",
                "处理HTML响应（可能是错误页面）",
                "添加更健壮的错误处理",
                "检查API版本变更"
            ]
        },
        "not_found": {
            "patterns": ["404", "not found", "no such", "missing"],
            "category": "资源不存在",
            "fixes": [
                "检查API端点路径是否正确",
                "确认邮箱域名是否仍然可用",
                "更新到最新的API文档",
                "检查服务是否已停止运营"
            ]
        },
        "server_error": {
            "patterns": ["500", "502", "503", "504", "server error", "maintenance"],
            "category": "服务器错误",
            "fixes": [
                "服务可能暂时不可用，稍后重试",
                "检查服务状态页面",
                "考虑切换到备用服务",
                "添加更长的超时时间"
            ]
        },
        "domain_blocked": {
            "patterns": ["domain", "blocked", "blacklist", "rejected"],
            "category": "域名被屏蔽",
            "fixes": [
                "服务使用的域名被目标平台屏蔽",
                "尝试更换邮箱域名",
                "使用更冷门的域名",
                "考虑使用自定义域名"
            ]
        }
    }
    
    def __init__(self, result_file: str = None):
        self.result_file = result_file
        self.data = None
        
    def load_results(self, result_file: str = None) -> Dict:
        """加载测试结果"""
        if result_file:
            self.result_file = result_file
        
        if not self.result_file:
            # 自动查找最新的结果文件
            files = glob.glob("windsurf_email_test_results_*.json") + glob.glob("email_health_check_*.json")
            if not files:
                print("❌ 未找到测试结果文件")
                return None
            self.result_file = max(files, key=os.path.getmtime)
        
        try:
            with open(self.result_file, "r", encoding="utf-8") as f:
                self.data = json.load(f)
            print(f"✅ 已加载结果文件: {self.result_file}")
            return self.data
        except Exception as e:
            print(f"❌ 加载结果文件失败: {e}")
            return None
    
    def categorize_error(self, error: str) -> Dict:
        """根据错误信息分类"""
        error_lower = error.lower()
        
        for error_type, info in self.ERROR_PATTERNS.items():
            for pattern in info["patterns"]:
                if pattern in error_lower:
                    return {
                        "type": error_type,
                        "category": info["category"],
                        "fixes": info["fixes"]
                    }
        
        return {
            "type": "unknown",
            "category": "未知错误",
            "fixes": [
                "需要进一步调查错误原因",
                "检查完整错误日志",
                "尝试手动复现问题"
            ]
        }
    
    def generate_fix_report(self) -> str:
        """生成修复报告"""
        if not self.data:
            return "无数据"
        
        report_lines = []
        report_lines.append("=" * 80)
        report_lines.append("🔧 邮箱服务修复建议报告")
        report_lines.append("=" * 80)
        report_lines.append(f"📅 生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        report_lines.append(f"📊 结果文件: {self.result_file}")
        report_lines.append("")
        
        # 汇总统计
        summary = self.data.get("summary", {})
        report_lines.append("-" * 80)
        report_lines.append("📈 测试汇总")
        report_lines.append("-" * 80)
        report_lines.append(f"  总服务数: {summary.get('total', 'N/A')}")
        report_lines.append(f"  成功: {summary.get('successful', summary.get('alive', 'N/A'))}")
        report_lines.append(f"  失败: {summary.get('failed', summary.get('dead', 'N/A'))}")
        report_lines.append(f"  成功率: {summary.get('success_rate', 'N/A')}")
        report_lines.append("")
        
        # 成功服务
        successful = self.data.get("successful_services", self.data.get("alive_services", []))
        if successful:
            report_lines.append("-" * 80)
            report_lines.append("✅ 推荐使用的服务（工作正常）")
            report_lines.append("-" * 80)
            for svc in successful:
                name = svc.get("provider_name", svc.get("provider", "Unknown"))
                email = svc.get("email_address", svc.get("email", "N/A"))
                report_lines.append(f"  • {name}")
                report_lines.append(f"    测试邮箱: {email}")
                report_lines.append("")
        
        # 失败服务分类
        failed = self.data.get("failed_services", self.data.get("dead_services", []))
        if failed:
            # 按错误类型分组
            error_groups = {}
            for svc in failed:
                error = svc.get("error", "Unknown")
                category_info = self.categorize_error(error)
                category = category_info["category"]
                
                if category not in error_groups:
                    error_groups[category] = {
                        "type": category_info["type"],
                        "fixes": category_info["fixes"],
                        "services": []
                    }
                error_groups[category]["services"].append(svc)
            
            report_lines.append("-" * 80)
            report_lines.append("❌ 需要修复的服务")
            report_lines.append("-" * 80)
            
            for category, info in sorted(error_groups.items(), key=lambda x: -len(x[1]["services"])):
                services = info["services"]
                report_lines.append(f"\n📌 {category} ({len(services)} 个服务)")
                report_lines.append("-" * 40)
                
                # 列出受影响的服务
                for svc in services:
                    name = svc.get("provider_name", svc.get("provider", "Unknown"))
                    error = svc.get("error", "Unknown")[:80]
                    report_lines.append(f"  • {name}")
                    report_lines.append(f"    错误: {error}")
                
                # 修复建议
                report_lines.append(f"\n  💡 修复建议:")
                for fix in info["fixes"]:
                    report_lines.append(f"    - {fix}")
                report_lines.append("")
        
        # 总体建议
        report_lines.append("=" * 80)
        report_lines.append("📝 总体优化建议")
        report_lines.append("=" * 80)
        report_lines.append("""
1. 高可用架构:
   - 实现服务健康检查机制，定期检测邮箱服务可用性
   - 建立服务优先级队列，优先使用稳定的服务
   - 实现自动故障转移，当服务失败时自动切换到备用服务

2. 并发控制:
   - 对每个服务实施独立的速率限制
   - 使用连接池管理HTTP连接
   - 实施智能重试机制（指数退避 + 抖动）

3. 监控告警:
   - 建立服务可用性监控
   - 设置失败率告警阈值
   - 定期更新服务列表

4. 维护计划:
   - 每周运行一次全面健康检查
   - 每月审查并更新失效服务的修复方案
   - 持续寻找并集成新的免费邮箱服务
""")
        
        return "\n".join(report_lines)
    
    def generate_fix_script(self) -> str:
        """生成修复脚本模板"""
        if not self.data:
            return ""
        
        failed = self.data.get("failed_services", self.data.get("dead_services", []))
        
        script_lines = []
        script_lines.append("#!/usr/bin/env python3")
        script_lines.append('"""')
        script_lines.append("自动修复脚本模板")
        script_lines.append("基于测试结果生成的修复脚本")
        script_lines.append('"""')
        script_lines.append("import os")
        script_lines.append("import sys")
        script_lines.append("sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))")
        script_lines.append("")
        
        # 按错误类型分组
        error_groups = {}
        for svc in failed:
            error = svc.get("error", "")
            category_info = self.categorize_error(error)
            error_type = category_info["type"]
            
            if error_type not in error_groups:
                error_groups[error_type] = []
            name = svc.get("provider_name", svc.get("provider", ""))
            error_groups[error_type].append(name)
        
        # 为每种错误类型生成修复函数
        for error_type, services in error_groups.items():
            script_lines.append(f"# 修复 {error_type} 错误的服务")
            script_lines.append(f"def fix_{error_type}_services():")
            script_lines.append(f'    """')
            script_lines.append("    修复以下服务:")
            for svc in services:
                script_lines.append(f"    - {svc}")
            script_lines.append('    """')
            script_lines.append("    # TODO: 实现具体的修复逻辑")
            script_lines.append("    pass")
            script_lines.append("")
        
        script_lines.append("def main():")
        script_lines.append("    \"\"\"运行所有修复\"\"\"")
        for error_type in error_groups.keys():
            script_lines.append(f"    print('修复 {error_type} 服务...')")
            script_lines.append(f"    fix_{error_type}_services()")
        script_lines.append("")
        script_lines.append("if __name__ == '__main__':")
        script_lines.append("    main()")
        
        return "\n".join(script_lines)
    
    def save_reports(self):
        """保存所有报告"""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        
        # 保存文本报告
        report = self.generate_fix_report()
        report_file = f"email_service_fix_report_{timestamp}.txt"
        with open(report_file, "w", encoding="utf-8") as f:
            f.write(report)
        print(f"✅ 修复报告已保存: {report_file}")
        
        # 保存修复脚本模板
        script = self.generate_fix_script()
        if script:
            script_file = f"auto_fix_script_{timestamp}.py"
            with open(script_file, "w", encoding="utf-8") as f:
                f.write(script)
            print(f"✅ 修复脚本模板已保存: {script_file}")
        
        # 打印报告
        print("\n" + report)


def main():
    """主函数"""
    import argparse
    
    parser = argparse.ArgumentParser(description="分析邮箱测试结果")
    parser.add_argument("--file", "-f", help="指定结果文件路径")
    args = parser.parse_args()
    
    analyzer = EmailTestAnalyzer(args.file)
    
    if not analyzer.load_results():
        # 列出可用文件
        files = glob.glob("windsurf_email_test_results_*.json") + glob.glob("email_health_check_*.json")
        if files:
            print("\n📁 可用的结果文件:")
            for i, f in enumerate(sorted(files, key=os.path.getmtime, reverse=True)[:10], 1):
                mtime = datetime.fromtimestamp(os.path.getmtime(f)).strftime("%Y-%m-%d %H:%M")
                print(f"  {i}. {f} ({mtime})")
        return
    
    analyzer.save_reports()


if __name__ == "__main__":
    main()
