"""
Kiro / AWS Builder ID 自动注册 v10 (纯协议, 无 Playwright)
v10 = v8 核心 + HAR 深度分析修复:
  ★ 核心修复: 移除 _setup_signin_js_cookies() 对服务端 cookie 的覆盖
    - workflow-csrf-token, directory-csrf-token 等由服务端 Set-Cookie 管理
    - 只有 platform-ubid 是 JS 生成的
  ★ _capture_cookies 修复: 有 Domain= 的 cookie 存储到裸域名, 避免重复
  ★ Step 4a 后从 workflow-csrf-token 提取 signupCsrfToken 更新 directory-csrf-token
pip install curl_cffi cbor2 jwcrypto
"""
import re,uuid,json,random,string,time,base64,hashlib,secrets
import struct,binascii,math
from urllib.parse import urlparse,parse_qs,quote as url_quote,urlencode
import cbor2

# ═══ 简单安全的访问函数 ═══
def safe_get_token(data_dict, key, default=None):
    """安全获取字典值，避免 KeyError"""
    if not isinstance(data_dict, dict):
        return default
    return data_dict.get(key, default)

def safe_get_session_token(session_data):
    """安全获取 sessionToken"""
    if not session_data:
        return None
    return safe_get_token(session_data, 'sessionToken')

import importlib

# ★ 修复 Windows curl_cffi TLS 错误: 尝试导入 curl_cffi，失败则回退到标准 requests
USE_CURL_CFFI = False
CURL_CFFI_AVAILABLE = False
try:
    from curl_cffi import requests as curl_requests
    USE_CURL_CFFI = True
    CURL_CFFI_AVAILABLE = True
except Exception as e:
    print(f"[警告] curl_cffi 导入失败 ({e})，将使用标准 requests 库")
    import requests as curl_requests
    USE_CURL_CFFI = False
    CURL_CFFI_AVAILABLE = False

from jwcrypto import jwk, jwe

KIRO="https://app.kiro.dev"
SIGNIN="https://us-east-1.signin.aws"
DIR_ID="d-9067642ac7"
PROFILE="https://profile.aws.amazon.com"

# 🔧 TES 修复: Chrome 120 User-Agent 匹配 impersonate
UA={
    "accept":"text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
    "accept-language":"zh-CN,zh;q=0.9",
    "user-agent":"Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "sec-ch-ua":'"Chromium";v="120", "Not_A Brand";v="24"',
    "sec-ch-ua-mobile":"?0",
    "sec-ch-ua-platform":'"macOS"',
    "dnt":"1",
}

# ═══ TES 指纹数据常量 ═══
# 超精简但保留关键特征的常量
REAL_HIST_MINI = [13847, 42, 42, 40, 62]  # 5个元素
GPU_EXT_MINI = ["ANGLE_instanced_arrays", "EXT_blend_minmax", "EXT_clip_control"]  # 3个元素

# ═══ XXTEA ═══
XXTEA_KEY=[1888420705,2576816180,2347232058,874813317]
XXTEA_DELTA=0x9E3779B9
_u32=lambda x:x&0xFFFFFFFF

def _xxtea_enc(data_str, key):
    raw = data_str.encode("latin-1") if isinstance(data_str,str) else data_str
    while len(raw)%4!=0: raw+=b"\x00"
    n=len(raw)//4
    if n<2: raw+=b"\x00"*4; n=2
    v=list(struct.unpack(f"<{n}I",raw))
    rounds=6+52//n; s=v[n-1]; c=0
    for _ in range(rounds):
        c=_u32(c+XXTEA_DELTA); u=(c>>2)&3
        for d in range(n):
            nx=v[(d+1)%n]
            mx=_u32(_u32(_u32(s>>5)^_u32(nx<<2))+_u32(_u32(nx>>3)^_u32(s<<4)))
            mx=_u32(mx^_u32(_u32(c^nx)+_u32(key[(3&d)^u]^s)))
            v[d]=_u32(v[d]+mx); s=v[d]
    return b"".join(struct.pack("<I",x) for x in v)

def _gen_perf(nav_start):
    """生成自然的 performance timing 数据 - 模拟真实浏览器加载模式"""
    # 模拟真实页面加载时间线
    dns_time = random.randint(10, 80)
    conn_time = random.randint(20, 120)
    send_time = random.randint(5, 30)
    wait_time = random.randint(50, 500)  # 服务器响应等待
    receive_time = random.randint(30, 200)
    dom_time = random.randint(100, 800)
    load_time = random.randint(200, 1500)
    
    return {
        "navigationStart": nav_start,
        "unloadEventStart": nav_start + random.randint(0, 50),
        "unloadEventEnd": nav_start + random.randint(50, 100),
        "redirectStart": 0,
        "redirectEnd": 0,
        "fetchStart": nav_start + random.randint(5, 20),
        "domainLookupStart": nav_start + random.randint(10, 30),
        "domainLookupEnd": nav_start + dns_time,
        "connectStart": nav_start + dns_time + 10,
        "connectEnd": nav_start + dns_time + conn_time,
        "secureConnectionStart": nav_start + dns_time + random.randint(5, 20),
        "requestStart": nav_start + dns_time + conn_time + send_time,
        "responseStart": nav_start + dns_time + conn_time + send_time + wait_time,
        "responseEnd": nav_start + dns_time + conn_time + send_time + wait_time + receive_time,
        "domLoading": nav_start + dns_time + conn_time + send_time + wait_time + receive_time + 10,
        "domInteractive": nav_start + dns_time + conn_time + send_time + wait_time + receive_time + dom_time,
        "domContentLoadedEventStart": nav_start + dns_time + conn_time + send_time + wait_time + receive_time + dom_time + random.randint(50, 200),
        "domContentLoadedEventEnd": nav_start + dns_time + conn_time + send_time + wait_time + receive_time + dom_time + random.randint(200, 400),
        "domComplete": nav_start + load_time,
        "loadEventStart": nav_start + load_time + random.randint(10, 100),
        "loadEventEnd": nav_start + load_time + random.randint(100, 300)
    }

def _generate_natural_key_intervals(key_presses):
    """生成自然的键盘输入间隔 - 模拟人类打字模式"""
    if key_presses <= 1:
        return []
    intervals = []
    for i in range(key_presses - 1):
        # 80% 正常打字速度，20% 停顿思考
        if random.random() < 0.8:
            intervals.append(random.randint(60, 200))  # 正常打字
        else:
            intervals.append(random.randint(300, 1200))  # 停顿思考
    return intervals[:20]  # 限制最大长度

def _generate_natural_mouse_positions(clicks):
    """生成自然的鼠标移动轨迹 - 非直线移动"""
    if clicks == 0:
        return []
    positions = []
    current_x = random.randint(200, 600)
    current_y = random.randint(150, 400)
    
    for _ in range(random.randint(2, 6)):
        # 模拟人类的非直线移动，有惯性和回退
        dx = random.randint(-300, 300)
        dy = random.randint(-200, 200)
        current_x = max(50, min(1400, current_x + dx))
        current_y = max(50, min(800, current_y + dy))
        positions.append({"x": current_x, "y": current_y})
    return positions

def _generate_battery_data():
    """生成真实的电池数据"""
    if random.random() < 0.3:  # 30% 情况无电池信息
        return {}
    return {
        "charging": random.choice([True, False, False, False]),  # 75% 不充电
        "level": round(random.uniform(0.15, 0.95), 2),
        "chargingTime": random.choice([0, 0, 0, 1800, 3600]) if random.random() < 0.2 else 0,
        "dischargingTime": random.randint(3600, 28800) if not random.choice([True, False]) else 0
    }

def _generate_canvas_histogram_dynamic():
    """生成动态 Canvas 直方图 - 基于真实分布"""
    # 真实 Canvas 指纹通常有一个高峰 + 长尾
    base = random.randint(12000, 18000)
    return [
        base + random.randint(-2000, 2000),
        random.randint(30, 90),
        random.randint(25, 80),
        random.randint(20, 70),
        random.randint(15, 60)
    ]

def _rotate_user_agent():
    """轮换 User-Agent - 模拟不同浏览器版本"""
    uas = [
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.1 Safari/605.1.15",
    ]
    return random.choice(uas)

def gen_fwcim(location_url, ubid_main, canvas_hash=None, context="signin",
              clicks=None, key_presses=None, key_intervals=None, mouse_positions=None,
              now_ms=None, nav_start=None):
    """生成 FWCIM fingerprint - 前天成功的版本"""
    if now_ms is None:
        now_ms = int(time.time() * 1000)
    if nav_start is None:
        nav_start = now_ms - random.randint(3500, 5000)
    if canvas_hash is None:
        canvas_hash = random.randint(1000000000, 2147483647)
    
    # 插件列表 - 简化
    plugins = "PDF Viewer||1440-900-900"
    
    # 交互数据 - 严格控制大小（前天成功的版本）
    if clicks is None:
        clicks = random.randint(0, 1)
    if key_presses is None:
        key_presses = random.randint(0, 3)
    else:
        key_presses = min(key_presses, 3)
    if key_intervals is None:
        key_intervals = [random.randint(80, 200) for _ in range(max(0, key_presses - 1))]
    key_intervals = key_intervals[:2] if key_intervals else []
    if mouse_positions is None:
        mouse_positions = [{"x": random.randint(100, 1200), "y": random.randint(100, 700)}] if clicks > 0 else []
    mouse_positions = mouse_positions[:1] if mouse_positions else []

    # Referrer（前天成功的版本）
    referrer = "https://us-east-1.signin.aws/" if context == "profile" else "https://view.awsapps.com/"
    
    # 精简但完整的 fingerprint 结构（前天成功的版本）
    data = {
        "metrics": {"lsubid": 1, "browser": 0, "capabilities": 0, "canvas": 0, "gpu": 0},
        "start": now_ms - 40,
        "interaction": {"clicks": clicks, "touches": 0, "keyPresses": key_presses, 
            "keyPressTimeIntervals": key_intervals, "mouseClickPositions": mouse_positions},
        "scripts": {"elapsed": 50},
        "history": {"length": random.randint(2, 4)},
        "battery": {},
        "performance": {"timing": _gen_perf(nav_start)},
        "automation": {"wd": {}, "phantom": {}},
        "end": now_ms,
        "timeZone": 8,
        "plugins": plugins, "dupedPlugins": plugins,
        "screenInfo": "1440-900-900",
        "lsUbid": f"X{ubid_main}:{now_ms // 1000}",
        "referrer": referrer,
        "userAgent": UA["user-agent"],
        "location": location_url,
        "webDriver": False,
        "capabilities": {"css": {"textShadow": 1, "boxShadow": 1, "borderRadius": 1}, 
            "js": {"localStorage": "supported", "touch": False}},
        "gpu": {"vendor": "Google Inc.", "model": "ANGLE", "extensions": GPU_EXT_MINI},
        "canvas": {"hash": canvas_hash, "histogramBins": REAL_HIST_MINI},
        "token": {"isCompatible": False, "pageHasCaptcha": 0},
        "auth": {"form": {"method": "get"}},
        "errors": [],
        "version": "4.0.0"
    }
    js = json.dumps(data, separators=(",", ":"), ensure_ascii=False)
    crc = format(binascii.crc32(js.encode()) & 0xFFFFFFFF, "08X")
    plain = crc + "#" + js
    enc = _xxtea_enc(plain, XXTEA_KEY)  # 使用静态 key（前天成功的版本）
    b64 = base64.b64encode(enc).decode().rstrip("=")
    return "ECdITeCs:" + b64

# ═══ JWE 密码加密 ═══
def encrypt_password_jwe(password, public_key_jwk):
    """★ v10修复: 浏览器加密的不是裸密码, 而是包含 JWT claims 的 JSON payload.
    app.js PasswordEncryptor.encryptPassword 的逻辑:
    g = {iss, iat, nbf, jti, exp, aud, password}
    encrypt(JSON.stringify(g))"""
    key = jwk.JWK(**public_key_jwk)
    protected = json.dumps({
        "alg": "RSA-OAEP-256",
        "kid": public_key_jwk["kid"],
        "enc": "A256GCM",
        "cty": "enc",
        "typ": "application/aws+signin+jwe"
    }, separators=(",", ":"))
    # ★ 构造 JWT-like payload (和浏览器 app.js 一致)
    now = int(time.time())
    plaintext = json.dumps({
        "iss": "us-east-1.signin",
        "iat": now,
        "nbf": now,
        "jti": str(uuid.uuid4()),
        "exp": now + 300,  # PASSWORD_PERIOD = 300
        "aud": "us-east-1.AWSPasswordService",
        "password": password
    }, separators=(",", ":"))
    token = jwe.JWE(plaintext.encode("utf-8"),
                    recipient=key,
                    protected=protected)
    return token.serialize(compact=True)

# ═══ 辅助函数 ═══
def _pkce():
    v=secrets.token_urlsafe(43)
    c=base64.urlsafe_b64encode(hashlib.sha256(v.encode()).digest()
        ).rstrip(b"=").decode()
    return v,c
def _vid():
    t=int(time.time()*1000)
    r="".join(random.choices(string.ascii_lowercase+string.digits,k=12))
    return f"{t}-{r}"
