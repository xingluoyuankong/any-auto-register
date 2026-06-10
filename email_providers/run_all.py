"""邮箱提供商注册主运行脚本"""
from __future__ import annotations

import asyncio
import sys
import os
import time
import json
import argparse
from datetime import datetime
from pathlib import Path

# 确保项目根目录在 Python 路径中
PROJECT_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from email_providers.runner import EmailProviderRunner
from email_providers.base_email_provider import AccountInfo


# ── 提供商分组 ──
SIMPLE_PROVIDERS = ["tutanota", "mailcom", "gmx", "aol"]
MEDIUM_PROVIDERS = ["163", "126", "yeah", "zoho"]
HARD_PROVIDERS = ["proton", "yandex", "mailru", "sina", "sohu", "qq", "naver", "kakao", "icloud"]
ALL_PROVIDERS = SIMPLE_PROVIDERS + MEDIUM_PROVIDERS + HARD_PROVIDERS


async def run_phase(runner: EmailProviderRunner, providers: list[str], phase_name: str):
    """运行一个阶段"""
    print(f"\n{'='*70}")
    print(f"{'Phase: ' + phase_name:^60}")
    print(f"{'='*70}")
    print(f"提供商: {', '.join(providers)}")
    print(f"{'='*70}\n")

    for provider_name in providers:
        try:
            await runner.run_single(provider_name)
        except Exception as e:
            print(f"❌ [{provider_name}] 异常: {e}")

        # 每个提供商之间等待一段时间
        await asyncio.sleep(5)


async def main():
    parser = argparse.ArgumentParser(description="邮箱提供商自动注册")
    parser.add_argument("--phase", choices=["simple", "medium", "hard", "all"], default="all",
                       help="运行阶段: simple/medium/hard/all")
    parser.add_argument("--provider", type=str, default=None,
                       help="指定单个提供商运行")
    parser.add_argument("--proxy", type=str, default=None,
                       help="代理地址 (如 http://127.0.0.1:7897)")
    parser.add_argument("--headless", action="store_true", default=True,
                       help="无头模式运行 (默认)")
    parser.add_argument("--no-headless", dest="headless", action="store_false",
                       help="有头模式运行")
    parser.add_argument("--heartbeat", type=int, default=12*60,
                       help="心跳检查间隔（秒，默认720=12分钟）")
    parser.add_argument("--retries", type=int, default=3,
                       help="每个提供商最大重试次数")
    parser.add_argument("--parallel", action="store_true", default=False,
                       help="并行运行（默认串行）")
    parser.add_argument("--concurrency", type=int, default=3,
                       help="并行运行时的最大并发数")

    args = parser.parse_args()

    # 确定要运行的提供商列表
    if args.provider:
        providers = [args.provider]
    elif args.phase == "simple":
        providers = SIMPLE_PROVIDERS
    elif args.phase == "medium":
        providers = MEDIUM_PROVIDERS
    elif args.phase == "hard":
        providers = HARD_PROVIDERS
    else:
        providers = ALL_PROVIDERS

    print(f"\n{'='*70}")
    print(f"{'邮箱提供商自动注册系统':^50}")
    print(f"{'='*70}")
    print(f"运行时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"阶段: {args.phase}")
    print(f"提供商: {len(providers)} 个")
    print(f"模式: {'无头' if args.headless else '有头'}")
    print(f"代理: {args.proxy or '无'}")
    print(f"心跳间隔: {args.heartbeat}s ({args.heartbeat // 60}min)")
    print(f"重试次数: {args.retries}")
    print(f"运行方式: {'并行' if args.parallel else '串行'}")
    print(f"{'='*70}\n")

    # 创建运行器
    runner = EmailProviderRunner(
        proxy=args.proxy,
        headless=args.headless,
        heartbeat_interval=args.heartbeat,
        max_retries=args.retries,
    )

    start_time = time.time()

    try:
        if args.parallel:
            results = await runner.run_parallel(providers, concurrency=args.concurrency)
        else:
            results = await runner.run_serial(providers)
    except KeyboardInterrupt:
        print("\n\n⚠️ 用户中断，正在清理...")
    except Exception as e:
        print(f"\n\n❌ 运行异常: {e}")
        import traceback
        traceback.print_exc()
    finally:
        await runner.cleanup()

    total_time = time.time() - start_time

    # 打印汇总
    runner.print_summary()

    print(f"\n总耗时: {total_time:.1f}s ({total_time/60:.1f}min)")
    print(f"结果目录: {Path(__file__).parent / 'results'}")


if __name__ == "__main__":
    asyncio.run(main())
