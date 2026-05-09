#!/usr/bin/env python3
"""测试 API 返回的 actions"""
import requests
import json

try:
    resp = requests.get("http://localhost:8000/actions/cursor", timeout=5)
    data = resp.json()
    print("API 返回的 actions:")
    for action in data.get("actions", []):
        print(f"  - {action['id']}: {action['label']}")
    
    # 检查是否有 visual_switch_desktop
    ids = [a['id'] for a in data.get("actions", [])]
    if "visual_switch_desktop" in ids:
        print("\n✅ visual_switch_desktop 已存在")
    else:
        print("\n❌ visual_switch_desktop 不存在")
        print("当前 IDs:", ids)
        
except Exception as e:
    print(f"错误: {e}")
