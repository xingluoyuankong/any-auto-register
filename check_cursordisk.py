#!/usr/bin/env python3
"""检查 cursorDiskKV 表"""
import sqlite3
import os

db_path = os.path.expandvars(r'%APPDATA%\Cursor\User\globalStorage\state.vscdb')

if os.path.exists(db_path):
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    # 检查 cursorDiskKV 表
    cursor.execute('SELECT * FROM cursorDiskKV LIMIT 50')
    rows = cursor.fetchall()
    
    print(f"cursorDiskKV 表 ({len(rows)} rows):")
    print("=" * 70)
    
    for row in rows:
        print(f"\nKey: {row[0]}")
        print(f"Value (first 200 chars): {str(row[1])[:200] if len(row) > 1 else 'N/A'}")
        
        # 检查是否包含 auth 相关
        row_str = str(row).lower()
        if any(x in row_str for x in ['auth', 'token', 'session', 'workos', 'login']):
            print("*** AUTH RELATED ***")
    
    conn.close()
else:
    print(f"Database not found: {db_path}")
