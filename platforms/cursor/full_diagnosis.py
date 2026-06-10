#!/usr/bin/env python3
"""全面诊断Cursor认证问题"""
import os
import sqlite3
import json

appdata = os.environ.get('APPDATA', '')
sqlite_path = os.path.join(appdata, 'Cursor', 'User', 'globalStorage', 'state.vscdb')
storage_path = os.path.join(appdata, 'Cursor', 'User', 'globalStorage', 'storage.json')

print('=' * 60)
print('🔍 全面诊断Cursor配置')
print('=' * 60)

# 1. 检查SQLite
print('\n📊 SQLite数据库状态:')
if os.path.exists(sqlite_path):
    try:
        os.chmod(sqlite_path, 0o666)
        conn = sqlite3.connect(sqlite_path)
        cursor = conn.cursor()
        
        cursor.execute("SELECT key, value FROM itemTable WHERE key LIKE '%cursorAuth%' OR key LIKE '%telemetry%';"
        )
        rows = cursor.fetchall()
        
        for key, value in rows:
            if 'Token' in key or 'token' in key:
                print(f'  {key}: {value[:50]}...' if len(value) > 50 else f'  {key}: {value}')
            elif 'Email' in key or 'machineId' in key or 'sqmId' in key:
                print(f'  {key}: {value}')
        
        conn.close()
    except Exception as e:
        print(f'  ❌ 错误: {e}')
else:
    print('  ❌ 数据库不存在')

# 2. 检查storage.json
print('\n📄 storage.json状态:')
if os.path.exists(storage_path):
    try:
        with open(storage_path, 'r', encoding='utf-8') as f:
            config = json.load(f)
        
        email = config.get('cursor.user', {}).get('email', 'N/A')
        token = config.get('workos.sessionToken', 'N/A')
        machine_id = config.get('telemetry.machineId', 'N/A')
        
        print(f'  邮箱: {email}')
        print(f'  token: {token[:50]}...' if len(token) > 50 else f'  token: {token}')
        print(f'  machineId: {machine_id[:20]}...' if len(machine_id) > 20 else f'  machineId: {machine_id}')
        print(f'  isAuthenticated: {config.get("cursor.isAuthenticated")}')
    except Exception as e:
        print(f'  ❌ 错误: {e}')
else:
    print('  ❌ storage.json不存在')

# 3. 分析可能的问题
print('\n' + '=' * 60)
print('🔍 可能的问题分析:')
print('=' * 60)

problems = []

# 检查SQLite和storage.json是否一致
if os.path.exists(sqlite_path) and os.path.exists(storage_path):
    try:
        conn = sqlite3.connect(sqlite_path)
        cursor = conn.cursor()
        cursor.execute("SELECT value FROM itemTable WHERE key = 'cursorAuth/workosSessionToken';"
        )
        sqlite_token = cursor.fetchone()
        if sqlite_token:
            sqlite_token = sqlite_token[0]
        conn.close()
        
        with open(storage_path, 'r', encoding='utf-8') as f:
            config = json.load(f)
        storage_token = config.get('workos.sessionToken', '')
        
        if sqlite_token != storage_token:
            problems.append('SQLite和storage.json中的token不一致！')
        else:
            print('✅ SQLite和storage.json中的token一致')
    except:
        pass

# 检查token格式
if os.path.exists(storage_path):
    with open(storage_path, 'r', encoding='utf-8') as f:
        config = json.load(f)
    token = config.get('workos.sessionToken', '')
    
    if '::' not in token:
        problems.append('Token格式错误：缺少::分隔符')
    if not token.startswith('user_'):
        problems.append('Token格式错误：不以user_开头')

if problems:
    print('\n❌ 发现的问题:')
    for p in problems:
        print(f'  - {p}')
else:
    print('\n✅ 未发现明显配置问题')

print('\n' + '=' * 60)
print('💡 其他可能原因:')
print('=' * 60)
print('1. Session ID (workosSessionId) 可能已被Cursor服务器吊销')
print('2. 该账号可能在别处登录，导致当前session无效')
print('3. Cursor可能检测到了异常的设备指纹变更')
print('4. 该账号可能已被限制或封禁')
print('5. 需要完全退出Cursor（包括后台进程）后重新启动')

print('\n🔧 建议解决方案:')
print('1. 在浏览器中访问 https://cursor.com 用该账号登录')
print('2. 登录成功后，从浏览器Cookie中提取新的WorkosCursorSessionToken')
print('3. 用这个新token替换当前的token')
print('4. 或者直接在Cursor桌面端点击"Sign Out"然后重新登录')

input('\n按回车键退出...')
