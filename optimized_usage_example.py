#!/usr/bin/env python3
"""
优化注册框架使用示例
基于grok-register-main技术的完整应用
"""
import os
import sys
import json
import time
from pathlib import Path

# 添加项目路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from unified_registration_framework import UnifiedRegistrationFramework, RegistrationResult


def example_single_registration():
    """单个平台注册示例"""
    print("🎯 单个平台注册示例")
    print("=" * 50)
    
    # 创建框架实例
    framework = UnifiedRegistrationFramework("optimized_config.json")
    
    # 注册Grok
    print("🔄 注册 Grok...")
    result = framework.register_grok()
    
    if result.success:
        print(f"✅ 注册成功!")
        print(f"  平台: {result.platform}")
        print(f"  邮箱: {result.email}")
        print(f"  Token: {result.token}")
        
        # 保存结果
        save_registration_result(result)
    else:
        print(f"❌ 注册失败: {result.error}")
    
    return result


def example_batch_registration():
    """批量注册示例"""
    print("🎯 批量注册示例")
    print("=" * 50)
    
    framework = UnifiedRegistrationFramework("optimized_config.json")
    
    # 批量注册多个平台
    platforms = ["grok", "cursor", "tavily"]
    results = framework.batch_register(platforms, count=2)
    
    # 统计结果
    success_count = sum(1 for r in results if r.success)
    total_count = len(results)
    
    print(f"\n📊 批量注册结果: {success_count}/{total_count} 成功")
    
    for result in results:
        if result.success:
            print(f"  ✅ {result.platform}: {result.email}")
            save_registration_result(result)
        else:
            print(f"  ❌ {result.platform}: {result.error}")
    
    return results


def example_platform_specific():
    """特定平台注册示例"""
    print("🎯 特定平台注册示例")
    print("=" * 50)
    
    framework = UnifiedRegistrationFramework("optimized_config.json")
    
    # 注册指定平台
    platform = "grok"
    result = framework.register_platform(platform)
    
    if result.success:
        print(f"✅ {platform} 注册成功!")
        print(f"  邮箱: {result.email}")
        print(f"  Token: {result.token}")
        
        # 测试token有效性
        if result.token:
            test_grok_token(result.token)
    else:
        print(f"❌ {platform} 注册失败: {result.error}")
    
    return result


def test_grok_token(token: str):
    """测试Grok token有效性"""
    print(f"🔄 测试Grok token有效性...")
    
    try:
        import requests
        
        headers = {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json"
        }
        
        # 测试API调用
        response = requests.get(
            "https://api.x.ai/v1/models",
            headers=headers,
            timeout=10
        )
        
        if response.status_code == 200:
            print("✅ Token有效，可以访问Grok API")
        else:
            print(f"❌ Token无效: {response.status_code}")
    
    except Exception as e:
        print(f"❌ Token测试失败: {e}")


def save_registration_result(result: RegistrationResult):
    """保存注册结果"""
    results_dir = Path("registration_results")
    results_dir.mkdir(exist_ok=True)
    
    # 保存到JSON文件
    result_file = results_dir / f"{result.platform}_{int(time.time())}.json"
    
    result_data = {
        "platform": result.platform,
        "success": result.success,
        "email": result.email,
        "token": result.token,
        "cookies": result.cookies,
        "error": result.error,
        "timestamp": time.time()
    }
    
    with open(result_file, "w", encoding="utf-8") as f:
        json.dump(result_data, f, indent=2, ensure_ascii=False)
    
    print(f"💾 结果已保存: {result_file}")
    
    # 保存token到单独文件
    if result.success and result.token:
        token_file = results_dir / f"{result.platform}_tokens.txt"
        
        with open(token_file, "a", encoding="utf-8") as f:
            f.write(f"{result.token}\n")
        
        print(f"💾 Token已保存: {token_file}")


def load_saved_results(platform: str = None) -> List[Dict[str, Any]]:
    """加载保存的结果"""
    results_dir = Path("registration_results")
    if not results_dir.exists():
        return []
    
    results = []
    
    for file_path in results_dir.glob("*.json"):
        try:
            with open(file_path, "r", encoding="utf-8") as f:
                data = json.load(f)
                
                if platform is None or data.get("platform") == platform:
                    results.append(data)
        except Exception:
            continue
    
    return results


def show_statistics():
    """显示注册统计"""
    print("📊 注册统计")
    print("=" * 50)
    
    all_results = load_saved_results()
    
    if not all_results:
        print("📝 暂无注册记录")
        return
    
    # 按平台统计
    platform_stats = {}
    for result in all_results:
        platform = result.get("platform", "unknown")
        if platform not in platform_stats:
            platform_stats[platform] = {"success": 0, "total": 0}
        
        platform_stats[platform]["total"] += 1
        if result.get("success", False):
            platform_stats[platform]["success"] += 1
    
    # 显示统计
    for platform, stats in platform_stats.items():
        success_rate = stats["success"] / stats["total"] * 100
        print(f"  {platform}: {stats['success']}/{stats['total']} ({success_rate:.1f}%)")
    
    # 总体统计
    total_success = sum(r.get("success", False) for r in all_results)
    total_count = len(all_results)
    overall_rate = total_success / total_count * 100
    
    print(f"\n📈 总体: {total_success}/{total_count} ({overall_rate:.1f}%)")


def export_tokens(platform: str = None):
    """导出token"""
    print("📤 导出Token")
    print("=" * 50)
    
    results = load_saved_results(platform)
    
    if not results:
        print("📝 暂无Token可导出")
        return
    
    tokens = []
    for result in results:
        if result.get("success", False) and result.get("token"):
            tokens.append({
                "platform": result.get("platform"),
                "email": result.get("email"),
                "token": result.get("token"),
                "timestamp": result.get("timestamp")
            })
    
    if not tokens:
        print("📝 暂无有效Token")
        return
    
    # 保存到文件
    export_file = Path("registration_results") / f"tokens_export_{int(time.time())}.json"
    
    with open(export_file, "w", encoding="utf-8") as f:
        json.dump(tokens, f, indent=2, ensure_ascii=False)
    
    print(f"✅ 已导出 {len(tokens)} 个Token到: {export_file}")
    
    # 显示token列表
    for token in tokens[:5]:  # 只显示前5个
        print(f"  {token['platform']}: {token['token']}")
    
    if len(tokens) > 5:
        print(f"  ... 还有 {len(tokens) - 5} 个Token")


def main():
    """主函数"""
    print("🎯 优化注册框架使用示例")
    print("=" * 60)
    
    while True:
        print("\n📋 选择操作:")
        print("1. 单个平台注册 (Grok)")
        print("2. 批量注册")
        print("3. 特定平台注册")
        print("4. 查看统计")
        print("5. 导出Token")
        print("0. 退出")
        
        choice = input("\n请选择 (0-5): ").strip()
        
        if choice == "0":
            print("👋 再见!")
            break
        elif choice == "1":
            example_single_registration()
        elif choice == "2":
            example_batch_registration()
        elif choice == "3":
            platform = input("请输入平台名称 (grok/cursor/tavily): ").strip()
            if platform:
                example_platform_specific()
        elif choice == "4":
            show_statistics()
        elif choice == "5":
            platform = input("请输入平台名称 (留空导出所有): ").strip()
            export_tokens(platform if platform else None)
        else:
            print("❌ 无效选择")
        
        print("\n" + "=" * 60)


if __name__ == "__main__":
    main()
