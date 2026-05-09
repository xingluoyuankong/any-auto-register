#!/usr/bin/env python3
"""
Cursor 账号切换诊断工具
检查 storage.json 是否正确写入、token 是否有效、Cursor 是否正确重启
"""
import os
import json
import sys
import platform

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

def diagnose_cursor_switch(token: str = None):
    """诊断 Cursor 账号切换问题"""
    print("=" * 70)
    print("Cursor 账号切换诊断工具")
    print("=" * 70)
    
    from platforms.cursor.switch import (
        _get_cursor_config_dir,
        _get_cursor_storage_path,
        _cursor_install_paths,
        read_current_cursor_account,
        restart_cursor_ide,
        get_cursor_user_info,
    )
    
    # 1. 检查配置目录
    print("\n[1/5] 检查 Cursor 配置目录...")
    config_dir = _get_cursor_config_dir()
    storage_path = _get_cursor_storage_path()
    print(f"配置目录: {config_dir}")
    print(f"Storage 路径: {storage_path}")
    print(f"配置目录存在: {os.path.exists(config_dir)}")
    print(f"Storage 文件存在: {os.path.exists(storage_path)}")
    
    # 2. 检查当前 storage.json 内容
    print("\n[2/5] 检查当前 storage.json...")
    current = read_current_cursor_account()
    if current:
        current_token = current.get('token', '')
        print(f"当前 token: {current_token[:30]}...")
        print(f"Token 长度: {len(current_token)}")
    else:
        print("❌ 未找到当前 token")
    
    # 3. 检查 Cursor 安装路径
    print("\n[3/5] 检查 Cursor 安装路径...")
    install_paths = _cursor_install_paths()
    found_path = None
    for path in install_paths:
        exists = os.path.exists(path)
        print(f"{'✅' if exists else '❌'} {path}")
        if exists and not found_path:
            found_path = path
    
    if not found_path:
        print("⚠️ 警告: 未找到 Cursor 安装路径！")
        # 尝试常见路径
        extra_paths = [
            os.path.expanduser("~\\AppData\\Local\\Programs\\cursor\\Cursor.exe"),
            os.path.expanduser("~\\AppData\\Local\\Programs\\Cursor\\Cursor.exe"),
            r"C:\Program Files\Cursor\Cursor.exe",
            r"C:\Program Files (x86)\Cursor\Cursor.exe",
        ]
        print("\n额外检查:")
        for path in extra_paths:
            exists = os.path.exists(path)
            print(f"{'✅' if exists else '❌'} {path}")
            if exists and not found_path:
                found_path = path
    
    # 4. 如果提供了 token，测试写入
    if token:
        print(f"\n[4/5] 测试写入 token...")
        print(f"提供 token: {token[:30]}...")
        
        # 先备份现有配置
        if os.path.exists(storage_path):
            backup_path = storage_path + ".backup"
            try:
                with open(storage_path, 'r', encoding='utf-8') as f:
                    with open(backup_path, 'w', encoding='utf-8') as bf:
                        bf.write(f.read())
                print(f"✅ 已备份现有配置到: {backup_path}")
            except Exception as e:
                print(f"⚠️ 备份失败: {e}")
        
        # 写入新 token
        try:
            storage_data = {}
            if os.path.exists(storage_path):
                with open(storage_path, 'r', encoding='utf-8') as f:
                    storage_data = json.load(f)
            
            storage_data["workos.sessionToken"] = token
            
            # 确保目录存在
            os.makedirs(os.path.dirname(storage_path), exist_ok=True)
            
            with open(storage_path, 'w', encoding='utf-8') as f:
                json.dump(storage_data, f, indent=2, ensure_ascii=False)
            
            print("✅ Token 写入成功")
            
            # 验证写入
            verify = read_current_cursor_account()
            if verify and verify.get('token') == token:
                print("✅ Token 验证成功")
            else:
                print("❌ Token 验证失败！写入和读取不一致")
                
        except Exception as e:
            print(f"❌ Token 写入失败: {e}")
    else:
        print("\n[4/5] 跳过写入测试（未提供 token）")
    
    # 5. 验证 token 有效性
    print(f"\n[5/5] 验证 token 有效性...")
    token_to_check = token or (current.get('token') if current else None)
    if token_to_check:
        user_info = get_cursor_user_info(token_to_check)
        if user_info:
            print(f"✅ Token 有效！")
            print(f"   用户邮箱: {user_info.get('email', 'N/A')}")
            print(f"   用户名: {user_info.get('name', 'N/A')}")
        else:
            print("❌ Token 无效或已过期！")
    else:
        print("⚠️ 没有 token 可供验证")
    
    # 总结和建议
    print("\n" + "=" * 70)
    print("诊断总结与建议")
    print("=" * 70)
    
    issues = []
    if not os.path.exists(config_dir):
        issues.append("Cursor 配置目录不存在，请确认 Cursor 已安装并运行过一次")
    if not found_path:
        issues.append("未找到 Cursor 可执行文件，请手动指定路径")
    if not current or not current.get('token'):
        issues.append("当前没有有效的 token 写入 storage.json")
    
    if issues:
        print("\n发现的问题:")
        for i, issue in enumerate(issues, 1):
            print(f"  {i}. {issue}")
    else:
        print("\n✅ 基本检查通过")
    
    print("\n手动解决方案:")
    print("  1. 完全关闭 Cursor（从任务管理器结束所有 Cursor.exe 进程）")
    print("  2. 打开文件: %APPDATA%\\Cursor\\User\\globalStorage\\storage.json")
    print("  3. 添加或修改: \"workos.sessionToken\": \"你的token\"")
    print("  4. 保存文件，重新启动 Cursor")
    
    if found_path:
        print(f"\n  Cursor 路径: {found_path}")
    
    print("\n" + "=" * 70)

if __name__ == "__main__":
    # 可以从命令行传入 token
    token = sys.argv[1] if len(sys.argv) > 1 else None
    diagnose_cursor_switch(token)