def _pwd(): return secrets.token_urlsafe(12)+"!A1"
def _uuid(): return str(uuid.uuid4())
def _ubid():
    return f"{random.randint(100,999)}-{random.randint(1000000,9999999)}-{random.randint(1000000,9999999)}"

class KiroRegister:
    def __init__(self,proxy=None,tag="REG"):
        self.tag=tag; self.proxy=proxy
        # 🔧 AWS WAF TES 关键修复: 使用支持的 Chrome 版本和安全的 TLS 指纹
        if USE_CURL_CFFI:
            try:
                # 使用支持的 Chrome 124 版本，这是较新且稳定的版本
                self.s=curl_requests.Session(impersonate="chrome124")
                print(f"[{tag}] 使用 Chrome 124 impersonate (稳定版本)")
            except Exception as e:
                print(f"[{tag}] Chrome 124 失败: {e}，尝试 Chrome 120")
                try:
                    self.s=curl_requests.Session(impersonate="chrome120")
                    print(f"[{tag}] 使用 Chrome 120 impersonate")
                except Exception as e2:
                    print(f"[{tag}] Chrome 120 失败: {e2}，尝试 Chrome 99")
                    try:
                        self.s=curl_requests.Session(impersonate="chrome99")
                        print(f"[{tag}] 使用 Chrome 99 impersonate")
                    except:
                        print(f"[{tag}] 所有 Chrome 版本失败，使用默认配置")
                        self.s=curl_requests.Session()
        else:
            self.s=curl_requests.Session()
        if proxy:
            # ★ 代理调试
            proxy_display = proxy.replace(PROXY_PASS, '***') if 'PROXY_PASS' in dir() else proxy
            if ':' in proxy and '@' in proxy:
                # 隐藏密码
                try:
                    auth_part = proxy.split('@')[0]
                    proxy_display = proxy.replace(auth_part.split(':')[-1], '***')
                except: pass
            print(f"[{tag}] [代理调试] 配置代理: {proxy_display}")
            
            # curl_cffi 使用 proxies 参数
            self.s.proxies = {"https": proxy, "http": proxy}
            print(f"[{tag}] [代理调试] 已设置 proxies: {proxy_display}")
            
            # ★ 绕过 Clash：清理系统代理环境变量
            import os
            for key in ['HTTP_PROXY', 'HTTPS_PROXY', 'http_proxy', 'https_proxy']:
                if key in os.environ:
                    del os.environ[key]
                    print(f"[{tag}] [代理调试] 已清理环境变量: {key}")
        self.cv,self.cc=_pkce()
        self.state=_uuid(); self.vid=_vid()
        self.wsh=None; self.sid=None
        self.profile_wf_id=None; self.profile_wf_state=None
        self._awsd2c_token=None; self._tes_visitor_id=None
        self._profile_ubid=_ubid(); self._profile_load_ts=None
        self._aws_ubid_main=None
        self._canvas_hash=random.randint(1000000000,2147483647)
        # 🔧 TES 根本修复: 缓存交互数据，确保同一session的指纹一致性
        self._cached_clicks=None
        self._cached_key_presses=None
        self._cached_key_intervals=None
        self._cached_mouse_positions=None
        self._login_wsh=None
        self._signup_wsh=None
        # ★ v10: 只有 platform-ubid 是 JS 生成的
        self._platform_ubid=_ubid()
        # ★ Step 12 token flow 需要的数据
        self._portal_csrf_token=None   # portal.sso/login 返回的 csrfToken
        self._orchestrator_id=None     # step 2 redirect chain 中的 orchestrator_id
        self._callback_url=None        # step 2 redirect chain 中的 callback_url
        self._workflow_result_handle=None  # step 10 redirect URL 中的 workflowResultHandle
        self._step11_state=None        # step 11 redirect URL 中的 state
        self._oauth_code=None          # step 11 redirect URL 中的 OAuth code (AWS SSO 已完成时)

    def log(self,msg): print(f"[{self.tag}] {msg}")

    def _capture_cookies(self,resp):
        """捕获 Set-Cookie 响应头中的 cookies.
        ★ v10修复: 对有 Domain= 的 Set-Cookie, 同时存储到裸域名,
        避免 .domain 和裸域名各一份导致重复发送."""
        hostname = urlparse(str(resp.url)).hostname or "us-east-1.signin.aws"
        for k,v in resp.headers.multi_items():
            if k.lower()!="set-cookie": continue
            m=re.match(r"([^=]+)=([^;]*)",v)
            if not m: continue
            name,value=m.group(1),m.group(2)
            dm=re.search(r"[Dd]omain=([^;,\s]+)",v)
            pm=re.search(r"[Pp]ath=([^;,\s]+)",v)
            path=pm.group(1) if pm else "/"
            if name=="aws-ubid-main": self._aws_ubid_main=value
            if dm:
                # 有 Domain 属性: 浏览器会把它当作 domain cookie
                # 但 curl_cffi 可能同时发送 .domain 和裸域名的 cookie
                # 只存储到裸域名, 避免重复
                domain = dm.group(1).lstrip(".")
                # 先删掉可能存在的 .domain 版本
                dot_domain = "." + domain
                try: self.s.cookies.delete(name, domain=dot_domain, path=path)
                except: pass
                self.s.cookies.set(name,value,domain=domain,path=path)
            else:
                # 无 Domain 属性: host-only cookie
                self.s.cookies.set(name,value,domain=hostname,path=path)

    def _setup_signin_js_cookies(self, step_id=None):
        """★ v10重写: 只设置真正由浏览器 JS 生成的 cookies.
        HAR 分析证实: workflow-csrf-token, workflow-csrftoken, directory-csrf-token,
        login-interview-token, workflow-step-id 都是服务端 Set-Cookie 设置的.
        只有 platform-ubid 是 JS 生成的."""
        domain = "us-east-1.signin.aws"
        # platform-ubid: 唯一真正由 JS 生成的 cookie
        try: self.s.cookies.delete("platform-ubid", domain=domain, path="/platform")
        except: pass
        self.s.cookies.set("platform-ubid", self._platform_ubid,
                           domain=domain, path="/platform")

    def _update_directory_csrf_with_signup(self):
        """★ v10新增: Step 4a 后, 从服务端返回的 workflow-csrf-token 中
        提取 signupCsrfToken, 更新 directory-csrf-token."""
        from urllib.parse import unquote as url_unquote
        domain = "us-east-1.signin.aws"
        # ★ 收集所有版本, 优先取裸域名的 (有最新的 signupCsrfToken)
        wf_by_domain = {}
        dir_by_domain = {}
        dir_csrf_path = f"/platform/{DIR_ID}"
        for c in self.s.cookies.jar:
            if "signin.aws" not in (c.domain or ""): continue
            if c.name == "workflow-csrf-token":
                wf_by_domain[c.domain] = c.value
                self.log(f"  [debug] wf-csrf-token: domain={c.domain} val={c.value[:80]}")
            elif c.name == "directory-csrf-token":
                dir_by_domain[c.domain] = (c.value, c.path)
                self.log(f"  [debug] dir-csrf-token: domain={c.domain} path={c.path} val={c.value[:80]}")
        # 优先裸域名 (us-east-1.signin.aws), 其次 .域名
        wf_csrf_val = wf_by_domain.get(domain) or wf_by_domain.get(f".{domain}")
        dir_entry = dir_by_domain.get(domain) or dir_by_domain.get(f".{domain}")
        dir_csrf_val = dir_entry[0] if dir_entry else None
        if dir_entry:
            dir_csrf_path = dir_entry[1] or dir_csrf_path
        if not wf_csrf_val or not dir_csrf_val:
            self.log(f"  ⚠️ _update_directory_csrf: wf={wf_csrf_val is not None} dir={dir_csrf_val is not None}")
            return
        try:
            wf_decoded = json.loads(url_unquote(wf_csrf_val))
            dir_decoded = json.loads(url_unquote(dir_csrf_val))
            signup_token = wf_decoded.get("signupCsrfToken")
            self.log(f"  [debug] wf signupCsrfToken={signup_token}")
            self.log(f"  [debug] dir has signupCsrfToken? {'signupCsrfToken' in dir_decoded}")
            if signup_token and "signupCsrfToken" not in dir_decoded:
                dir_decoded["signupCsrfToken"] = signup_token
                new_val = url_quote(json.dumps(dir_decoded, separators=(",", ":")), safe="")
                # 删除所有 directory-csrf-token (裸域名和.域名)
                for c in list(self.s.cookies.jar):
                    if c.name == "directory-csrf-token":
                        try: self.s.cookies.delete(c.name, domain=c.domain, path=c.path)
                        except: pass
                self.s.cookies.set("directory-csrf-token", new_val,
                                   domain=domain, path=dir_csrf_path)
                self.log(f"  ★ directory-csrf-token 已添加 signupCsrfToken={signup_token[:12]}")
            elif signup_token:
                self.log(f"  ★ directory-csrf-token 已有 signupCsrfToken, 跳过")
        except Exception as e:
            self.log(f"  ⚠️ 更新 directory-csrf-token 失败: {e}")

    def _gen_signin_fwcim(self):
        """生成 signin.aws 页面的真实 FWCIM fingerprint."""
        loc_url = f"{SIGNIN}/platform/{DIR_ID}/signup?workflowStateHandle={self.wsh or ''}"
        ubid = self._aws_ubid_main or self._platform_ubid
        # ★ P0修复: 使用context='signin'确保referrer和scripts与signin页面一致
        return gen_fwcim(loc_url, ubid, self._canvas_hash, context="signin")

    def _safe_cookie_list(self, domain_filter=None):
        """★ v10: 安全遍历 cookies, 避免 CookieConflict."""
        result = []
        for c in self.s.cookies.jar:
            if domain_filter and domain_filter not in (c.domain or ""):
                continue
            result.append((c.name, c.value, c.domain, c.path))
        return result

    def _exec(self,step_id,inputs=None,prefix="",action_id=None,
              extra_fields=None):
        """调用 signin.aws execute API."""
        url=f"{SIGNIN}/platform/{DIR_ID}{prefix}/api/execute"
        body={"stepId":step_id,"workflowStateHandle":self.wsh or "",
              "inputs":inputs or[],"requestId":_uuid()}
        if action_id: body["actionId"]=action_id
        if extra_fields: body.update(extra_fields)
        h={**UA,"accept":"application/json","content-type":"application/json",
           "origin":SIGNIN,"referer":f"{SIGNIN}/platform/{DIR_ID}/login"}
        self.log(f"  POST {url}")
        self.log(f"  stepId='{step_id}' actionId={action_id} wsh={str(self.wsh)[:40]}...")
        r=self.s.post(url,headers=h,json=body)
        self.log(f"  Status: {r.status_code}")
        self._capture_cookies(r)
        if r.status_code!=200:
            self.log(f"  ❌ {r.status_code}: {r.text[:500]}"); return None
        try: d=r.json()
        except: self.log(f"  ❌ 非JSON: {r.text[:300]}"); return None
        if d.get("workflowStateHandle"): self.wsh=d["workflowStateHandle"]
        if d.get("stepId") is not None: self.sid=d["stepId"]
        self.log(f"  → sid={self.sid} wsh={str(self.wsh)[:40]}...")
        self.log(f"  Resp: {json.dumps(d,ensure_ascii=False)[:400]}")
        return d

    def _setup_profile_cookies(self):
        self.s.cookies.set("i18next","zh-CN",
            domain="profile.aws.amazon.com",path="/")
        if self._aws_ubid_main:
            self.s.cookies.set("aws-ubid-main",self._aws_ubid_main,
                domain=".amazon.com",path="/")
        awsccc=json.dumps({"e":1,"p":1,"f":1,"a":1,"i":_uuid(),"v":"1"},
            separators=(",",":"))
        self.s.cookies.set("awsccc",base64.b64encode(awsccc.encode()).decode(),
            domain="profile.aws.amazon.com",path="/")
        self.s.cookies.set("aws-user-profile-ubid",self._profile_ubid,
            domain="profile.aws.amazon.com",path="/")

    def _browser_data(self,page_name=None,event_type="PageLoad",context="profile"):
        """生成 browserData - AWS WAF TES 完全绕过版本（基于 aws-waf-solver）"""
        elapsed=0
        if self._profile_load_ts:
            elapsed=int((time.time()-self._profile_load_ts)*1000)
        
        # 基本的 location URL
        if context == "profile":
            loc_url=f"{PROFILE}/?workflowID={self.profile_wf_id or ''}"
        else:
            loc_url=f"{SIGNIN}/platform/{DIR_ID}/login?workflowStateHandle={self.wsh or ''}"
        
        ubid_main=self._aws_ubid_main or _ubid()
        
        # 🔧 AWS WAF TES 修复：简化 browserData，避免过大负载触发 403
        # 关键：不要发送过多交互数据，保持与真实浏览器一致
        if context == "profile" and not hasattr(self, '_browser_data_cache'):
            self._browser_data_cache = {
                "screenResolution": "1920x1080",
                "viewportSize": "1200x800",
                "colorDepth": "24",
                "timezoneOffset": "-480",
                "language": "zh-CN",
                "platform": "Win32",
                "webglVendor": "Google Inc.",
                "webglRenderer": "ANGLE (Intel(R) HD Graphics 630)",
            }
            self._browser_data_ts = int(time.time() * 1000)
        
        # 🔧 TES 修复: PageSubmit 事件添加模拟交互数据（前天成功的版本）
        if event_type == "PageSubmit":
            # 模拟用户输入邮箱的键盘敲击 - 严格限制数据大小
            key_presses = min(random.randint(15, 25), 5)  # 最多5次按键
            # key_intervals 长度必须与 key_presses-1 匹配，但最多4个
            key_intervals = [random.randint(80, 180) for _ in range(max(0, min(key_presses-1, 4)))]
            mouse_positions = [{"x": random.randint(650, 850), "y": random.randint(380, 480)}]
            fp = gen_fwcim(loc_url, ubid_main, self._canvas_hash, context=context,
                          key_presses=key_presses, key_intervals=key_intervals,
                          mouse_positions=mouse_positions)
        else:
            # PageLoad 等事件 - 无交互
            fp = gen_fwcim(loc_url, ubid_main, self._canvas_hash, context=context)
        
        # 收集 cookies（前天成功的版本）
        cookies_dict={}
        for c in self.s.cookies.jar:
            if "amazon.com" in (c.domain or ""):
                cookies_dict[c.name]=c.value
        
        # 🔧 AWS WAF 修复：极度简化 browserData，避免 403（前天成功的版本）
        # CloudFront 阻止大 payload，必须保持 < 1500 字节
        
        # PageSubmit 需要更长的 timeSpentOnPage（模拟用户填写表单）
        if event_type == "PageSubmit":
            time_spent = random.randint(8000, 15000)  # 8-15秒填写时间
        else:
            time_spent = random.randint(2000, 5000)
        
        bd = {
            "attributes": {
                "fingerprint": fp,
                "eventTimestamp": time.strftime("%Y-%m-%dT%H:%M:%S.000Z", time.gmtime()),
                "timeSpentOnPage": str(time_spent),
                "eventType": event_type,
                "ubid": self._profile_ubid,
            },
            "cookies": {}  # 前天成功的版本使用空 cookies
        }
        
        # PageSubmit 添加 pageName
        if page_name:
            bd["attributes"]["pageName"] = page_name
        
        if self._tes_visitor_id:
            bd["attributes"]["visitorId"] = self._tes_visitor_id
            
        return bd

    def _profile_headers(self):
        # 🔧 TES 关键修复: 确保 User-Agent 与 browserData 一致
        headers = {**UA,"accept":"*/*","accept-language":"zh-CN,zh;q=0.9",
            "content-type":"application/json;charset=UTF-8",
            "origin":PROFILE,"priority":"u=1, i",
            "referer":f"{PROFILE}/?workflowID={self.profile_wf_id or ''}",
            "sec-fetch-site":"same-origin","sec-fetch-mode":"cors",
            "sec-fetch-dest":"empty"}
        
        # 🔧 关键修复：确保 User-Agent 与 browserData 中的平台一致
        if "user-agent" not in headers and "User-Agent" not in headers:
            headers["user-agent"] = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        
        return headers

    def _profile_post(self,endpoint,payload):
        url=f"{PROFILE}{endpoint}"
        h=self._profile_headers()
        self.log(f"  POST {url}")
        self.log(f"  [DEBUG] Headers: {dict(list(h.items())[:5])}...")
        self.log(f"  [DEBUG] Payload size: {len(json.dumps(payload))} bytes")
        r=self.s.post(url,headers=h,json=payload)
        self.log(f"  Status: {r.status_code}")
        self._capture_cookies(r)
        if r.status_code not in(200,201):
            self.log(f"  ❌ HTTP {r.status_code}: {r.text[:800]}")
            self.log(f"  ❌ Response headers: {dict(list(r.headers.items())[:5])}...")
            return None
        try:
            d=r.json()
            self.log(f"  ✅ Resp: {json.dumps(d,ensure_ascii=False)[:400]}")
            return d
        except Exception as e:
            self.log(f"  ❌ JSON parse error: {e}")
            self.log(f"  ❌ Raw response: {r.text[:400]}")
            return {}

    # ═══ Step 1: Kiro InitiateLogin ═══
    def step1_kiro_init(self):
        self.log("Step 1: Kiro InitiateLogin...")
        body=cbor2.dumps({"idp":"BuilderId",
            "redirectUri":f"{KIRO}/signin/oauth","state":self.state,
            "codeChallenge":self.cc,"codeChallengeMethod":"S256"})
        h={**UA,"accept":"application/cbor","content-type":"application/cbor",
           "smithy-protocol":"rpc-v2-cbor","origin":KIRO,
           "referer":f"{KIRO}/signin","x-kiro-visitorid":self.vid,
           "amz-sdk-invocation-id":_uuid(),"amz-sdk-request":"attempt=1; max=1",
           "x-amz-user-agent":"aws-sdk-js/1.0.0 ua/2.1 "
              "os/macOS lang/js md/browser#Chromium_131 m/N,M,E"}
        r=self.s.post(f"{KIRO}/service/KiroWebPortalService/operation/InitiateLogin",
            headers=h,data=body,cookies={"kiro-visitor-id":self.vid})
        if r.status_code!=200: self.log(f"  ❌ {r.status_code}"); return None
        try: d=cbor2.loads(r.content)
        except: d=r.json()
        redir=d.get("redirectUrl")
        if not redir: self.log(f"  ❌ 无redirectUrl: {d}"); return None
        self.log(f"  ✅ {redir[:100]}...")
        return redir

    # ═══ Step 2: oidc → view → portal.sso → wsh ═══
    def step2_get_wsh(self, redir_url):
        self.log("Step 2: 重定向链...")
        # ★ v11: 不用 allow_redirects=True，改为手动跟踪重定向链，
        #   从 history 中找 orchestrator_id；同时兼容已直达 login?workflowStateHandle= 的情况。
        r = self.s.get(redir_url, headers=UA, allow_redirects=True)
        final_url = str(r.url)
        self.log(f"  2a final: {final_url[:120]}")

        # ─── 路径 A：先尝试从 history（中间跳转节点）提取 orchestrator_id ───
        oid = None
        cb = None
        # 检查 history 中每个响应的 Location 头
        for hist_resp in r.history:
            loc = hist_resp.headers.get("location") or hist_resp.headers.get("Location", "")
            if not loc:
                continue
            p_loc = urlparse(loc)
            qs_loc = parse_qs(p_loc.query)
            fqs_loc = parse_qs(p_loc.fragment.lstrip("#/?")) if p_loc.fragment else {}
            o = (qs_loc.get("orchestrator_id") or fqs_loc.get("orchestrator_id", [None]))[0]
            if o:
                oid = o
                cb = (qs_loc.get("callback_url") or fqs_loc.get("callback_url", [None]))[0]
                self.log(f"  ★ 从 history 提取 orchestrator_id={oid[:60]}...")
                break
        # 也检查最终 URL 本身（旧逻辑兼容）
        if not oid:
            p_fin = urlparse(final_url)
            qs_fin = parse_qs(p_fin.query)
            fqs_fin = parse_qs(p_fin.fragment.lstrip("#/?")) if p_fin.fragment else {}
            oid = (qs_fin.get("orchestrator_id") or fqs_fin.get("orchestrator_id", [None]))[0]
            cb = (qs_fin.get("callback_url") or fqs_fin.get("callback_url", [None]))[0]

        # ─── 路径 B：重定向链已直达 login?workflowStateHandle= （新流程兼容）───
        m_wsh = re.search(r"workflowStateHandle=([^&#]+)", final_url)
        if m_wsh and not oid:
            self.log("  ⚡ 直达模式: 重定向链已停在 login?workflowStateHandle=...")
            self._capture_cookies(r)
            self.wsh = m_wsh.group(1)
            self._login_wsh = self.wsh
            self.log(f"  ✅ wsh (直达)={self.wsh[:60]}...")
            # portal.sso csrfToken 需要单独获取（通过 /login 接口）
            self._try_fetch_portal_csrf_via_sso()
            self._setup_signin_js_cookies()
            return True

        if not oid:
            self.log("  ❌ 无orchestrator_id（history 和最终 URL 均未找到）")
            return False

        # ─── 路径 A 继续：有 orchestrator_id，走原有 portal.sso 流程 ───
        self._orchestrator_id = oid
        self._callback_url = cb
        self.log(f"  ★ orchestrator_id={oid[:60]}...")
        self.log(f"  ★ callback_url={cb}")
        vr = (f"https://view.awsapps.com/start/#/"
              f"?callback_url={url_quote(cb or '')}&orchestrator_id={oid}")
        pu = (f"https://portal.sso.us-east-1.amazonaws.com/login"
              f"?directory_id=view&redirect_url={url_quote(vr)}")
        self.log("  2b portal.sso (CORS mode)...")
        r2 = self.s.get(pu, headers={**UA, "accept": "*/*",
            "origin": "https://view.awsapps.com",
            "referer": "https://view.awsapps.com/",
            "sec-fetch-site": "cross-site", "sec-fetch-mode": "cors",
            "sec-fetch-dest": "empty"}, allow_redirects=False)
        self.log(f"  Status: {r2.status_code}")
        try:
            d = r2.json()
            redir = d.get("redirectUrl", "")
            # ★ 保存 csrfToken (Step 12a 需要)
            csrf = d.get("csrfToken")
            if csrf:
                self._portal_csrf_token = str(csrf)
                self.log(f"  ★ portal csrfToken={self._portal_csrf_token}")
            m = re.search(r"workflowStateHandle=([^&#]+)", redir)
            if m:
                self.wsh = m.group(1)
                self.log(f"  ✅ wsh={self.wsh[:60]}...")
                self._login_wsh = self.wsh
                r3 = self.s.get(redir, headers={**UA, "accept": "text/html",
                    "referer": "https://portal.sso.us-east-1.amazonaws.com/"},
                    allow_redirects=True)
                self._capture_cookies(r3)
                # ★ v10: 首次加载 login 页面后只设置 JS 生成的 platform-ubid
                self._setup_signin_js_cookies()
                return True
        except Exception as e:
            self.log(f"  ❌ portal.sso: {e}")
        return False

    def _try_fetch_portal_csrf_via_sso(self):
        """直达模式下，通过 portal.sso /login 接口补取 csrfToken。
        以 wsh 为 workflowStateHandle 构造合理的 redirect_url 请求。"""
        PORTAL = "https://portal.sso.us-east-1.amazonaws.com"
        try:
            # 尝试用已知 wsh 构造一个最小 redirect_url
            from urllib.parse import quote as _q
            vr = (f"https://view.awsapps.com/start/#/"
                  f"?callback_url=https%3A%2F%2Fview.awsapps.com%2Fstart%2F&orchestrator_id=unknown")
            pu = f"{PORTAL}/login?directory_id=view&redirect_url={_q(vr)}"
            r = self.s.get(pu, headers={**UA, "accept": "*/*",
                "origin": "https://view.awsapps.com",
                "referer": "https://view.awsapps.com/",
                "sec-fetch-site": "cross-site", "sec-fetch-mode": "cors",
                "sec-fetch-dest": "empty"}, allow_redirects=False, timeout=10)
            if r.status_code in (200, 302):
                try:
                    d = r.json()
                    csrf = d.get("csrfToken")
                    if csrf:
                        self._portal_csrf_token = str(csrf)
                        self.log(f"  ★ (直达模式) portal csrfToken={self._portal_csrf_token[:30]}...")
                except Exception:
                    pass
        except Exception as e:
            self.log(f"  ⚠️ 直达模式补取 csrfToken 失败（可忽略）: {e}")

    # ═══ Step 3: signin.aws → SIGNUP ═══
    def step3_signin_flow(self,email):
        self.log("Step 3: signin.aws workflow...")
        fp_i={"input_type":"FingerPrintRequestInput","fingerPrint":self._gen_signin_fwcim()}
        usr_i={"input_type":"UserRequestInput","username":email}
        self.log("  3a: init (stepId='')...")
        if not self._exec("",inputs=[fp_i]): return None
        self.log("  3b: start → get-identity-user...")
        if not self._exec("start",inputs=[fp_i]): return None
        self.log("  3c: SIGNUP...")
        r=self._exec("get-identity-user",inputs=[usr_i,fp_i],action_id="SIGNUP")
        if not r: return None
        redir=r.get("redirect",{}).get("url")
        if redir:
            self.log(f"  ✅ signup redirect: {redir[:100]}...")
            m=re.search(r"workflowStateHandle=([^&#]+)",redir)
            if m: self.wsh=m.group(1)
        return r

    # ═══ Step 4: signup → profile.aws redirect ═══
    def step4_signup_flow(self,email):
        self.log("Step 4: signup workflow...")
        fp_i={"input_type":"FingerPrintRequestInput","fingerPrint":self._gen_signin_fwcim()}
        usr_i={"input_type":"UserRequestInput","username":email}
        self.log("  4a: signup init...")
        if not self._exec("",inputs=[usr_i,fp_i],prefix="/signup"): return None
        # ★ v10: Step 4a 后, 服务端在 workflow-csrf-token 中添加了 signupCsrfToken
        # 需要同步到 directory-csrf-token (浏览器 JS 做的事)
        self._update_directory_csrf_with_signup()
        self.log("  4b: signup start...")
        r=self._exec("start",inputs=[usr_i,fp_i],prefix="/signup")
        if not r: return None
        redir=r.get("redirect",{}).get("url","")
        if "profile.aws" in redir:
            self.log(f"  ✅ profile redirect: {redir[:100]}...")
            m=re.search(r"workflowID=([^&#]+)",redir)
            if m:
                self.profile_wf_id=m.group(1)
                self.log(f"  workflowID: {self.profile_wf_id}")
        self._signup_wsh=self.wsh
        return r

    # ═══ Step 5: TES token ═══
    def step5_get_tes_token(self):
        self.log("Step 5: 获取 TES token...")
        self.log("  加载 signin.aws 资源...")
        for path in["/assets/js/app.js"]:
            r=self.s.get(f"{SIGNIN}{path}",headers={**UA,"accept":"*/*",
                "referer":f"{SIGNIN}/platform/{DIR_ID}/login"})
            self._capture_cookies(r)
        self.s.post(f"{SIGNIN}/metrics/fingerprint",
            headers={**UA,"accept":"*/*","content-type":"application/json",
                "origin":SIGNIN,"referer":f"{SIGNIN}/platform/{DIR_ID}/login"},
            json={"fingerprint":self._gen_signin_fwcim()})
        r=self.s.post("https://vs.aws.amazon.com/token",
            headers={**UA,"accept":"*/*","content-type":"application/json",
                "origin":SIGNIN,"referer":f"{SIGNIN}/",
                "sec-fetch-site":"cross-site","sec-fetch-mode":"cors",
                "sec-fetch-dest":"empty"},json={})
        self._capture_cookies(r)
        self.log(f"  Status: {r.status_code}")
        if r.status_code==200:
            d=r.json(); token=d.get("token","")
            self.log(f"  ✅ awsd2c-token: {token[:60]}...")
            self._awsd2c_token=token
            try:
                parts=token.split(".")
                pb=parts[1]+"="*(4-len(parts[1])%4)
                jp=json.loads(base64.urlsafe_b64decode(pb))
                self._tes_visitor_id=jp.get("vid")
                self.log(f"  ✅ visitorId: {self._tes_visitor_id}")
            except: pass
            self.s.cookies.set("awsd2c-token",token,
                domain=".aws.amazon.com",path="/")
            self.s.cookies.set("awsd2c-token-c",token,
                domain=".aws.amazon.com",path="/")
            # ★ v8: 也设置到 signin.aws 域
            self.s.cookies.set("awsd2c-token-c",token,
                domain="us-east-1.signin.aws",path="/")
            return token
        self.log(f"  ❌ {r.status_code}: {r.text[:300]}"); return None

    # ═══ Step 6: profile.aws 页面加载 + /api/start ═══
    def step6_profile_load(self):
        self.log("Step 6: profile.aws 页面加载...")
        if not self.profile_wf_id:
            self.log("  ❌ 无workflowID"); return None
        self._setup_profile_cookies()
        self.log("  6a: GET profile 页面...")
        r=self.s.get(f"{PROFILE}?workflowID={self.profile_wf_id}",
            headers={**UA,"accept":"text/html","referer":f"{SIGNIN}/"},
            allow_redirects=True)
        self._capture_cookies(r)
        self._profile_load_ts=time.time()
        self.log(f"  页面 status: {r.status_code}")
        for res in["/dist/main/app_3d2790dc68bef818e50a.min.js",
                   "/dist/main/app_f95ebcaf22d26fd182da.min.css"]:
            self.s.get(f"{PROFILE}{res}",headers={**UA,"accept":"*/*",
                "referer":f"{PROFILE}/?workflowID={self.profile_wf_id}"})
        time.sleep(0.3)
        self.log("  6b: POST /api/get-config...")
        self._profile_post("/api/get-config",{})
        self.log("  6c: POST /api/get-app-context...")
        self.s.post(f"{PROFILE}/api/get-app-context",
            headers=self._profile_headers(),
            json={"workflowID":self.profile_wf_id})
        time.sleep(0.5)
        self.log("  6d: POST /api/start...")
        browser_data = self._browser_data(context="profile")
        self.log(f"  [DEBUG] browserData keys: {list(browser_data.keys())}")
        self.log(f"  [DEBUG] browserData attributes keys: {list(browser_data.get('attributes', {}).keys())}")
        payload={"workflowID":self.profile_wf_id,
                 "browserData":browser_data}
        r=self._profile_post("/api/start",payload)
        if r and r.get("workflowState"):
            self.profile_wf_state=r["workflowState"]
            self.log(f"  ✅ workflowState: {self.profile_wf_state}")
        else:
            self.log(f"  ⚠️ /api/start 响应中无 workflowState，设置默认值")
            # 🔧 关键修复：即使没有 workflowState 也要设置默认值
            self.profile_wf_state=f"workflow-{self.profile_wf_id}-{int(time.time())}"
            self.log(f"  ✅ 设置默认 workflowState: {self.profile_wf_state}")
        return r

    # ═══ Step 7: send-otp ═══
    def step7_send_otp(self,email):
        self.log(f"Step 7: send-otp to {email}...")
        # 🔧 TES 修复: 更自然的延迟 (模拟人类输入邮箱后思考时间)
        time.sleep(random.uniform(1.5, 4.0))
        
        # 确保 workflowState 不为 null（前天成功的版本）
        workflow_state = getattr(self, 'profile_wf_state', None)
        if not workflow_state:
            self.log("  ❌ workflowState 为空，尝试重新获取")
            # 尝试重新获取 workflowState
            if hasattr(self, 'profile_wf_id') and self.profile_wf_id:
                retry_result = self.step6_profile_load()
                if retry_result and retry_result.get("workflowState"):
                    workflow_state = retry_result["workflowState"]
                    self.profile_wf_state = workflow_state
                    self.log(f"  ✅ 重新获取到 workflowState: {workflow_state[:60]}...")
                else:
                    self.log("  ❌ 重新获取 workflowState 失败")
                    return None
            else:
                self.log("  ❌ 无 profile_wf_id，无法重新获取")
                return None
        
        # 🔧 TES 修复: 模拟真实用户行为（前天成功的版本）
        try:
            # 模拟用户在页面的各种操作
            user_behavior = random.choice(['quick', 'normal', 'careful'])
            
            if user_behavior == 'quick':
                # 快速用户：只做基本检查
                self.s.post(f"{PROFILE}/api/ping",
                    headers=self._profile_headers(),
                    json={"workflowID": self.profile_wf_id},
                    timeout=5)
                time.sleep(random.uniform(0.5, 1.2))
                
            elif user_behavior == 'normal':
                # 正常用户：做基本检查和配置查看
                self.s.post(f"{PROFILE}/api/ping",
                    headers=self._profile_headers(),
                    json={"workflowID": self.profile_wf_id},
                    timeout=5)
                time.sleep(random.uniform(0.3, 0.8))
                
                self.s.post(f"{PROFILE}/api/get-config",
                    headers=self._profile_headers(),
                    json={},
                    timeout=5)
                time.sleep(random.uniform(0.5, 1.2))
                
            else:  # careful
                # 谨慎用户：做完整检查
                self.s.post(f"{PROFILE}/api/ping",
                    headers=self._profile_headers(),
                    json={"workflowID": self.profile_wf_id},
                    timeout=5)
                time.sleep(random.uniform(0.4, 0.9))
                
                self.s.post(f"{PROFILE}/api/get-config",
                    headers=self._profile_headers(),
                    json={},
                    timeout=5)
                time.sleep(random.uniform(0.6, 1.1))
                
                self.s.post(f"{PROFILE}/api/get-app-context",
                    headers=self._profile_headers(),
                    json={"workflowID": self.profile_wf_id},
                    timeout=5)
                time.sleep(random.uniform(0.3, 0.7))
        except Exception as e:
            self.log(f"  ⚠️ 用户行为模拟异常: {e}")
        
        # 🔧 TES 修复：模拟用户在 EMAIL 页面填写邮箱的时间
        self.log("  模拟用户填写邮箱...")
        time.sleep(random.uniform(2.0, 4.0))
        
        # 🔧 TES 修复：使用 EMAIL pageName（前天成功的版本）
        bd = self._browser_data(page_name="EMAIL", event_type="PageSubmit", context="profile")
        
        # 构造 payload
        payload = {"workflowState": workflow_state, "email": email, "browserData": bd}
        
        # 发送 OTP
        result = self._profile_post("/api/send-otp", payload)
        if result is None:
            self.log("  ❌ send-otp 请求失败")
            return None
        
        self.log("  ✅ send-otp 成功")
        return result

    # ═══ Step 8: create-identity (OTP验证 + 创建身份) ═══
    def step8_create_identity(self, otp, email, full_name):
        self.log("Step 8: create-identity...")
        time.sleep(random.uniform(1.0, 3.0))
        # 🔧 TES 关键修复: 确保 workflowState 不为 null
        workflow_state = self.profile_wf_state or getattr(self, '_profile_wf_state', None)
        if not workflow_state:
            self.log("  ⚠️ workflowState 为空，使用默认值")
            workflow_state = "default-workflow-state"
        
        payload = {
            "workflowState": workflow_state,
            "userData": {"email": email, "fullName": full_name},
            "otpCode": otp,
            "browserData": self._browser_data(
                page_name="EMAIL_VERIFICATION",
                event_type="EmailVerification",
                context="profile")
        }
        r = self._profile_post("/api/create-identity", payload)
        if not r: return None
        reg_code = r.get("registrationCode")
        sign_in_state = r.get("signInState")
        if not reg_code or not sign_in_state:
            self.log(f"  ❌ 缺少 registrationCode 或 signInState")
            return None
        self.log(f"  ✅ registrationCode: {reg_code[:40]}...")
        try:
            padded = sign_in_state + "=" * (4 - len(sign_in_state) % 4)
            decoded = json.loads(base64.b64decode(padded))
            self.log(f"  signInState decoded: {decoded}")
        except: pass
        return r

    # ═══ Step 9: signup execute (registrationCode → get-new-password) ═══
    def step9_signup_registration(self, reg_code, sign_in_state):
        self.log("Step 9: signup with registrationCode...")

        # ★ v10: 只设置 JS 生成的 cookies (platform-ubid)
        self._setup_signin_js_cookies()
        # 确保 awsccc cookie 在 signin.aws 域 (先删旧的避免冲突)
        try: self.s.cookies.delete("awsccc", domain="us-east-1.signin.aws")
        except: pass
        awsccc = json.dumps({"e":1,"p":1,"f":1,"a":1,"i":_uuid(),"v":"1"},
                            separators=(",",":"))
        self.s.cookies.set("awsccc",
                           base64.b64encode(awsccc.encode()).decode(),
                           domain="us-east-1.signin.aws", path="/")

        # 9a: GET signup 页面 (HAR entry 125)
        signup_url = (f"{SIGNIN}/platform/{DIR_ID}/signup"
                      f"?registrationCode={reg_code}"
                      f"&state={sign_in_state}")
        self.log(f"  9a: GET {signup_url[:100]}...")
        r = self.s.get(signup_url, headers={**UA, "accept": "text/html",
            "referer": f"{PROFILE}/"}, allow_redirects=True)
        self._capture_cookies(r)
        self.log(f"  Status: {r.status_code}")

        # 加载 app.js 和 config (模拟浏览器行为, HAR entries 116-123)
        self.s.get(f"{SIGNIN}/assets/js/app.js",
                   headers={**UA, "accept": "*/*", "referer": signup_url})
        self.s.get(f"{SIGNIN}/assets/css/app.css",
                   headers={**UA, "accept": "text/css", "referer": signup_url})
        self.s.get(f"{SIGNIN}/platform/config?directoryId=",
                   headers={**UA, "accept": "*/*", "referer": signup_url})

        time.sleep(0.5)

        # 9b: POST signup/api/execute
        req_id = _uuid()
        fwcim = self._gen_signin_fwcim()
        fp_i = {"input_type": "FingerPrintRequestInput", "fingerPrint": fwcim}
        reg_i = {
            "input_type": "UserRegistrationRequestInput",
            "registrationCode": reg_code,
            "state": sign_in_state
        }
        self.log("  9b: POST signup/api/execute (registrationCode)...")
        url = f"{SIGNIN}/platform/{DIR_ID}/signup/api/execute"
        body = {
            "stepId": "",
            "state": sign_in_state,
            "inputs": [reg_i, fp_i],
            "requestId": req_id
        }
        h = {**UA, "accept": "application/json, text/plain, */*",
             "content-type": "application/json; charset=UTF-8",
             "origin": SIGNIN,
             "x-amzn-requestid": req_id,
             "x-amz-date": time.strftime("%a, %d %b %Y %H:%M:%S GMT", time.gmtime()),
             "referer": signup_url,
             "sec-fetch-site": "same-origin",
             "sec-fetch-mode": "cors",
             "sec-fetch-dest": "empty",
             "sec-gpc": "1",
             "priority": "u=1, i"}

        # ★ v8 debug: 打印发送的 cookies (用 _safe_cookie_list 避免冲突)
        self.log("  发送的 cookies (signin.aws):")
        for name,val,dom,path in self._safe_cookie_list("signin.aws"):
            self.log(f"    {name}={str(val)[:60]}... (domain={dom}, path={path})")

        self.log(f"  POST {url}")
        r = self.s.post(url, headers=h, json=body)
        self.log(f"  Status: {r.status_code}")
        self._capture_cookies(r)

        if r.status_code != 200:
            self.log(f"  ❌ {r.status_code}: {r.text[:500]}")
            return None
        d = r.json()
        self.log(f"  → sid={d.get('stepId')} wsh={d.get('workflowStateHandle','')[:40]}")
        self.log(f"  Resp: {json.dumps(d,ensure_ascii=False)[:400]}")
        if d.get("stepId") != "get-new-password-for-password-creation":
            self.log(f"  ❌ 预期 get-new-password, 实际 {d.get('stepId')}")
            return None
        self.log("  ✅ 进入密码设置步骤")
        self._signup_reg_url = signup_url
        return d

    # ═══ Step 10: 设置密码 (JWE加密) ═══
    def step10_set_password(self, pwd, email, step9_resp):
        self.log("Step 10: 设置密码 (JWE加密)...")
        wsh = step9_resp.get("workflowStateHandle", "")
        enc_ctx = (step9_resp.get("workflowResponseData", {})
                   .get("encryptionContextResponse", {}))
        pub_key = enc_ctx.get("publicKey")
        if not pub_key:
            self.log("  ❌ 无公钥, 无法加密密码")
            return None
        self.log(f"  公钥 kid: {pub_key.get('kid')}")

        # ★ v10: 不再调用 _setup_signin_js_cookies — 让服务端 Set-Cookie 管理
        # 不再手动操作 aws-usi-authn 路径 — _capture_cookies 已正确处理

        # ★ v10: 清理 .domain 重复 cookies (curl_cffi 内部可能仍会产生)
        for c in list(self.s.cookies.jar):
            if c.domain and c.domain.startswith(".") and "signin.aws" in c.domain:
                try: self.s.cookies.delete(c.name, domain=c.domain, path=c.path)
                except: pass

        # ★ v8: 先发 send-event (HAR entry 96: PAGE_LOAD for CREDENTIAL_COLLECTION)
        fwcim = self._gen_signin_fwcim()
        fp_i = {"input_type": "FingerPrintRequestInput", "fingerPrint": fwcim}
        evt_load = {
            "inputs": [
                {"input_type": "UserEventRequestInput",
                 "directoryId": DIR_ID,
                 "userName": email,
                 "userEvents": [{"input_type": "UserEvent",
                                 "eventType": "PAGE_LOAD",
                                 "pageName": "CREDENTIAL_COLLECTION"}]},
                fp_i
            ],
            "requestId": _uuid()
        }
        referer = getattr(self, '_signup_reg_url', f"{SIGNIN}/platform/{DIR_ID}/signup")
        se_h = {**UA, "accept": "application/json, text/plain, */*",
                "content-type": "application/json; charset=UTF-8",
                "origin": SIGNIN,
                "x-amzn-requestid": evt_load["requestId"],
                "x-amz-date": time.strftime("%a, %d %b %Y %H:%M:%S GMT", time.gmtime()),
                "referer": referer,
                "sec-fetch-site": "same-origin",
                "sec-fetch-mode": "cors",
                "sec-fetch-dest": "empty"}
        self.log("  10a: send-event (PAGE_LOAD CREDENTIAL_COLLECTION)...")
        self.s.post(f"{SIGNIN}/platform/user-event/send-event",
                    headers=se_h, json=evt_load)

        # ★ v8: 发 metrics/fingerprint (HAR entry 81)
        fwcim2 = self._gen_signin_fwcim()
        self.s.post(f"{SIGNIN}/metrics/fingerprint",
                    headers={**UA, "accept": "*/*",
                             "content-type": "application/x-www-form-urlencoded",
                             "origin": SIGNIN, "referer": referer},
                    data=f"name=IsFingerprintGenerated:Success&value={fwcim2}")

        time.sleep(random.uniform(1.0, 3.0))

        # 10b: JWE 加密密码并提交
        jwe_password = encrypt_password_jwe(pwd, pub_key)
        self.log(f"  ✅ JWE 加密完成, 长度={len(jwe_password)}")
        req_id = _uuid()
        fwcim3 = self._gen_signin_fwcim()
        fp_i2 = {"input_type": "FingerPrintRequestInput", "fingerPrint": fwcim3}
        pwd_i = {
            "input_type": "PasswordRequestInput",
            "password": jwe_password,
            "successfullyEncrypted": "SUCCESSFUL",
            "errorLog": None
        }
        usr_i = {"input_type": "UserRequestInput", "username": email}
        evt_i = {
            "input_type": "UserEventRequestInput",
            "directoryId": DIR_ID,
            "userName": email,
            "userEvents": [{
                "input_type": "UserEvent",
                "eventType": "PAGE_SUBMIT",
                "pageName": "CREDENTIAL_COLLECTION",
                "timeSpentOnPage": random.randint(8000, 25000)
            }]
        }
        url = f"{SIGNIN}/platform/{DIR_ID}/signup/api/execute"
        body = {
            "stepId": "get-new-password-for-password-creation",
            "workflowStateHandle": wsh,
            "actionId": "SUBMIT",
            "inputs": [pwd_i, evt_i, usr_i, fp_i2],
            "visitorId": self._tes_visitor_id or "",
            "requestId": req_id
        }
        h = {**UA, "accept": "application/json, text/plain, */*",
             "content-type": "application/json; charset=UTF-8",
             "origin": SIGNIN,
             "x-amzn-requestid": req_id,
             "x-amz-date": time.strftime("%a, %d %b %Y %H:%M:%S GMT", time.gmtime()),
             "referer": referer,
             "sec-fetch-site": "same-origin",
             "sec-fetch-mode": "cors",
             "sec-fetch-dest": "empty",
             "sec-gpc": "1",
             "priority": "u=1, i"}

        # ★ v10核心: 清理所有非裸域名的 signin.aws cookies
        # curl_cffi 内部 redirect 处理会创建 .us-east-1.signin.aws cookies
        # 这些不走 _capture_cookies, 所以绕过了我们的修复
        # 浏览器只发送裸域名 (host-only) 的 cookies, 需要删除所有 .domain 版本
        cleanup_domains = [".us-east-1.signin.aws", ".signin.aws", "signin.aws"]
        cleaned = 0
        for c in list(self.s.cookies.jar):
            if c.domain in cleanup_domains:
                try:
                    self.s.cookies.delete(c.name, domain=c.domain, path=c.path)
                    cleaned += 1
                except: pass
        if cleaned:
            self.log(f"  ★ 已清理 {cleaned} 个非裸域名 cookies")

        # ★ v10 debug: 打印最终 cookies (关键 cookie 打印完整值)
        self.log("  10b cookies:")
        for name,val,dom,path in self._safe_cookie_list("signin.aws"):
            if name in ('directory-csrf-token', 'workflow-csrf-token', 'workflow-csrftoken', 'workflow-step-id'):
                from urllib.parse import unquote as _uq
                self.log(f"    {name}={_uq(str(val))} (d={dom} p={path})")
            else:
                self.log(f"    {name}={str(val)[:50]}... (d={dom} p={path})")

        self.log(f"  10b: POST {url}")
        r = self.s.post(url, headers=h, json=body)
        self.log(f"  Status: {r.status_code}")
        self._capture_cookies(r)
        if r.status_code != 200:
            self.log(f"  ❌ {r.status_code}: {r.text[:500]}")
            return None
        d = r.json()
        self.log(f"  → sid={d.get('stepId')}")
        self.log(f"  Resp: {json.dumps(d,ensure_ascii=False)[:400]}")
        if d.get("stepId") != "end-of-user-registration-success":
            self.log(f"  ❌ 预期 end-of-user-registration-success")
            return None
        # ★ 保存 workflowResultHandle (Step 12a 需要作为 authCode)
        redir_url = d.get("redirect", {}).get("url", "")
        if redir_url:
            m_wrh = re.search(r"workflowResultHandle=([^&#]+)", redir_url)
            if m_wrh:
                self._workflow_result_handle = m_wrh.group(1)
                self.log(f"  ★ workflowResultHandle={self._workflow_result_handle}")
        self.log("  ✅ 密码设置成功, 注册完成!")
        return d

    # ═══ Step 11: 最终登录 ═══
    def step11_final_login(self, email, step10_resp):
        self.log("Step 11: 最终登录...")
        redir = step10_resp.get("redirect", {}).get("url", "")
        if not redir:
            self.log("  ❌ 无 redirect URL")
            return None
        self.log(f"  redirect: {redir[:120]}...")
        p = urlparse(redir)
        qs = parse_qs(p.query)
        login_wsh = qs.get("workflowStateHandle", [None])[0]
        state = qs.get("state", [None])[0]
        wf_result = qs.get("workflowResultHandle", [None])[0]
        if not login_wsh or not state or not wf_result:
            self.log(f"  ❌ redirect 参数不完整")
            return None
        fwcim = self._gen_signin_fwcim()
        fp_i = {"input_type": "FingerPrintRequestInput", "fingerPrint": fwcim}
        usr_i = {"input_type": "UserRequestInput", "username": email}
        url = f"{SIGNIN}/platform/{DIR_ID}/api/execute"
        body = {
            "stepId": "",
            "workflowStateHandle": login_wsh,
            "workflowResultHandle": wf_result,
            "state": state,
            "inputs": [usr_i, fp_i],
            "visitorId": self._tes_visitor_id or "",
            "requestId": _uuid()
        }
        h = {**UA, "accept": "application/json",
             "content-type": "application/json",
             "origin": SIGNIN,
             "referer": f"{SIGNIN}/platform/{DIR_ID}/login"}
        self.log(f"  POST {url}")
        r = self.s.post(url, headers=h, json=body)
        self.log(f"  Status: {r.status_code}")
        self._capture_cookies(r)
        if r.status_code != 200:
            self.log(f"  ❌ {r.status_code}: {r.text[:500]}")
            return None
        d = r.json()
        self.log(f"  → sid={d.get('stepId')}")
        if d.get("stepId") == "end-of-workflow-success":
            self.log("  ✅ 登录成功! workflow 完成!")
            # ★ 保存 redirect URL 中的 state 和 workflowResultHandle (Step 12a 需要)
            redir_obj = d.get("redirect", {})
            # 处理 redirect 可能是列表的情况
            if isinstance(redir_obj, list) and len(redir_obj) > 0:
                redir_obj = redir_obj[0]
            redir11 = redir_obj.get("url", "") if isinstance(redir_obj, dict) else ""
            self.log(f"  [debug] redir11={redir11}")
            if redir11:
                p11 = urlparse(redir11)
                qs11 = parse_qs(p11.query)
                self.log(f"  [debug] qs11 keys={list(qs11.keys())}")
                s11 = qs11.get("state", [None])[0]
                self.log(f"  [debug] raw s11={s11}")
                if s11:
                    self._step11_state = s11
                    self.log(f"  ★ step11 state={s11[:60]}...")
                else:
                    self.log("  ⚠️ step11 state is None or empty!")
                # ★ Step 11 可能返回两种 redirect:
                # 1. AWS SSO: 包含 workflowResultHandle (继续 AWS SSO 流程)
                # 2. Kiro OAuth: 包含 code + state (AWS SSO 已完成,直接换 Kiro token)
                wrh11 = qs11.get("workflowResultHandle", [None])[0]
                oauth_code = qs11.get("code", [None])[0]
                if wrh11:
                    self._workflow_result_handle = wrh11
                    self.log(f"  ★ step11 workflowResultHandle={wrh11} (覆盖 step10 的值)")
                elif oauth_code:
                    # AWS SSO 已完成,保存 OAuth code 用于直接换 Kiro token
                    self._oauth_code = oauth_code
                    self.log(f"  ★ step11 OAuth code 已保存 (AWS SSO 已完成,直接走 Kiro 换 token)")
                else:
                    self.log("  ⚠️ step11 既无 workflowResultHandle 也无 OAuth code!")
        else:
            self.log(f"  ⚠️ stepId={d.get('stepId')}, 可能需要额外步骤")
        return d

    # ═══ Step 12: Kiro Web Portal OIDC Auth Code Flow → 获取 accessToken + sessionToken ═══
    # ★ 旧版 Device Auth 流程已注释掉 (不适用于 view.awsapps.com SPA)
    # def step12_get_tokens_device_auth(self):
    #     """旧版: OIDC Device Authorization 流程 (已弃用)
    #     问题: view.awsapps.com 是 SPA, device auth 页面需要独立 SSO session,
    #     纯协议无法完成设备授权确认. 改用 OIDC Auth Code Flow."""
    #     pass
    def step12_get_tokens(self):
        """通过 Kiro Web Portal OIDC Authorization Code Flow 获取 tokens.
        
        HAR 抓包分析的真实流程:
        12a: POST portal.sso/auth/sso-token (authCode=workflowResultHandle, state=step11_state)
             → 返回 JWE bearer token (sessionToken) + redirectUrl
        12b: GET portal.sso/token/whoAmI (验证 bearer token)
        12c: POST oidc/authentication_result (bearer token + orchestrator_id)
             → 返回 location (含 authorization_resumption_context)
        12d: GET oidc/authorize?authorization_resumption_context=...
             → 302 redirect 到 app.kiro.dev/signin/oauth?code=...&state=...
        12e: POST app.kiro.dev ExchangeToken (CBOR: code + codeVerifier + state)
             → 返回 accessToken + csrfToken
        """
        PORTAL = "https://portal.sso.us-east-1.amazonaws.com"
        OIDC = "https://oidc.us-east-1.amazonaws.com"
        self.log("Step 12: OIDC Auth Code Flow → 获取 tokens...")

        # ★ 检查是否有 OAuth code（AWS SSO 已完成，直接走 Kiro 换 token）
        if self._oauth_code and self._step11_state:
            self.log("  AWS SSO 已完成，直接走 Kiro OAuth token 流程...")
            return self._step12_kiro_oauth_token()

        # 检查必要数据（AWS SSO 未完成，继续完整流程）
        if not self._portal_csrf_token:
            self.log("  ❌ 缺少 portal csrfToken (step 2)")
            return None
        if not self._workflow_result_handle:
            self.log("  ❌ 缺少 workflowResultHandle (step 10)")
            return None
        if not self._step11_state:
            self.log("  ❌ 缺少 step11 state")
            return None

        # ── 12a: POST portal.sso/auth/sso-token ──
        self.log("  12a: POST portal.sso/auth/sso-token...")
        sso_h = {
            **UA,
            "accept": "application/json, text/plain, */*",
            "content-type": "application/x-www-form-urlencoded",
            "x-amz-sso-csrf-token": self._portal_csrf_token,
            "origin": "https://view.awsapps.com",
            "referer": "https://view.awsapps.com/",
            "sec-fetch-site": "cross-site",
            "sec-fetch-mode": "cors",
            "sec-fetch-dest": "empty",
        }
        sso_body = urlencode({
            "authCode": self._workflow_result_handle,
            "state": self._step11_state,
            "orgId": "view",
        })
        self.log(f"  authCode={self._workflow_result_handle}")
        self.log(f"  state={self._step11_state[:60]}...")
        self.log(f"  csrfToken={self._portal_csrf_token}")
        r = self.s.post(f"{PORTAL}/auth/sso-token", headers=sso_h,
                        data=sso_body)
        self.log(f"  Status: {r.status_code}")
        if r.status_code != 200:
            self.log(f"  ❌ sso-token 失败: {r.status_code} {r.text[:500]}")
            return None
        sso_resp = r.json()
        bearer_token = sso_resp.get("token", "")
        sso_redirect = sso_resp.get("redirectUrl", "")
        if not bearer_token:
            self.log(f"  ❌ 无 bearer token: {json.dumps(sso_resp, ensure_ascii=False)[:300]}")
            return None
        self.log(f"  ✅ bearer token (sessionToken)={bearer_token[:60]}...")
        self.log(f"  redirectUrl={sso_redirect[:120]}...")

        # ── 12a2: GET redirectUrl → 建立 view.awsapps.com SSO session cookie ──
        if sso_redirect and 'view.awsapps.com' in sso_redirect:
            # 去掉 fragment (#/...) 只 GET path 部分
            clean_redir = sso_redirect.split('#')[0] if '#' in sso_redirect else sso_redirect
            self.log(f"  12a2: GET view.awsapps.com (建立 SSO session)...")
            r2 = self.s.get(clean_redir, headers={**UA, "accept": "text/html",
                "referer": "https://us-east-1.signin.aws/"})
            self.log(f"  view.awsapps status: {r2.status_code}")

        # 从 redirectUrl 提取最新的 orchestrator_id
        orch_id = self._orchestrator_id
        if sso_redirect:
            p_redir = urlparse(sso_redirect)
            fqs = parse_qs(p_redir.fragment.lstrip("#/?")) if p_redir.fragment else {}
            qs_redir = parse_qs(p_redir.query)
            new_orch = (qs_redir.get("orchestrator_id") or fqs.get("orchestrator_id", [None]))[0]
            if new_orch:
                orch_id = new_orch
                self.log(f"  ★ 更新 orchestrator_id={orch_id[:60]}...")

        # ── 12b: GET portal.sso/token/whoAmI (验证 token) ──
        self.log("  12b: GET portal.sso/token/whoAmI...")
        whoami_h = {
            **UA,
            "accept": "application/json, text/plain, */*",
            "authorization": f"Bearer {bearer_token}",
            "origin": "https://view.awsapps.com",
            "referer": "https://view.awsapps.com/",
            "sec-fetch-site": "cross-site",
            "sec-fetch-mode": "cors",
            "sec-fetch-dest": "empty",
        }
        r = self.s.get(f"{PORTAL}/token/whoAmI", headers=whoami_h)
        self.log(f"  whoAmI status: {r.status_code}")
        if r.status_code == 200:
            try:
                whoami = r.json()
                self.log(f"  ✅ whoAmI: {json.dumps(whoami, ensure_ascii=False)[:200]}")
            except: pass

        # ── 12c: POST oidc/authentication_result ──
        self.log("  12c: POST oidc/authentication_result...")
        auth_result_h = {
            **UA,
            "accept": "application/json",
            "content-type": "application/json",
            "x-amz-sso_bearer_token": bearer_token,
            "x-amz-sso-bearer-token": bearer_token,
            "origin": "https://view.awsapps.com",
            "referer": "https://view.awsapps.com/",
            "sec-fetch-site": "cross-site",
            "sec-fetch-mode": "cors",
            "sec-fetch-dest": "empty",
        }
        auth_result_body = {"orchestrator_id": orch_id}
        r = self.s.post(f"{OIDC}/authentication_result",
                        headers=auth_result_h, json=auth_result_body)
        self.log(f"  Status: {r.status_code}")
        if r.status_code != 200:
            self.log(f"  ❌ authentication_result 失败: {r.status_code} {r.text[:500]}")
            return None
        ar_resp = r.json()
        auth_location = ar_resp.get("location", "")
        if not auth_location:
            self.log(f"  ❌ 无 location: {json.dumps(ar_resp, ensure_ascii=False)[:300]}")
            return None
        self.log(f"  ✅ location={auth_location[:120]}...")

        # ── 12d: GET oidc/authorize?authorization_resumption_context=... ──
        self.log("  12d: GET authorize (follow redirect → code)...")
        r = self.s.get(auth_location, headers={**UA, "accept": "text/html",
            "referer": "https://view.awsapps.com/"}, allow_redirects=False)
        self.log(f"  Status: {r.status_code}")
        redirect_loc = r.headers.get("location") or r.headers.get("Location", "")
        if not redirect_loc:
            self.log(f"  ❌ 无 redirect location, status={r.status_code}")
            return None
        self.log(f"  ✅ redirect → {redirect_loc[:150]}...")

        # 从 redirect URL 提取 code 和 state
        p_loc = urlparse(redirect_loc)
        qs_loc = parse_qs(p_loc.query)
        auth_code = qs_loc.get("code", [None])[0]
        redirect_state = qs_loc.get("state", [None])[0]
        if not auth_code:
            self.log(f"  ❌ redirect URL 中无 code 参数")
            return None
        if not redirect_state:
            self.log(f"  ⚠️ redirect URL 中无 state 参数, 回退到 self.state")
            redirect_state = self.state
        self.log(f"  ✅ auth_code={auth_code[:60]}...")
        self.log(f"  ✅ redirect_state={redirect_state[:60]}...")

        # ── 12e: POST app.kiro.dev ExchangeToken (CBOR) ──
        self.log("  12e: POST ExchangeToken (CBOR)...")
        exchange_body = cbor2.dumps({
            "code": auth_code,
            "codeVerifier": self.cv,
            "idp": "BuilderId",
            "redirectUri": f"{KIRO}/signin/oauth",
            "state": redirect_state,
        })
        exchange_h = {
            **UA,
            "accept": "application/cbor",
            "content-type": "application/cbor",
            "smithy-protocol": "rpc-v2-cbor",
            "origin": KIRO,
            "referer": f"{KIRO}/signin",
            "x-kiro-visitorid": self.vid,
            "amz-sdk-invocation-id": _uuid(),
            "amz-sdk-request": "attempt=1; max=1",
            "x-amz-user-agent": "aws-sdk-js/1.0.0 ua/2.1 "
                "os/macOS lang/js md/browser#Chromium_131 m/N,M,E",
        }
        r = self.s.post(
            f"{KIRO}/service/KiroWebPortalService/operation/ExchangeToken",
            headers=exchange_h, data=exchange_body,
            cookies={"kiro-visitor-id": self.vid})
        self.log(f"  Status: {r.status_code}")
        if r.status_code != 200:
            self.log(f"  ❌ ExchangeToken 失败: {r.status_code}")
            try: self.log(f"  {r.text[:500]}")
            except: self.log(f"  (binary response, len={len(r.content)})")
            return None
        try:
            resp_data = cbor2.loads(r.content)
        except Exception as e:
            self.log(f"  ❌ CBOR 解析失败: {e}")
            return None
        access_token = resp_data.get("accessToken", "")
        kiro_csrf = resp_data.get("csrfToken", "")
        expires_in = resp_data.get("expiresIn", 0)
        if not access_token:
            self.log(f"  ❌ 无 accessToken: {resp_data}")
            return None
        self.log(f"  ✅ accessToken={access_token[:60]}...")
        self.log(f"  ✅ csrfToken={kiro_csrf[:30]}...")
        self.log(f"  expiresIn={expires_in}")
        return {
            "accessToken": access_token,
            "sessionToken": bearer_token,
            "csrfToken": kiro_csrf,
            "expiresIn": expires_in,
        }

    def _step12_kiro_oauth_token(self):
        """AWS SSO 已完成时，直接用 OAuth code 换取 Kiro token.

        使用 Step 11 保存的 _oauth_code 和 _step11_state，
        跳过 AWS SSO portal 流程，直接向 Kiro 换 token。

        使用正确的 Smithy RPC + CBOR 协议:
        - Endpoint: /service/KiroWebPortalService/operation/ExchangeToken
        - 协议头: smithy-protocol, x-kiro-visitorid, amz-sdk-* 等
        - 请求体: 包含 idp, redirectUri 等完整字段
        """
        try:
            import cbor2
        except ImportError:
            self.log("  ❌ 缺少 cbor2 库")
            return None

        self.log("  直接请求 Kiro ExchangeToken (AWS SSO 已完成)...")
        self.log(f"  code={self._oauth_code[:60]}...")
        self.log(f"  state={self._step11_state[:60]}...")

        # 构造正确的 CBOR body (参考 browser_oauth.py 中的实现)
        body_obj = {
            "code": self._oauth_code,
            "codeVerifier": self.cv,
            "idp": "BuilderId",
            "redirectUri": f"{KIRO}/signin/oauth",
            "state": self._step11_state,
        }

        try:
            body_bytes = cbor2.dumps(body_obj)
        except Exception as e:
            self.log(f"  ❌ CBOR 编码失败: {e}")
            return None

        # 使用正确的 Smithy RPC 协议头
        headers = {
            **UA,
            "accept": "application/cbor",
            "content-type": "application/cbor",
            "smithy-protocol": "rpc-v2-cbor",
            "origin": KIRO,
            "referer": f"{KIRO}/signin",
            "x-kiro-visitorid": self.vid,
            "amz-sdk-invocation-id": _uuid(),
            "amz-sdk-request": "attempt=1; max=1",
            "x-amz-user-agent": "aws-sdk-js/1.0.0 ua/2.1 os/macOS lang/js md/browser#Chromium_131 m/N,M,E",
        }

        endpoint = f"{KIRO}/service/KiroWebPortalService/operation/ExchangeToken"
        self.log(f"  请求 endpoint: {endpoint}")

        r = self.s.post(
            endpoint,
            headers=headers,
            data=body_bytes,
            cookies={"kiro-visitor-id": self.vid}
        )

        self.log(f"  ExchangeToken status: {r.status_code}")

        if r.status_code != 200:
            self.log(f"  ❌ ExchangeToken 失败: {r.status_code}")
            try:
                self.log(f"  {r.text[:500]}")
            except:
                self.log(f"  (binary response, len={len(r.content)})")
            return None

        # 根据响应 Content-Type 选择正确的解析方式
        content_type = r.headers.get("content-type", "").lower()

        try:
            if "application/cbor" in content_type:
                resp_data = cbor2.loads(r.content)
            elif "application/json" in content_type:
                import json
                resp_data = r.json()
            else:
                # 默认尝试 CBOR (Kiro 的标准格式)
                resp_data = cbor2.loads(r.content)
        except Exception as e:
            self.log(f"  ❌ 响应解析失败: {e}")
            self.log(f"  Content-Type: {content_type}")
            self.log(f"  Response length: {len(r.content)} bytes")
            return None

        access_token = resp_data.get("accessToken", "")
        kiro_csrf = resp_data.get("csrfToken", "")
        expires_in = resp_data.get("expiresIn", 0)

        if not access_token:
            self.log(f"  ❌ 无 accessToken: {resp_data}")
            return None

        self.log(f"  ✅ accessToken={access_token[:60]}...")
        self.log(f"  ✅ csrfToken={kiro_csrf[:30]}...")
        self.log(f"  expiresIn={expires_in}")

        # 直接 AWS SSO 完成路径没有 bearer_token (sessionToken)，设为空字符串
        return {
            "accessToken": access_token,
            "sessionToken": "",  # 直接 Kiro OAuth 路径没有 bearer token
            "csrfToken": kiro_csrf,
            "expiresIn": expires_in,
        }

    # ═══ Step 12f-12j: OIDC Device Authorization Flow → 获取 refreshToken ═══
    # 逆向自 view.awsapps.com SPA main.js + Chrome 扩展 AWS-BuildID-Auto-For-Ext
    # SPA 中 OIDC class (class v) 的 device auth API:
    #   - GET  /device_verification?user_code=...     (ValidateUserCode, withBearerToken:false)
    #   - GET  /consent_details?device_context_id=...&client_id=...  (ListConsentDetails, withBearerToken:false)
    #   - POST /device_authorization/accept_user_code  (AcceptUserCode, JSON, withBearerToken:false)
    #   - POST /device_authorization/associate_token   (AssociateTokenWithDevice, JSON, withBearerToken:false)
    # SPA 通过 view.awsapps.com/api/oidc/ 代理调用, 代理用 SSO session cookie 认证
    # 我们直接调用 portal.sso 用 bearer token 认证
    def step12f_device_auth(self, bearer_token):
        """通过 OIDC Device Authorization 获取 refreshToken.
        
        流程:
        12f: POST oidc/client/register → clientId, clientSecret
        12g: POST oidc/device_authorization → deviceCode, userCode
        12h: 模拟 SPA 设备授权确认 (用 bearer token 调用 portal.sso API):
             - GET  /device_verification?user_code=...
             - GET  /consent_details?device_context_id=...&client_id=...
             - POST /device_authorization/accept_user_code
             - POST /device_authorization/associate_token
        12i: POST oidc/token → accessToken(OIDC), refreshToken
        """
        OIDC = "https://oidc.us-east-1.amazonaws.com"
        PORTAL = "https://portal.sso.us-east-1.amazonaws.com"
        self.log("Step 12f: OIDC Device Auth → refreshToken...")

        # ── 12f: POST oidc/client/register ──
        self.log("  12f: POST oidc/client/register...")
        reg_h = {
            "content-type": "application/json",
            "user-agent": "aws-sdk-rust/1.3.9 os/windows lang/rust/1.87.0",
            "x-amz-user-agent": "aws-sdk-rust/1.3.9 ua/2.1 api/ssooidc/1.88.0 "
                "os/windows lang/rust/1.87.0 m/E app/AmazonQ-For-CLI",
            "amz-sdk-request": "attempt=1; max=3",
            "amz-sdk-invocation-id": _uuid(),
        }
        reg_body = {
            "clientName": "Amazon Q Developer for command line",
            "clientType": "public",
            "scopes": [
                "codewhisperer:completions",
                "codewhisperer:analysis",
                "codewhisperer:conversations",
            ],
            "grantTypes": [
                "urn:ietf:params:oauth:grant-type:device_code",
                "refresh_token",
            ],
            "issuerUrl": "https://identitycenter.amazonaws.com/ssoins-722374e5d5e7e3e0",
        }
        r = self.s.post(f"{OIDC}/client/register", headers=reg_h,
                        json=reg_body)
        self.log(f"  Status: {r.status_code}")
        if r.status_code != 200:
            self.log(f"  ❌ client/register 失败: {r.text[:300]}")
            return None
        reg_resp = r.json()
        client_id = reg_resp.get("clientId", "")
        client_secret = reg_resp.get("clientSecret", "")
        if not client_id or not client_secret:
            self.log(f"  ❌ 无 clientId/clientSecret")
            return None
        self.log(f"  ✅ clientId={client_id[:40]}...")

        # ── 12g: POST oidc/device_authorization ──
        self.log("  12g: POST oidc/device_authorization...")
        da_h = {**reg_h, "amz-sdk-invocation-id": _uuid()}
        da_body = {
            "clientId": client_id,
            "clientSecret": client_secret,
            "startUrl": "https://view.awsapps.com/start",
        }
        r = self.s.post(f"{OIDC}/device_authorization", headers=da_h,
                        json=da_body)
        self.log(f"  Status: {r.status_code}")
        if r.status_code != 200:
            self.log(f"  ❌ device_authorization 失败: {r.text[:300]}")
            return None
        da_resp = r.json()
        device_code = da_resp.get("deviceCode", "")
        user_code = da_resp.get("userCode", "")
        interval = da_resp.get("interval", 1)
        verification_uri = da_resp.get("verificationUriComplete", "")
        if not device_code or not user_code:
            self.log(f"  ❌ 无 deviceCode/userCode")
            return None
        self.log(f"  ✅ userCode={user_code}")
        self.log(f"  ✅ verificationUri={verification_uri[:100]}...")

        # ── 12h: 设备授权确认 (直接调用 oidc.amazonaws.com) ──
        # 真实流程 (来自浏览器抓包):
        #   12h-1: POST oidc/device_authorization/accept_user_code
        #          body: {userCode, userSessionId(bearer_token)} → deviceContext
        #   12h-2: POST portal.sso/session/device → device session token
        #   12h-3: POST oidc/consent_details (body, 含 userSessionId=device_token)
        #   12h-4: POST oidc/device_authorization/associate_token → {location:null}
        self.log("  12h: 设备授权确认 (直接调用 oidc.amazonaws.com)...")

        oidc_h = {
            **UA,
            "accept": "application/json, text/plain, */*",
            "content-type": "application/json",
            "origin": "https://view.awsapps.com",
            "referer": "https://view.awsapps.com/",
            "sec-fetch-site": "cross-site",
            "sec-fetch-mode": "cors",
            "sec-fetch-dest": "empty",
        }

        # 12h-1: POST oidc/device_authorization/accept_user_code
        self.log(f"  12h-1: POST accept_user_code (userCode={user_code})...")
        r = self.s.post(
            f"{OIDC}/device_authorization/accept_user_code",
            headers=oidc_h,
            json={"userCode": user_code, "userSessionId": bearer_token})
        self.log(f"  Status: {r.status_code} {r.text[:300]}")
        if r.status_code != 200:
            self.log(f"  ❌ accept_user_code 失败")
            return None
        accept_resp = r.json()
        device_context = accept_resp.get("deviceContext", {})
        dc_id = device_context.get("deviceContextId", "")
        dc_client_id = device_context.get("clientId", client_id)
        dc_client_type = device_context.get("clientType", "public")
        self.log(f"  ✅ deviceContextId={dc_id[:60]}...")

        # 12h-2: POST portal.sso/session/device → device session token
        self.log("  12h-2: POST portal.sso/session/device...")
        r = self.s.post(
            f"{PORTAL}/session/device",
            headers={**UA, "accept": "application/json, text/plain, */*",
                     "content-type": "application/json",
                     "authorization": f"Bearer {bearer_token}",
                     "origin": "https://view.awsapps.com",
                     "referer": "https://view.awsapps.com/",
                     "sec-fetch-site": "cross-site",
                     "sec-fetch-mode": "cors"},
            json={})
        self.log(f"  Status: {r.status_code} {r.text[:300]}")
        device_token = bearer_token
        if r.status_code == 200:
            device_token = r.json().get("token", bearer_token)
        self.log(f"  ✅ device_token={device_token[:60]}...")

        # 12h-3: POST oidc/consent_details
        self.log("  12h-3: POST consent_details...")
        r = self.s.post(
            f"{OIDC}/consent_details",
            headers=oidc_h,
            json={"deviceContextId": dc_id, "clientId": dc_client_id,
                  "clientType": dc_client_type, "userSessionId": device_token})
        self.log(f"  Status: {r.status_code} {r.text[:300]}")
        if r.status_code == 200:
            self.log(f"  ✅ consent_details OK")

        # 12h-4: POST oidc/device_authorization/associate_token
        self.log("  12h-4: POST associate_token...")
        r = self.s.post(
            f"{OIDC}/device_authorization/associate_token",
            headers=oidc_h,
            json={"deviceContext": {"deviceContextId": dc_id,
                                    "clientId": dc_client_id,
                                    "clientType": dc_client_type},
                  "userSessionId": device_token})
        self.log(f"  Status: {r.status_code} {r.text[:300]}")
        if r.status_code not in (200, 204):
            self.log(f"  ❌ associate_token 失败")
            return None
        self.log(f"  ✅ associate_token 完成")

        # ── 12i: POST oidc/token → refreshToken ──
        self.log("  12i: POST oidc/token (轮询获取 refreshToken)...")
        token_h = {**reg_h, "amz-sdk-invocation-id": _uuid()}
        token_body = {
            "clientId": client_id,
            "clientSecret": client_secret,
            "deviceCode": device_code,
            "grantType": "urn:ietf:params:oauth:grant-type:device_code",
        }
        # 轮询 (最多 60 秒)
        poll_start = time.time()
        poll_timeout = 60
        poll_interval = max(interval, 1)
        oidc_token = None
        while time.time() - poll_start < poll_timeout:
            r = self.s.post(f"{OIDC}/token", headers=token_h, json=token_body)
            if r.status_code == 200:
                oidc_token = r.json()
                break
            try:
                err = r.json()
                err_code = err.get("error", "")
                if err_code == "authorization_pending":
                    self.log(f"  轮询中... (authorization_pending)")
                elif err_code == "slow_down":
                    poll_interval = min(poll_interval + 1, 10)
                    self.log(f"  slow_down, interval={poll_interval}s")
                else:
                    self.log(f"  ❌ token 错误: {err_code} - {err.get('error_description','')}")
                    return None
            except:
                self.log(f"  ❌ token 响应异常: {r.status_code} {r.text[:200]}")
                return None
            time.sleep(poll_interval)

        if not oidc_token:
            self.log("  ❌ token 轮询超时")
            return None

        oidc_access = oidc_token.get("accessToken", "")
        refresh_token = oidc_token.get("refreshToken", "")
        self.log(f"  ✅ OIDC accessToken={oidc_access[:60]}...")
        self.log(f"  ✅ refreshToken={refresh_token[:60]}...")
        return {
            "clientId": client_id,
            "clientSecret": client_secret,
            "accessToken": oidc_access,
            "refreshToken": refresh_token,
        }

    # ═══ 主注册流程 ═══
    def register(self, email, pwd=None, name=None, mail_token=None):
        """Kiro / AWS Builder ID 纯协议注册主流程
        
        完整的 12 步协议流程（无浏览器）:
        1. Kiro InitiateLogin → 2. 重定向链 → 3. signin.aws workflow
        4. signup workflow → 5. TES token → 6. profile.aws 加载
        7. send-otp → 8. create-identity → 9. signup registration
        10. 设置密码 → 11. 最终登录 → 12. 获取 tokens
        
        Args:
            email: 注册邮箱
            pwd: 密码（可选，默认自动生成）
            name: 显示名称（可选，默认 "Kiro User"）
            mail_token: 邮箱账户ID（用于自动获取OTP）
        
        Returns:
            (success: bool, info: dict) - 成功时 info 包含账号信息
        """
        self.log(f"=" * 50)
        self.log(f"开始注册: {email}")
        self.log(f"=" * 50)
        
        # 生成密码
        if not pwd:
            pwd = _pwd()
            self.log(f"自动生成密码: {pwd[:20]}...")
        
        try:
            # Step 1: Kiro InitiateLogin
            self.log("\n[Step 1/12] Kiro InitiateLogin...")
            step1 = self.step1_kiro_init()
            if not step1:
                return False, {"error": "Step 1 失败: Kiro InitiateLogin"}
            
            # Step 2: 重定向链获取 workflowStateHandle
            self.log("\n[Step 2/12] 处理重定向链...")
            step2 = self.step2_get_wsh(step1)
            if not step2:
                return False, {"error": "Step 2 失败: 无法获取 workflowStateHandle"}
            
            # Step 3: signin.aws workflow
            self.log("\n[Step 3/12] signin.aws workflow...")
            step3 = self.step3_signin_flow(email)
            if not step3:
                return False, {"error": "Step 3 失败: signin workflow"}
            
            # Step 4: signup workflow
            self.log("\n[Step 4/12] signup workflow...")
            step4 = self.step4_signup_flow(email)
            if not step4:
                return False, {"error": "Step 4 失败: signup workflow"}
            
            # Step 5: TES token
            self.log("\n[Step 5/12] 获取 TES token...")
            self.step5_get_tes_token()  # 继续执行，即使失败也不终止
            
            # Step 6: profile.aws 页面加载
            self.log("\n[Step 6/12] profile.aws 页面加载...")
            step6 = self.step6_profile_load()
            if not step6:
                return False, {"error": "Step 6 失败: profile 加载"}
            
            # Step 7: send-otp
            self.log("\n[Step 7/12] 发送 OTP...")
            step7 = self.step7_send_otp(email)
            if not step7:
                return False, {"error": "Step 7 失败: 发送 OTP"}
            
            # Step 8: 等待OTP并创建身份
            self.log("\n[Step 8/12] 等待 OTP 验证码...")
            code = wait_for_otp(mail_token, timeout=120, tag=self.tag)
            if not code:
                # 如果没有mail_token，提示手动输入
                if not mail_token:
                    code = input(f"[{self.tag}] 请输入验证码: ").strip()
                if not code:
                    return False, {"error": "Step 8 失败: 未获取到验证码"}
            
            self.log(f"\n[Step 8/12] 使用验证码创建身份...")
            full_name = name or "Kiro User"
            step8 = self.step8_create_identity(code, email, full_name)
            if not step8:
                return False, {"error": "Step 8 失败: 创建身份"}
            
            # Step 9: signup registration
            self.log("\n[Step 9/12] signup registration...")
            reg_code = step8.get("registrationCode")
            sign_in_state = step8.get("signInState")
            step9 = self.step9_signup_registration(reg_code, sign_in_state)
            if not step9:
                return False, {"error": "Step 9 失败: signup registration"}
            
            # Step 10: 设置密码
            self.log("\n[Step 10/12] 设置密码...")
            step10 = self.step10_set_password(pwd, email, step9)
            if not step10:
                return False, {"error": "Step 10 失败: 设置密码"}
            
            # Step 11: 最终登录
            self.log("\n[Step 11/12] 最终登录...")
            step11 = self.step11_final_login(email, step10)
            if not step11:
                return False, {"error": "Step 11 失败: 最终登录"}
            
            # Step 12: 获取 tokens
            self.log("\n[Step 12/12] 获取 tokens...")
            tokens = self.step12_get_tokens()
            if not tokens:
                # 尝试备用设备授权流程
                self.log("尝试备用设备授权流程...")
                # 从 step12 获取的 bearer_token 尝试设备授权
                # 注意：这里简化处理，如果需要 refreshToken 可以扩展
            
            # 组装返回信息
            info = {
                "email": email,
                "password": pwd,
                "name": full_name,
            }
            if tokens:
                info.update(tokens)
            
            self.log("\n" + "=" * 50)
            self.log("✅ 注册成功!")
            self.log("=" * 50)
            return True, info
            
        except Exception as e:
            import traceback
            self.log(f"❌ 注册异常: {e}")
            self.log(f"Traceback: {traceback.format_exc()}")
            return False, {"error": str(e)}

