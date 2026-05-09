#!/usr/bin/env python3
"""
Kiro 纯协议模式注册控制器
自动创建注册任务，根据运行日志分析错误并优化阻塞点代码
"""
import os
import sys
import json
import time
import random
import string
import subprocess
import re
from datetime import datetime
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


class KiroProtocolController:
    """Kiro纯协议注册控制器"""
    
    def __init__(self):
        self.base_dir = Path("e:/API获取工具/auto-register-tools/any-auto-register")
        self.core_file = self.base_dir / "platforms/kiro/core.py"
        self.protocol_file = self.base_dir / "platforms/kiro/protocol_mailbox.py"
        self.max_retries = 5
        self.current_attempt = 0
        self.error_history = []
        
    def generate_random_email(self):
        """生成随机邮箱"""
        domains = ["td228.top", "sx235.top", "wdoucrh.shop", "ybagamo.shop"]
        prefix = ''.join(random.choices(string.ascii_lowercase, k=10))
        return f"{prefix}@{random.choice(domains)}"
    
    def generate_random_password(self):
        """生成随机密码"""
        chars = string.ascii_letters + string.digits
        pwd = ''.join(random.choices(chars, k=12))
        return f"{pwd}!A1"
    
    def create_registration_task(self, email: str = None, password: str = None):
        """创建注册任务"""
        task = {
            "platform": "kiro",
            "mode": "protocol_mailbox",
            "executor": "protocol",
            "identity": {
                "mode": "mailbox",
                "email": email or self.generate_random_email(),
                "password": password or self.generate_random_password()
            },
            "created_at": datetime.now().isoformat(),
            "max_retries": 3
        }
        return task
    
    def run_registration(self, task: dict):
        """运行注册任务并捕获日志"""
        print(f"\n{'='*60}")
        print(f"开始注册任务: {task['identity']['email']}")
        print(f"{'='*60}\n")
        
        # 创建临时任务文件
        task_file = self.base_dir / f"temp_task_{int(time.time())}.json"
        with open(task_file, 'w', encoding='utf-8') as f:
            json.dump(task, f, indent=2, ensure_ascii=False)
        
        # 运行注册
        env = os.environ.copy()
        env['PYTHONIOENCODING'] = 'utf-8'
        
        try:
            result = subprocess.run(
                [sys.executable, "-m", "platforms.kiro.protocol_mailbox"],
                cwd=str(self.base_dir),
                capture_output=True,
                text=True,
                encoding='utf-8',
                errors='replace',
                timeout=300,
                env=env
            )
            
            output = result.stdout + result.stderr
            return self.parse_result(output, task)
            
        except subprocess.TimeoutExpired:
            return {"success": False, "error": "timeout", "step": "unknown"}
        except Exception as e:
            return {"success": False, "error": str(e), "step": "unknown"}
        finally:
            # 清理临时文件
            if task_file.exists():
                task_file.unlink()
    
    def parse_result(self, output: str, task: dict):
        """解析运行结果和错误"""
        result = {
            "success": False,
            "email": task['identity']['email'],
            "output": output,
            "error": None,
            "step": None,
            "tes_blocked": False
        }
        
        # 检查成功标志
        if "🎉 注册完成" in output:
            result["success"] = True
            return result
        
        # 检查TES阻止
        if "BLOCKED" in output or "blocked by TES" in output:
            result["tes_blocked"] = True
            result["error"] = "TES_BLOCKED"
            
            # 确定步骤
            if "Step 7" in output or "send-otp" in output:
                result["step"] = "step7_send_otp"
            elif "Step 6" in output:
                result["step"] = "step6_profile_load"
            elif "Step 5" in output:
                result["step"] = "step5_get_tes_token"
            
            return result
        
        # 检查其他错误
        error_patterns = [
            (r"Step\s+(\d+).*?失败", "step_failed"),
            (r"❌\s*(\d+).*?Error", "http_error"),
            (r"RuntimeError:\s*(.+)", "runtime_error"),
            (r"profile\s+start\s*失败", "step6_failed"),
            (r"send\s+OTP\s*失败", "step7_failed"),
        ]
        
        for pattern, error_type in error_patterns:
            match = re.search(pattern, output, re.IGNORECASE)
            if match:
                result["error"] = error_type
                if error_type == "step_failed":
                    result["step"] = f"step{match.group(1)}"
                break
        
        return result
    
    def analyze_error(self, result: dict):
        """分析错误原因"""
        if result["tes_blocked"]:
            return {
                "type": "TES_BLOCKED",
                "description": "AWS Threat Evaluation System 检测到异常",
                "root_cause": "fingerprint数据异常或行为模式不一致",
                "suggested_fix": "优化gen_fwcim函数，减少重复请求的一致性"
            }
        
        if result["step"] == "step6_profile_load":
            return {
                "type": "STEP6_FAILED", 
                "description": "Profile页面加载失败",
                "root_cause": "可能是CloudFront阻止或fingerprint过大",
                "suggested_fix": "简化interaction数据，移除cycles"
            }
        
        if result["step"] == "step7_send_otp":
            return {
                "type": "STEP7_FAILED",
                "description": "发送OTP验证码失败",
                "root_cause": "TES检测到同一session的两次请求使用相同fingerprint",
                "suggested_fix": "每次请求生成独立的interaction数据，禁用缓存"
            }
        
        return {
            "type": "UNKNOWN",
            "description": "未知错误",
            "root_cause": "需要进一步分析日志",
            "suggested_fix": "查看完整输出日志"
        }
    
    def apply_fix(self, analysis: dict):
        """根据分析结果应用修复"""
        print(f"\n应用修复: {analysis['type']}")
        print(f"描述: {analysis['description']}")
        print(f"根因: {analysis['root_cause']}")
        print(f"建议: {analysis['suggested_fix']}")
        
        if analysis['type'] == 'TES_BLOCKED':
            return self.fix_tes_blocking()
        elif analysis['type'] == 'STEP6_FAILED':
            return self.fix_step6()
        elif analysis['type'] == 'STEP7_FAILED':
            return self.fix_step7()
        
        return False
    
    def fix_tes_blocking(self):
        """修复TES阻止问题"""
        print("\n[修复] 优化gen_fwcim函数...")
        
        # 读取当前core.py
        with open(self.core_file, 'r', encoding='utf-8') as f:
            content = f.read()
        
        # 检查是否已应用修复
        if '"mouseCycles":[]' in content and '"keyCycles":[]' in content:
            print("  ✓ cycles已清空")
            return True
        
        # 如果还有cycles数据，需要简化
        if "mouse_cycles" in content or "key_cycles" in content:
            print("  ⚠  发现cycles数据，需要简化")
            # 简化cycles为空数组
            content = re.sub(
                r'"mouseCycles":\[.*?\]',
                '"mouseCycles":[]',
                content,
                flags=re.DOTALL
            )
            content = re.sub(
                r'"keyCycles":\[.*?\]',
                '"keyCycles":[]',
                content,
                flags=re.DOTALL
            )
            
            with open(self.core_file, 'w', encoding='utf-8') as f:
                f.write(content)
            print("  ✓ 已清空cycles数组")
            return True
        
        return False
    
    def fix_step6(self):
        """修复Step 6失败"""
        return self.fix_tes_blocking()
    
    def fix_step7(self):
        """修复Step 7失败 - 发送OTP问题"""
        print("\n[修复] 优化Step 7的fingerprint生成...")
        
        with open(self.core_file, 'r', encoding='utf-8') as f:
            content = f.read()
        
        # 确保每次请求生成独立的interaction数据
        # 移除任何缓存机制
        if "_cached_interaction" in content:
            print("  ⚠  发现缓存变量，需要移除")
            content = re.sub(
                r'\s*self\._cached_interaction\s*=\s*\{\}',
                '',
                content
            )
            with open(self.core_file, 'w', encoding='utf-8') as f:
                f.write(content)
            print("  ✓ 已移除缓存")
        
        # 确保interaction数据每次都随机生成
        if "clicks = random.randint" not in content:
            print("  ⚠  需要添加随机interaction生成")
        
        return self.fix_tes_blocking()
    
    def run_optimization_loop(self, max_attempts: int = 10):
        """运行优化循环直到成功或达到最大尝试次数"""
        print(f"\n{'='*60}")
        print("Kiro 纯协议注册 - 自动优化控制器")
        print(f"{'='*60}")
        
        for attempt in range(1, max_attempts + 1):
            print(f"\n{'='*60}")
            print(f"尝试 {attempt}/{max_attempts}")
            print(f"{'='*60}")
            
            # 创建新任务
            task = self.create_registration_task()
            
            # 运行注册
            result = self.run_registration(task)
            
            # 记录结果
            self.error_history.append({
                "attempt": attempt,
                "email": task['identity']['email'],
                "result": result
            })
            
            # 检查是否成功
            if result['success']:
                print(f"\n🎉 注册成功! 邮箱: {result['email']}")
                return result
            
            # 分析错误
            analysis = self.analyze_error(result)
            print(f"\n错误分析: {analysis['type']}")
            
            # 应用修复
            if attempt < max_attempts:
                fixed = self.apply_fix(analysis)
                if fixed:
                    print("  ✓ 修复已应用，准备重试...")
                    time.sleep(2)
                else:
                    print("  ⚠  无需修复或修复失败")
            
        print(f"\n{'='*60}")
        print(f"达到最大尝试次数 ({max_attempts})，注册未成功")
        print(f"{'='*60}")
        return None
    
    def get_error_report(self):
        """生成错误报告"""
        report = {
            "total_attempts": len(self.error_history),
            "errors_by_type": {},
            "errors_by_step": {}
        }
        
        for entry in self.error_history:
            result = entry['result']
            error_type = result.get('error', 'unknown')
            step = result.get('step', 'unknown')
            
            report["errors_by_type"][error_type] = report["errors_by_type"].get(error_type, 0) + 1
            report["errors_by_step"][step] = report["errors_by_step"].get(step, 0) + 1
        
        return report


def main():
    """主函数"""
    controller = KiroProtocolController()
    
    # 运行优化循环
    result = controller.run_optimization_loop(max_attempts=10)
    
    # 生成报告
    report = controller.get_error_report()
    print(f"\n{'='*60}")
    print("错误统计报告")
    print(f"{'='*60}")
    print(f"总尝试次数: {report['total_attempts']}")
    print(f"错误类型分布: {json.dumps(report['errors_by_type'], indent=2)}")
    print(f"失败步骤分布: {json.dumps(report['errors_by_step'], indent=2)}")
    
    if result:
        print(f"\n✅ 最终状态: 成功")
        print(f"   邮箱: {result.get('email')}")
    else:
        print(f"\n❌ 最终状态: 失败")
    
    return result


if __name__ == "__main__":
    main()
