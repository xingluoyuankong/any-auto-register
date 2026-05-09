#!/usr/bin/env python3
"""
Grok超级纯协议注册 - 快速运行脚本
直接运行测试优化的纯协议注册流程
"""
import os
import sys

# 添加项目路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

def main():
    """主函数"""
    print("🚀 Grok超级纯协议注册 - 快速测试")
    print("=" * 60)
    print("基于403拦截分析的全方位绕过策略")
    print("✨ 特性:")
    print("  • 多浏览器配置轮换")
    print("  • 智能会话初始化")
    print("  • 终极gRPC请求策略")
    print("  • 代理轮换支持")
    print("  • 人类行为模拟")
    print("=" * 60)
    
    try:
        # 导入超级协议
        from platforms.grok.core_ultra_protocol import test_ultra_protocol
        
        # 运行测试
        test_ultra_protocol()
        
    except ImportError as e:
        print(f"❌ 导入失败: {e}")
        print("请确保已安装所需依赖:")
        print("pip install curl_cffi requests")
        
    except Exception as e:
        print(f"❌ 运行异常: {e}")

if __name__ == "__main__":
    main()
