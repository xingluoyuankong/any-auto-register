#!/usr/bin/env python3
"""检查 Cursor 的 state.vscdb 数据库"""
import sqlite3
import os
import json

db_path = os.path.expandvars(r'%APPDATA%\Cursor\User\globalStorage\state.vscdb')
print(f'Database: {db_path}')
print(f'Exists: {os.path.exists(db_path)}')

if os.path.exists(db_path):
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    # Get tables
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
    tables = cursor.fetchall()
    print(f'Tables: {[t[0] for t in tables]}')
    
    # Check ItemTable (VS Code/Cursor standard state storage)
    for table in tables:
        table_name = table[0]
        if 'item' in table_name.lower():
            try:
                cursor.execute(f'SELECT key, value FROM {table_name}')
                rows = cursor.fetchall()
                print(f'\n=== Table: {table_name} ({len(rows)} rows) ===')
                
                for row in rows:
                    key, value = row[0], row[1] if len(row) > 1 else ''
                    key_str = str(key).lower()
                    # Look for auth/token/session related entries
                    if any(x in key_str for x in ['token', 'auth', 'session', 'cursor', 'workos', 'login', 'credential', 'account']):
                        print(f'\n>> KEY: {key}')
                        print(f'   VALUE (first 200 chars): {str(value)[:200]}')
                        
                        # Try to parse as JSON
                        try:
                            parsed = json.loads(value)
                            print(f'   PARSED JSON keys: {list(parsed.keys())[:10]}')
                        except:
                            pass
                            
            except Exception as e:
                print(f'  Error reading {table_name}: {e}')
    
    conn.close()

# Also check the options.json file
options_path = os.path.expandvars(r'%APPDATA%\Cursor\User\globalStorage\state.vscdb.options.json')
print(f'\n\nOptions file: {options_path}')
if os.path.exists(options_path):
    try:
        with open(options_path, 'r') as f:
            options = json.load(f)
        print(f'Options keys: {list(options.keys())}')
    except Exception as e:
        print(f'Error reading options: {e}')

print('\nDone!')
