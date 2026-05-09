#!/usr/bin/env python3
"""全面检查 Cursor 数据库和配置文件"""
import sqlite3
import os
import json

# 1. 检查所有相关文件
files_to_check = [
    r'%APPDATA%\Cursor\User\globalStorage\storage.json',
    r'%APPDATA%\Cursor\User\globalStorage\state.vscdb',
    r'%APPDATA%\Cursor\User\globalStorage\state.vscdb.options.json',
]

print("=" * 70)
print("Cursor 文件检查")
print("=" * 70)

for f in files_to_check:
    path = os.path.expandvars(f)
    exists = os.path.exists(path)
    size = os.path.getsize(path) if exists else 0
    print(f"\n{f}:")
    print(f"  Path: {path}")
    print(f"  Exists: {exists}")
    if exists:
        print(f"  Size: {size} bytes")
        if path.endswith('.json'):
            try:
                with open(path, 'r') as file:
                    data = json.load(file)
                print(f"  Keys: {list(data.keys())}")
            except Exception as e:
                print(f"  Error reading: {e}")

# 2. 检查 state.vscdb 中的所有表
print("\n" + "=" * 70)
print("State.vscdb 详细检查")
print("=" * 70)

db_path = os.path.expandvars(r'%APPDATA%\Cursor\User\globalStorage\state.vscdb')
if os.path.exists(db_path):
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    # 获取所有表
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
    tables = cursor.fetchall()
    
    for table in tables:
        table_name = table[0]
        print(f"\n=== Table: {table_name} ===")
        
        # 获取表结构
        cursor.execute(f'PRAGMA table_info({table_name})')
        columns = cursor.fetchall()
        print(f"Columns: {[c[1] for c in columns]}")
        
        # 获取所有数据
        cursor.execute(f'SELECT * FROM {table_name}')
        rows = cursor.fetchall()
        print(f"Rows: {len(rows)}")
        
        # 查找 auth 相关条目
        for row in rows:
            row_str = str(row).lower()
            if any(x in row_str for x in ['auth', 'token', 'session', 'login', 'credential', 'workos', 'cursor']):
                print(f"  >> {row}")
    
    conn.close()

print("\n" + "=" * 70)
print("完成")
print("=" * 70)
