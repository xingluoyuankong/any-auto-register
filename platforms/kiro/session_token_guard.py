"""
SessionToken 防护模块
运行时保护，防止 sessionToken KeyError
"""

def safe_get_session_token(tokens_dict, default=""):
    """安全获取 sessionToken，防止 KeyError"""
    if not isinstance(tokens_dict, dict):
        return default
    return tokens_dict.get("sessionToken", default)

def safe_get_access_token(tokens_dict, default=""):
    """安全获取 accessToken，防止 KeyError"""
    if not isinstance(tokens_dict, dict):
        return default
    return tokens_dict.get("accessToken", default)

def ensure_tokens_completeness(tokens_dict):
    """确保 tokens 字典的完整性，添加缺失的字段"""
    if not isinstance(tokens_dict, dict):
        return {}
    
    required_fields = {
        "accessToken": "",
        "sessionToken": "",
        "csrfToken": "",
        "expiresIn": 0
    }
    
    # 确保所有必需字段都存在
    for field, default_value in required_fields.items():
        if field not in tokens_dict:
            tokens_dict[field] = default_value
    
    return tokens_dict

class SafeTokensDict(dict):
    """安全的 tokens 字典，自动处理缺失字段"""
    
    def __getitem__(self, key):
        """重写 __getitem__，防止 KeyError"""
        if key in ['sessionToken', 'accessToken', 'csrfToken', 'expiresIn']:
            return self.get(key, "" if key != 'expiresIn' else 0)
        return super().__getitem__(key)
    
    def get(self, key, default=None):
        """安全的 get 方法"""
        if key == 'sessionToken':
            return super().get(key, "")
        elif key == 'accessToken':
            return super().get(key, "")
        elif key == 'csrfToken':
            return super().get(key, "")
        elif key == 'expiresIn':
            return super().get(key, 0)
        return super().get(key, default)

def wrap_tokens_safely(tokens_dict):
    """将普通字典包装为安全字典"""
    if not isinstance(tokens_dict, dict):
        return SafeTokensDict()
    
    # 创建安全字典副本
    safe_dict = SafeTokensDict()
    for key, value in tokens_dict.items():
        safe_dict[key] = value
    
    # 确保必需字段存在
    ensure_tokens_completeness(safe_dict)
    
    return safe_dict