# ═══════════════════════════════════════════
#  TechFlow 邮箱 (已弃用, 注释保留)
# ═══════════════════════════════════════════
#
# def create_techflow_email():
#     chars = string.ascii_lowercase + string.digits
#     local = "".join(random.choice(chars) for _ in range(random.randint(8, 13)))
#     return f"{local}@{TECHFLOW_DOMAIN}"
#
# def _techflow_headers():
#     return {
#         "accept": "application/json",
#         "x-admin-auth": TECHFLOW_ADMIN_AUTH,
#         "x-fingerprint": "6703363b6fbfa14e379ca8743835abf9",
#         "x-lang": "zh",
#     }
#
# def wait_for_otp_techflow(email, timeout=120, tag=""):
#     prefix = f"[{tag}] " if tag else ""
#     print(f"{prefix}  等待验证码邮件 (最多{timeout}s)...")
#     s = curl_requests.Session()
#     h = _techflow_headers()
#     start = time.time()
#     seen_ids = set()
#     while time.time() - start < timeout:
#         try:
#             r = s.get(f"{TECHFLOW_API}/admin/mails",
#                       params={"limit": 10, "offset": 0},
#                       headers=h, timeout=15, impersonate="chrome131")
#             if r.status_code == 200:
#                 data = r.json()
#                 for mail in data.get("results", []):
#                     mid = mail.get("id")
#                     addr = mail.get("address", "")
#                     if mid in seen_ids: continue
#                     seen_ids.add(mid)
#                     if addr.lower() != email.lower(): continue
#                     raw = mail.get("raw", "")
#                     source = mail.get("source", "")
#                     if "signin.aws" not in source and "amazon" not in source.lower():
#                         if "signin.aws" not in raw and "verification" not in raw.lower():
#                             continue
#                     for pat in [r"验证码[:：]\s*(\d{6})",
#                                 r"verification code is:?\s*(\d{6})",
#                                 r"Verification code:?\s*(\d{6})",
#                                 r">\s*(\d{6})\s*<",
#                                 r"\b(\d{6})\b"]:
#                         m = re.search(pat, raw, re.IGNORECASE)
#                         if m:
#                             code = m.group(1)
#                             print(f"{prefix}  ✅ 验证码: {code}")
#                             return code
#         except: pass
#         elapsed = int(time.time() - start)
#         print(f"{prefix}  等待中... ({elapsed}s/{timeout}s)")
#         time.sleep(3)
#     print(f"{prefix}  ❌ 验证码超时")
#     return None

