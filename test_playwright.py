#!/usr/bin/env python3
"""检查 Playwright 是否可用"""
try:
    from playwright.sync_api import sync_playwright
    print("✅ Playwright 可用")
    print("提示: 首次使用需要运行: playwright install chromium")
except ImportError:
    print("❌ Playwright 未安装")
    print("安装命令: pip install playwright")
    print("然后运行: playwright install chromium")
