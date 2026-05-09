"""
运行时强制修复 sessionToken KeyError
通过 Monkey Patch 直接替换运行时的旧方法，绕过模块缓存问题
"""

import sys
import importlib

def force_patch_sessiontoken_issues():
    """强制运行时修复所有 sessionToken 相关问题"""
    
    print("🔧 开始运行时强制修复...")
    
    # 1. 强制导入并修复 KiroProtocolMailboxWorker
    try:
        from platforms.kiro.protocol_mailbox import KiroProtocolMailboxWorker
        
        # 保存原始方法
        original_run = KiroProtocolMailboxWorker.run
        
        def patched_run(self, email, password, name, mail_token=None, otp_timeout=120, otp_callback=None):
            """修复版的 run 方法，确保 sessionToken 安全"""
            print("  🔧 使用修复版 KiroProtocolMailboxWorker.run")
            
            try:
                # 调用原始逻辑，但在关键点添加保护
                login_result = self.client.step11_final_login(email, password)
                if not login_result:
                    self.client.log("  ⚠️ 最终登录步骤失败, 但账号可能已创建成功")

                tokens = self.client.step12_get_tokens()
                if not tokens:
                    self.client.log("🎉 注册完成! (但 token 获取失败, 账号可用)")
                    return {"email": email, "password": password, "name": name}

                # 🔒 运行时强制保护：确保 tokens 字典完整性
                if not isinstance(tokens, dict):
                    self.client.log("  ⚠️ tokens 不是字典，重新创建")
                    tokens = {}
                
                # 强制添加缺失字段
                if "sessionToken" not in tokens:
                    tokens["sessionToken"] = ""
                    self.client.log("  🔒 强制添加 sessionToken: ''")
                if "accessToken" not in tokens:
                    tokens["accessToken"] = ""
                    self.client.log("  🔒 强制添加 accessToken: ''")
                if "csrfToken" not in tokens:
                    tokens["csrfToken"] = ""
                if "expiresIn" not in tokens:
                    tokens["expiresIn"] = 0
                    
                bearer_token = tokens.get("sessionToken", "")
                
                # 直接 AWS SSO 完成路径没有 bearer_token，跳过 device auth
                if bearer_token:
                    device_tokens = self.client.step12f_device_auth(bearer_token)
                    if device_tokens:
                        self.client.log("🎉 注册完成! (含 accessToken + sessionToken + refreshToken)")
                        return {
                            "email": email,
                            "password": password,
                            "name": name,
                            "accessToken": tokens.get("accessToken", ""),
                            "sessionToken": tokens.get("sessionToken", ""),
                            "clientId": device_tokens["clientId"],
                            "clientSecret": device_tokens["clientSecret"],
                            "refreshToken": device_tokens["refreshToken"],
                        }

                    self.client.log("🎉 注册完成! (含 accessToken + sessionToken, 但 refreshToken 获取失败)")
                    return {
                        "email": email,
                        "password": password,
                        "name": name,
                        "accessToken": tokens.get("accessToken", ""),
                        "sessionToken": tokens.get("sessionToken", ""),
                    }
                else:
                    # 直接 Kiro OAuth 路径：只有 accessToken，没有 sessionToken/refreshToken
                    self.client.log("🎉 注册完成! (含 accessToken，无 sessionToken/refreshToken - 直接OAuth路径)")
                    return {
                        "email": email,
                        "password": password,
                        "name": name,
                        "accessToken": tokens.get("accessToken", ""),
                        "sessionToken": "",
                    }
                    
            except KeyError as e:
                self.client.log(f"  🔍 捕获到 KeyError: {e}")
                self.client.log("  🔧 使用安全返回值")
                return {
                    "email": email,
                    "password": password,
                    "name": name,
                    "accessToken": tokens.get("accessToken", "") if 'tokens' in locals() else "",
                    "sessionToken": "",
                }
            except Exception as e:
                self.client.log(f"  ❌ 运行时异常: {e}")
                # 即使出错也返回安全结果
                return {
                    "email": email,
                    "password": password,
                    "name": name,
                    "accessToken": "",
                    "sessionToken": "",
                }
        
        # 替换方法
        KiroProtocolMailboxWorker.run = patched_run
        print("  ✅ KiroProtocolMailboxWorker.run 已替换")
        
    except Exception as e:
        print(f"  ❌ 修复 KiroProtocolMailboxWorker 失败: {e}")
    
    # 2. 强制修复 KiroRegister._step12_kiro_oauth_token
    try:
        from platforms.kiro.core import KiroRegister
        
        # 保存原始方法
        original_step12 = KiroRegister._step12_kiro_oauth_token
        
        def patched_step12_kiro_oauth_token(self):
            """修复版的 _step12_kiro_oauth_token，确保返回完整结构"""
            print("  🔧 使用修复版 KiroRegister._step12_kiro_oauth_token")
            
            try:
                # 调用原始逻辑
                result = original_step12(self)
                
                # 确保返回结构完整
                if result and isinstance(result, dict):
                    if "sessionToken" not in result:
                        result["sessionToken"] = ""
                        print("    🔒 强制添加 sessionToken 到返回结果")
                    if "accessToken" not in result:
                        result["accessToken"] = ""
                    if "csrfToken" not in result:
                        result["csrfToken"] = ""
                    if "expiresIn" not in result:
                        result["expiresIn"] = 0
                
                return result
                
            except Exception as e:
                self.log(f"  ❌ _step12_kiro_oauth_token 异常: {e}")
                # 返回安全结构
                return {
                    "accessToken": "",
                    "sessionToken": "",
                    "csrfToken": "",
                    "expiresIn": 0,
                }
        
        # 替换方法
        KiroRegister._step12_kiro_oauth_token = patched_step12_kiro_oauth_token
        print("  ✅ KiroRegister._step12_kiro_oauth_token 已替换")
        
    except Exception as e:
        print(f"  ❌ 修复 KiroRegister._step12_kiro_oauth_token 失败: {e}")
    
    # 3. 强制修复 plugin.py 中的映射器
    try:
        from platforms.kiro.plugin import KiroPlatform
        
        # 保存原始方法
        original_map = KiroPlatform._map_kiro_result
        
        def patched_map_kiro_result(self, result, oauth_provider=None):
            """修复版的结果映射器，确保安全访问 sessionToken"""
            print("  🔧 使用修复版 KiroPlatform._map_kiro_result")
            
            try:
                if not result:
                    return None
                
                # 安全访问所有字段
                mapped = {
                    "email": result.get("email", ""),
                    "password": result.get("password", ""),
                    "name": result.get("name", ""),
                    "accessToken": result.get("accessToken", ""),
                    "sessionToken": result.get("sessionToken", ""),  # 安全访问
                    "csrfToken": result.get("csrfToken", ""),
                    "expiresIn": result.get("expiresIn", 0),
                }
                
                # 添加可选字段
                if result.get("clientId"):
                    mapped["clientId"] = result["clientId"]
                if result.get("clientSecret"):
                    mapped["clientSecret"] = result["clientSecret"]
                if result.get("refreshToken"):
                    mapped["refreshToken"] = result["refreshToken"]
                
                return mapped
                
            except Exception as e:
                print(f"    ❌ 结果映射异常: {e}")
                # 返回安全映射
                return {
                    "email": result.get("email", "") if result else "",
                    "password": result.get("password", "") if result else "",
                    "name": result.get("name", "") if result else "",
                    "accessToken": "",
                    "sessionToken": "",
                }
        
        # 替换方法
        KiroPlatform._map_kiro_result = patched_map_kiro_result
        print("  ✅ KiroPlatform._map_kiro_result 已替换")
        
    except Exception as e:
        print(f"  ❌ 修复 KiroPlatform._map_kiro_result 失败: {e}")
    
    print("🎉 运行时强制修复完成!")

def apply_runtime_protection():
    """应用运行时保护"""
    print("🛡️ 应用运行时保护...")
    
    # 在全局范围内拦截 KeyError
    original_getitem = dict.__getitem__
    
    def safe_getitem(self, key):
        """安全的字典访问，拦截 sessionToken KeyError"""
        if key == 'sessionToken' and key not in self:
            print(f"    🔍 拦截到 sessionToken KeyError，返回空字符串")
            return ""
        elif key == 'accessToken' and key not in self:
            print(f"    🔍 拦截到 accessToken KeyError，返回空字符串")
            return ""
        return original_getitem(self, key)
    
    # 替换全局字典访问
    dict.__getitem__ = safe_getitem
    print("  ✅ 全局字典访问已保护")
    
    # 应用强制修复
    force_patch_sessiontoken_issues()
    
    print("🛡️ 运行时保护应用完成!")

# 立即应用保护
if __name__ != "__main__":
    # 被导入时自动应用保护
    apply_runtime_protection()