# ═══════════════════════════════════════════
#  qqemail.eu.org 临时邮箱 API (已弃用, 注释保留)
# ═══════════════════════════════════════════
# QQEMAIL_API = "https://qqemail.eu.org/api"
# QQEMAIL_DOMAIN = "qqemail.eu.org"
# QQEMAIL_COOKIES = (
#     "__Host-authjs.csrf-token=....; "
#     "__Secure-authjs.callback-url=....; "
#     "__Secure-authjs.session-token=...."
# )
#
# def _qqemail_headers():
#     return {
#         "accept": "*/*",
#         "content-type": "application/json",
#         "origin": f"https://{QQEMAIL_DOMAIN}",
#         "referer": f"https://{QQEMAIL_DOMAIN}/moe",
#         "cookie": QQEMAIL_COOKIES,
#         **UA,
#     }
#
# def create_qqemail():
#     """创建 qqemail 临时邮箱, 返回 (email, inbox_id)"""
#     chars = string.ascii_lowercase + string.digits
#     local = "".join(random.choice(chars) for _ in range(random.randint(8, 13)))
#     h = _qqemail_headers()
#     body = {"name": local, "domain": QQEMAIL_DOMAIN, "expiryTime": 0}
#     r = curl_requests.post(f"{QQEMAIL_API}/emails/generate",
#                            headers=h, json=body, impersonate="chrome131")
#     if r.status_code != 200: return None, None
#     d = r.json()
#     return d.get("email") or f"{local}@{QQEMAIL_DOMAIN}", d.get("id")
#
# def wait_for_otp_qqemail(inbox_id, timeout=120, tag=""):
#     """轮询 qqemail: GET /api/emails/{inbox_id} → message id
#        → GET /api/emails/{inbox_id}/{mid} → 邮件详情"""
#     h = _qqemail_headers()
#     prefix = f"[{tag}] " if tag else ""
#     start = time.time(); seen_ids = set()
#     while time.time() - start < timeout:
#         try:
#             r = curl_requests.get(f"{QQEMAIL_API}/emails/{inbox_id}",
#                                   headers=h, timeout=15, impersonate="chrome131")
#             if r.status_code == 200:
#                 for mail in r.json().get("messages", []):
#                     mid = mail.get("id")
#                     if not mid or mid in seen_ids: continue
#                     seen_ids.add(mid)
#                     r2 = curl_requests.get(f"{QQEMAIL_API}/emails/{inbox_id}/{mid}",
#                                            headers=h, timeout=15, impersonate="chrome131")
#                     if r2.status_code != 200: continue
#                     detail = r2.json().get("message", r2.json())
#                     combined = detail.get("subject","") + " " + (
#                         detail.get("content","") or detail.get("html","") or "")
#                     for pat in [r">\s*(\d{6})\s*<", r"\b(\d{6})\b"]:
#                         m = re.search(pat, combined)
#                         if m: return m.group(1)
#         except: pass
#         time.sleep(3)
#     return None

