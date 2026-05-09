#!/usr/bin/env python3
"""在 Cursor 数据库中搜索 auth 相关条目"""
import sqlite3
import os

db_path = os.path.expandvars(r'%APPDATA%\Cursor\User\globalStorage\state.vscdb')

if os.path.exists(db_path):
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    # 搜索所有表
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
    tables = cursor.fetchall()
    
    print("搜索 auth/token 相关条目...\n")
    
    for table in tables:
        table_name = table[0]
        cursor.execute(f'SELECT * FROM {table_name}')
        rows = cursor.fetchall()
        
        for row in rows:
            row_str = ' '.join(str(c).lower() for c in row if c)
            
            # 查找 auth 相关
            if any(x in row_str for x in ['auth', 'token', 'session', 'workos', 'login', 'credential', 'cursorlogin', 'sesstok']):
                print(f"\n=== Table: {table_name} ===")
                print(f"Row: {row}")
    
    conn.close()
else:
    print(f"Database not found: {db_path}")
