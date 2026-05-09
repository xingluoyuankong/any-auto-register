#!/usr/bin/env python3
"""调试fingerprint差异"""
import sys
import os
sys.path.insert(0, 'e:/API获取工具/auto-register-tools/any-auto-register')
os.chdir('e:/API获取工具/auto-register-tools/any-auto-register')

from platforms.kiro.core import KiroRegister, gen_fwcim, _ubid

# 创建客户端
client = KiroRegister(proxy=None, tag="DEBUG")

# 模拟Step 6的调用（成功）
print("="*60)
print("Step 6 指纹 (PageLoad):")
print("="*60)
fp6 = gen_fwcim(
    "https://profile.aws.amazon.com/?workflowID=test",
    _ubid(),
    client._canvas_hash,
    context="profile"
)
print(f"长度: {len(fp6)}")
print(f"前100字符: {fp6[:100]}")

# 解析指纹内容
try:
    import base64
    import json
    # 移除前缀
    prefix, data = fp6.split(":", 1)
    print(f"前缀: {prefix}")
    # 解密XXTEA
    from platforms.kiro.core import _xxtea_dec, XXTEA_KEY
    padded = data + "=" * ((4 - len(data) % 4) % 4)
    enc = base64.b64decode(padded)
    dec = _xxtea_dec(enc, XXTEA_KEY)
    # 分离CRC和JSON
    crc, json_str = dec.split("#", 1)
    print(f"CRC: {crc}")
    fingerprint = json.loads(json_str)
    print(f"interaction: {json.dumps(fingerprint.get('interaction', {}), indent=2)[:500]}")
except Exception as e:
    print(f"解析失败: {e}")

print("\n" + "="*60)
print("关键字段对比:")
print("="*60)
print(f"clicks: {fingerprint.get('interaction', {}).get('clicks')}")
print(f"keyPresses: {fingerprint.get('interaction', {}).get('keyPresses')}")
print(f"mouseCycles数量: {len(fingerprint.get('interaction', {}).get('mouseCycles', []))}")
print(f"keyCycles数量: {len(fingerprint.get('interaction', {}).get('keyCycles', []))}")
print(f"mouseClickPositions: {fingerprint.get('interaction', {}).get('mouseClickPositions')}")