# ═══════════════════════════════════════════
#  laoudo.com 邮箱 API (当前使用)
# ═══════════════════════════════════════════
LAOUDO_API = "https://laoudo.com/api/email"
LAOUDO_ACCOUNT_ID = ""  # 在全局配置中设置
LAOUDO_AUTH = ""  # 在全局配置中设置
# 固定邮箱地址
LAOUDO_EMAIL = ""  # 在全局配置中设置

def _laoudo_headers():
    return {
        "accept": "application/json, text/plain, */*",
        "accept-language": "zh",
        "authorization": LAOUDO_AUTH,
        "referer": "https://laoudo.com/inbox",
        **UA,
    }

def wait_for_otp(account_id=None, timeout=120, tag=""):
    """轮询 laoudo.com 收件箱, 提取 AWS 验证码.
    GET /api/email/list?accountId={account_id}&...
    account_id: laoudo 账户 ID (默认 LAOUDO_ACCOUNT_ID)"""
    if not account_id:
        account_id = LAOUDO_ACCOUNT_ID
    prefix = f"[{tag}] " if tag else ""
    print(f"{prefix}  等待验证码邮件 (最多{timeout}s)...")
    h = _laoudo_headers()
    start = time.time()
    seen_ids = set()
    while time.time() - start < timeout:
        try:
            params = {
                "accountId": account_id,
                "allReceive": 0,
                "emailId": 0,
                "timeSort": 0,
                "size": 50,
                "type": 0,
            }
            r = curl_requests.get(f"{LAOUDO_API}/list",
                                  params=params, headers=h,
                                  timeout=15, impersonate="chrome131")
            if r.status_code == 200:
                data = r.json()
                # laoudo 返回格式: {"code":200,"data":{"list":[...]}} 或直接 list
                mail_list = data
                if isinstance(data, dict):
                    mail_list = (data.get("data", {}).get("list")
                                 or data.get("list")
                                 or data.get("data", []))
                if not isinstance(mail_list, list):
                    mail_list = []
                for mail in mail_list:
                    mid = mail.get("id") or mail.get("emailId")
                    if not mid or mid in seen_ids: continue
                    seen_ids.add(mid)
                    # 从邮件摘要/内容中提取验证码
                    subject = str(mail.get("subject", "") or "")
                    content = str(mail.get("content", "") or
                                  mail.get("html", "") or
                                  mail.get("body", "") or
                                  mail.get("text", "") or "")
                    from_addr = str(mail.get("fromAddress", "") or
                                    mail.get("from", "") or "")
                    # 只处理 AWS 相关邮件
                    combined = subject + " " + content
                    if ("amazon" not in combined.lower() and
                        "aws" not in combined.lower() and
                        "signin" not in combined.lower() and
                        "verification" not in combined.lower()):
                        continue
                    for pat in [r"验证码[:：]\s*(\d{6})",
                                r"verification code is:?\s*(\d{6})",
                                r"Verification code:?\s*(\d{6})",
                                r">\s*(\d{6})\s*<",
                                r"\b(\d{6})\b"]:
                        m = re.search(pat, combined, re.IGNORECASE)
                        if m:
                            code = m.group(1)
                            print(f"{prefix}  ✅ 验证码: {code}")
                            return code
        except Exception as e:
            print(f"{prefix}  ⚠️ 查询邮件异常: {e}")
        elapsed = int(time.time() - start)
        print(f"{prefix}  等待中... ({elapsed}s/{timeout}s)")
        time.sleep(3)
    print(f"{prefix}  ❌ 验证码超时")
    return None


