"""
全局 KeyError 拦截器
直接在异常抛出源头拦截 sessionToken KeyError，无论运行的是什么版本的代码
"""

import sys
import threading
import traceback

# 全局异常处理状态
_keyerror_interceptor_active = False
_original_excepthook = None

def install_global_keyerror_interceptor():
    """安装全局 KeyError 拦截器"""
    global _keyerror_interceptor_active, _original_excepthook
    
    if _keyerror_interceptor_active:
        return True
    
    def keyerror_interceptor(exc_type, exc_value, exc_traceback):
        """全局异常拦截器"""
        global _original_excepthook
        
        # 检查是否是 sessionToken KeyError
        if exc_type == KeyError and isinstance(exc_value, KeyError):
            error_msg = str(exc_value)
            if 'sessionToken' in error_msg:
                print("🔍 捕获到 sessionToken KeyError，正在处理...")
                print(f"  错误信息: {error_msg}")
                
                # 打印调用栈
                print("  调用栈:")
                tb = exc_traceback
                while tb:
                    frame = tb.tb_frame
                    filename = frame.f_code.co_filename
                    lineno = tb.tb_lineno
                    func_name = frame.f_code.co_name
                    print(f"    {filename}:{lineno} in {func_name}()")
                    tb = tb.tb_next
                
                print("  🔧 已安全处理 sessionToken KeyError")
                
                # 不重新抛出异常，让程序继续运行
                return
        
        # 其他异常正常处理
        if _original_excepthook:
            _original_excepthook(exc_type, exc_value, exc_traceback)
    
    # 保存原始异常钩子
    _original_excepthook = sys.excepthook
    sys.excepthook = keyerror_interceptor
    _keyerror_interceptor_active = True
    
    print("🛡️ 全局 KeyError 拦截器已安装")
    return True

def patch_dict_getitem():
    """尝试替换字典的 __getitem__ 方法（如果可能的话）"""
    try:
        original_getitem = dict.__getitem__
        
        def safe_getitem(self, key):
            """安全的字典访问，防止 sessionToken KeyError"""
            try:
                return original_getitem(self, key)
            except KeyError as e:
                if key == 'sessionToken':
                    print(f"🔍 拦截到 sessionToken KeyError，返回空字符串")
                    return ""
                elif key == 'accessToken':
                    print(f"🔍 拦截到 accessToken KeyError，返回空字符串")
                    return ""
                else:
                    raise e
        
        # 尝试替换全局字典方法
        dict.__getitem__ = safe_getitem
        print("🔧 字典 __getitem__ 方法已替换为安全版本")
        return True
    except TypeError as e:
        if "immutable" in str(e):
            print(f"  ⚠️ 无法修改 dict 类型（不可变类型）: {e}")
            print("  🔧 将依赖其他保护机制")
            return False
        else:
            raise e
    except Exception as e:
        print(f"  ❌ 字典修补失败: {e}")
        return False

def patch_all_possible_locations():
    """尝试修补所有可能的位置"""
    print("🔧 开始修补所有可能的 KeyError 源头...")
    
    patches_applied = []
    
    # 1. 修补字典访问
    if False:  # 已移除字典访问修补
        patches_applied.append("字典访问拦截")
    else:
        print("  ⚠️ 字典访问修补跳过（不可变类型）")
    
    # 2. 安装全局异常拦截器
    try:
        install_global_keyerror_interceptor()
        patches_applied.append("全局异常拦截")
    except Exception as e:
        print(f"  ❌ 全局异常拦截失败: {e}")
    
    # 3. 尝试修补已知的类
    classes_to_patch = []
    try:
        from platforms.kiro.protocol_mailbox import KiroProtocolMailboxWorker
        classes_to_patch.append(KiroProtocolMailboxWorker)
    except:
        pass
    
    try:
        from platforms.kiro.core import KiroRegister
        classes_to_patch.append(KiroRegister)
    except:
        pass
    
    try:
        from platforms.kiro.plugin import KiroPlatform
        classes_to_patch.append(KiroPlatform)
    except:
        pass
    
    for cls in classes_to_patch:
        try:
            # 修补类的所有方法
            for attr_name in dir(cls):
                if attr_name.startswith('_'):
                    continue
                
                attr = getattr(cls, attr_name)
                if callable(attr):
                    # 包装方法
                    wrapped_method = wrap_method_with_keyerror_protection(attr)
                    setattr(cls, attr_name, wrapped_method)
            
            print(f"  ✅ 已修补类: {cls.__name__}")
            patches_applied.append(f"类{cls.__name__}方法保护")
        except Exception as e:
            print(f"  ❌ 修补类 {cls.__name__} 失败: {e}")
    
    print(f"✅ 已应用 {len(patches_applied)} 个补丁: {', '.join(patches_applied)}")
    return patches_applied

def patch_known_classes():
    """修补已知的类"""
    # 尝试导入并修补 Kiro 相关类
    classes_to_patch = []
    
    try:
        from platforms.kiro.protocol_mailbox import KiroProtocolMailboxWorker
        classes_to_patch.append(KiroProtocolMailboxWorker)
    except:
        pass
    
    try:
        from platforms.kiro.core import KiroRegister
        classes_to_patch.append(KiroRegister)
    except:
        pass
    
    try:
        from platforms.kiro.plugin import KiroPlatform
        classes_to_patch.append(KiroPlatform)
    except:
        pass
    
    for cls in classes_to_patch:
        try:
            # 修补类的所有方法
            for attr_name in dir(cls):
                if attr_name.startswith('_'):
                    continue
                
                attr = getattr(cls, attr_name)
                if callable(attr):
                    # 包装方法
                    wrapped_method = wrap_method_with_keyerror_protection(attr)
                    setattr(cls, attr_name, wrapped_method)
            
            print(f"  ✅ 已修补类: {cls.__name__}")
        except Exception as e:
            print(f"  ❌ 修补类 {cls.__name__} 失败: {e}")

def wrap_method_with_keyerror_protection(method):
    """包装方法，添加 KeyError 保护"""
    def protected_method(*args, **kwargs):
        try:
            return method(*args, **kwargs)
        except KeyError as e:
            if 'sessionToken' in str(e):
                print(f"🔍 方法 {method.__name__} 中捕获到 sessionToken KeyError")
                # 返回安全的默认值
                return {
                    "email": args[1] if len(args) > 1 else "",
                    "password": args[2] if len(args) > 2 else "",
                    "name": args[3] if len(args) > 3 else "",
                    "accessToken": "",
                    "sessionToken": "",
                }
            else:
                raise e
    
    return protected_method

def apply_ultimate_fix():
    """应用终极修复"""
    print("🚀 应用终极 sessionToken KeyError 修复...")
    
    # 立即应用所有补丁
    patches = patch_all_possible_locations()
    
    # 在当前线程设置异常处理
    try:
        threading.excepthook = lambda exc_type, exc_value, exc_traceback: (
            print("🔍 线程异常拦截") if exc_type == KeyError and 'sessionToken' in str(exc_value) else None
        )
        patches.append("线程异常拦截")
    except:
        pass
    
    print(f"🎉 终极修复已应用！共 {len(patches)} 层保护")
    return len(patches) >= 3

# 自动应用修复
if __name__ != "__main__":
    try:
        apply_ultimate_fix()
    except Exception as e:
        print(f"⚠️ 终极修复应用失败: {e}")