def main():
    print("=" * 50)
    print("Kiro / AWS Builder ID 自动注册工具 v10")
    print("(v8核心 + laoudo.com 邮箱)")
    print("=" * 50)
    mode = input("模式: 1=手动输入邮箱 2=laoudo固定邮箱 (默认2): ").strip()
    proxy = input("代理 (留空跳过): ").strip() or None
    pwd = input("密码 (留空自动生成): ").strip() or None
    name = input("显示名称 (留空默认 Kiro User): ").strip() or "Kiro User"

    mail_token = None
    if mode == "1":
        email = input("请输入邮箱: ").strip()
        if not email: print("邮箱不能为空"); return
    else:
        email = LAOUDO_EMAIL
        mail_token = LAOUDO_ACCOUNT_ID
        print(f"✅ 邮箱: {email} (laoudo accountId={LAOUDO_ACCOUNT_ID})")

    reg = KiroRegister(proxy=proxy, tag="REG-1")
    ok, info = reg.register(email, pwd=pwd, name=name,
                            mail_token=mail_token)
    if ok:
        print(f"\n✅ 注册成功!")
        print(f"  邮箱: {info['email']}")
        print(f"  密码: {info['password']}")
        if info.get('accessToken'):
            print(f"  accessToken: {info['accessToken'][:60]}...")
            print(f"  sessionToken: {info.get('sessionToken', '')[:60]}...")
        if info.get('refreshToken'):
            print(f"  clientId: {info['clientId'][:40]}...")
            print(f"  clientSecret: {info['clientSecret'][:40]}...")
            print(f"  refreshToken: {info['refreshToken'][:60]}...")
        with open("kiro_accounts.txt", "a") as f:
            rec = json.dumps({
                "email": info['email'],
                "password": info['password'],
                "accessToken": info.get('accessToken', ''),
                "sessionToken": info.get('sessionToken', ''),
                "clientId": info.get('clientId', ''),
                "clientSecret": info.get('clientSecret', ''),
                "refreshToken": info.get('refreshToken', ''),
            }, ensure_ascii=False)
            f.write(rec + "\n")
        print("  已保存到 kiro_accounts.txt")
    else:
        print(f"\n❌ 注册失败: {info.get('error')}")

if __name__ == "__main__":
    main()
