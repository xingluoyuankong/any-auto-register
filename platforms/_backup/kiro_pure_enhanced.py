"""
Kiro 纯协议增强版 - 深度 TES 优化
完全基于 HTTP 协议，通过深度模拟真实用户行为来绕过 TES 风控
"""

import re, uuid, json, random, string, time, base64, hashlib, secrets
import struct, binascii, math
from urllib.parse import urlparse, parse_qs, quote as url_quote, urlencode
import cbor2
import importlib

# HTTP 请求库
try:
    from curl_cffi import requests as curl_requests
    USE_CURL_CFFI = True
except Exception:
    import requests as curl_requests
    USE_CURL_CFFI = False

from jwcrypto import jwk, jwe

# 常量定义
KIRO = "https://app.kiro.dev"
SIGNIN = "https://us-east-1.signin.aws"
DIR_ID = "d-9067642ac7"
PROFILE = "https://profile.aws.amazon.com"

UA = {
    "user-agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/131.0.0.0 Safari/537.36",
    "sec-ch-ua": '"Chromium";v="131", "Not_A Brand";v="24"',
    "sec-ch-ua-mobile": "?0",
    "sec-ch-ua-platform": '"macOS"',
    "dnt": "1",
}

# ═══ 增强的 XXTEA 加密 ═══
XXTEA_KEY = [1888420705, 2576816180, 2347232058, 874813317]
XXTEA_DELTA = 0x9E3779B9
_u32 = lambda x: x & 0xFFFFFFFF

def _xxtea_enc(data_str, key):
    raw = data_str.encode("latin-1") if isinstance(data_str, str) else data_str
    while len(raw) % 4 != 0:
        raw += b"\x00"
    n = len(raw) // 4
    if n < 2:
        raw += b"\x00" * 4
        n = 2
    v = list(struct.unpack(f"<{n}I", raw))
    rounds = 6 + 52 // n
    s = v[n - 1]
    c = 0
    for _ in range(rounds):
        c = _u32(c + XXTEA_DELTA)
        u = (c >> 2) & 3
        for d in range(n):
            nx = v[(d + 1) % n]
            mx = _u32(_u32(_u32(s >> 5) ^ _u32(nx << 2)) + _u32(_u32(nx >> 3) ^ _u32(s << 4)))
            mx = _u32(mx ^ _u32(_u32(c ^ nx) + _u32(key[(3 & d) ^ u] ^ s)))
            v[d] = _u32(v[d] + mx)
            s = v[d]
    return b"".join(struct.pack("<I", x) for x in v)

# ═══ 增强的性能数据生成 ═══
def _gen_perf_enhanced(nav_start, realistic=True):
    """生成更真实的性能数据"""
    if realistic:
        # 基于真实浏览器的性能模式
        dns = nav_start + random.randint(20, 80)
        conn = dns + random.randint(30, 120)
        ssl = conn + random.randint(20, 80)
        conn_end = ssl + random.randint(10, 50)
        req = conn_end + random.randint(5, 30)
        resp_s = req + random.randint(100, 400)
        resp_e = resp_s + random.randint(50, 200)
        dom_load = resp_e + random.randint(50, 200)
        dom_int = dom_load + random.randint(800, 2000)
        dom_cl_s = dom_int + random.randint(50, 150)
        dom_cl_e = dom_cl_s + random.randint(20, 80)
        dom_comp = dom_cl_e + random.randint(300, 800)
        load_s = dom_comp + random.randint(100, 300)
        load_e = load_s + random.randint(50, 200)
    else:
        # 原有的简化版本
        dns = nav_start + random.randint(30, 40)
        conn = dns
        ssl = dns
        conn_end = dns + random.randint(1, 3)
        req = conn_end + random.randint(0, 2)
        resp_s = req + random.randint(250, 350)
        resp_e = resp_s
        dom_load = resp_e + random.randint(2, 5)
        dom_int = dom_load + random.randint(2800, 3500)
        dom_cl_s = dom_int
        dom_cl_e = dom_int
        dom_comp = dom_cl_e + random.randint(800, 1200)
        load_s = dom_comp
        load_e = dom_comp

    return {
        "connectStart": conn, "secureConnectionStart": ssl,
        "onloadEventEnd": 0, "domainLookupStart": dns,
        "domainLookupEnd": dns, "responseStart": resp_s,
        "connectEnd": conn_end, "responseEnd": resp_e,
        "requestStart": req, "domLoading": dom_load,
        "redirectStart": 0, "loadEventEnd": load_e,
        "domComplete": dom_comp, "navigationStart": nav_start,
        "loadEventStart": load_s,
        "domContentLoadedEventEnd": dom_cl_e,
        "onloadEventStart": 0, "redirectEnd": 0,
        "domInteractive": dom_int, "fetchStart": dns,
        "domContentLoadedEventStart": dom_cl_s
    }

# ═══ 真实的 GPU 扩展列表 ═══
REAL_GPU_EXT = [
    "ANGLE_instanced_arrays", "EXT_blend_minmax", "EXT_clip_control",
    "EXT_color_buffer_half_float", "EXT_depth_clamp",
    "EXT_disjoint_timer_query", "EXT_float_blend", "EXT_frag_depth",
    "EXT_polygon_offset_clamp", "EXT_shader_texture_lod",
    "EXT_texture_compression_bptc", "EXT_texture_compression_rgtc",
    "EXT_texture_filter_anisotropic", "EXT_texture_mirror_clamp_to_edge",
    "EXT_sRGB", "KHR_parallel_shader_compile", "OES_element_index_uint",
    "OES_fbo_render_mipmap", "OES_standard_derivatives", "OES_texture_float",
    "OES_texture_float_linear", "OES_texture_half_float",
    "OES_texture_half_float_linear", "OES_vertex_array_object",
    "WEBGL_blend_func_extended", "WEBGL_color_buffer_float",
    "WEBGL_compressed_texture_astc", "WEBGL_compose_texture_etc",
    "WEBGL_compose_texture_etc1", "WEBGL_compose_texture_s3tc",
    "WEBGL_compose_texture_s3tc_srgb", "WEBGL_debug_renderer_info",
    "WEBGL_debug_shaders", "WEBGL_depth_texture", "WEBGL_draw_buffers",
    "WEBGL_lose_context", "WEBGL_multi_draw", "WEBGL_polygon_mode"
]

# ═══ 增强的指纹生成 ═══
def gen_fwcim_enhanced(location_url, ubid_main, canvas_hash=None, context="signin"):
    """生成增强的 FWCIM fingerprint，更接近真实浏览器"""
    now_ms = int(time.time() * 1000)
    nav_start = now_ms - random.randint(3500, 8000)  # 增加随机范围
    if canvas_hash is None:
        canvas_hash = random.randint(1000000000, 2147483647)
    
    # 更真实的插件描述
    plugins = ("PDF Viewer Chrome PDF Viewer Chromium PDF Viewer "
               "Microsoft Edge PDF Viewer WebKit built-in PDF "
               "||1440-900-900-30-*-*-*")
    
    # 基于上下文的交互模式
    if context == "profile":
        # profile 页面通常有更多交互
        clicks = random.randint(2, 8)
        key_presses = random.randint(5, 25)
        # 用户在 profile 页面停留时间更长
        page_time = random.randint(8000, 25000)
    else:
        # signin 页面交互相对较少
        clicks = random.randint(0, 3)
        key_presses = random.randint(0, 15)
        page_time = random.randint(2000, 8000)
    
    # 生成更真实的按键间隔
    key_intervals = []
    if key_presses > 1:
        for i in range(key_presses - 1):
            # 模拟真实打字速度变化
            if i < 3:
                # 开始时较慢
                interval = random.randint(150, 400)
            elif i < key_presses - 3:
                # 中间部分较快
                interval = random.randint(80, 200)
            else:
                # 结尾时可能放慢
                interval = random.randint(100, 300)
            key_intervals.append(interval)
    
    # 生成更真实的鼠标点击位置
    mouse_positions = []
    if clicks > 0:
        # 模拟真实点击模式 - 通常集中在某些区域
        center_x, center_y = 720, 450
        for i in range(clicks):
            if i == 0:
                # 第一次点击通常在页面中上部
                x = center_x + random.randint(-200, 200)
                y = center_y + random.randint(-150, -50)
            else:
                # 后续点击可能分散
                x = center_x + random.randint(-300, 300)
                y = center_y + random.randint(-200, 200)
            mouse_positions.append({"x": max(50, min(1340, x)), "y": max(50, min(750, y))})
    
    # 基于上下文的脚本和引用
    if context == "profile":
        dynamic_urls = ["/dist/main/app_3d2790dc68bef818e50a.min.js"]
        referrer = "https://us-east-1.signin.aws/"
        # profile 页面可能有更多历史记录
        history_length = random.randint(5, 12)
    else:
        dynamic_urls = ["/assets/js/app.js"]
        referrer = "https://view.awsapps.com/"
        history_length = random.randint(2, 6)
    
    # 构建增强的指纹数据
    data = {
        "metrics": {
            "el": random.randint(0, 5), "script": random.randint(0, 3),
            "h": random.randint(0, 2), "batt": random.randint(0, 1),
            "perf": random.randint(0, 2), "auto": 0,
            "tz": 8, "fp2": random.randint(0, 1), "lsubid": 1,
            "browser": 0, "capabilities": random.randint(0, 2),
            "gpu": random.randint(0, 1), "dnt": 1,
            "math": random.randint(0, 1), "tts": 0,
            "input": random.randint(0, 2), "canvas": random.randint(0, 1),
            "captchainput": 0, "pow": 0
        },
        "start": now_ms - random.randint(50, 200),
        "interaction": {
            "clicks": clicks, "touches": 0, "keyPresses": key_presses,
            "cuts": 0, "copies": 0, "pastes": 0,
            "keyPressTimeIntervals": key_intervals,
            "mouseClickPositions": mouse_positions,
            "keyCycles": [], "mouseCycles": [], "touchCycles": []
        },
        "script": {
            "dynamicUrls": dynamic_urls, "inlineHashes": [],
            "elapsed": random.randint(50, 200), "dynamicUrlCount": len(dynamic_urls),
            "inlineHashesCount": 0
        },
        "history": {"length": history_length},
        "battery": {
            "charging": random.choice([True, False]),
            "level": round(random.uniform(0.2, 0.95), 2),
            "chargingTime": random.randint(3600, 7200) if random.choice([True, False]) else 0,
            "dischargingTime": random.randint(7200, 14400) if random.choice([True, False]) else float('inf')
        },
        "performance": {"timing": _gen_perf_enhanced(nav_start, realistic=True)},
        "automation": {
            "wd": {"properties": {"document": [], "window": []}},
            "phantom": {"properties": {"window": []}}
        },
        "end": now_ms,
        "timeZone": 8,
        "flashVersion": None,
        "plugins": plugins, "dupedPlugins": plugins,
        "screenInfo": "1440-900-900-30-*-*-*",
        "lsUbid": f"X{ubid_main}:{now_ms // 1000}",
        "referrer": referrer,
        "userAgent": UA["user-agent"],
        "location": location_url,
        "webDriver": False,
        "capabilities": {
            "css": {
                "textShadow": 1, "WebkitTextStroke": 1,
                "boxShadow": 1, "borderRadius": 1, "borderImage": 1,
                "opacity": 1, "transform": 1, "transition": 1
            },
            "js": {
                "audio": True, "geolocation": True,
                "localStorage": "supported", "touch": False, "video": True,
                "webWorker": True
            }, "elapsed": random.randint(20, 100)
        },
        "gpu": {
            "vendor": "Google Inc. (Apple)",
            "model": "ANGLE (Apple, ANGLE Metal Renderer: Apple M4, Unspecified Version)",
            "extensions": REAL_GPU_EXT
        },
        "dnt": 1,
        "math": {
            "tan": "-1.4214488238747245",
            "sin": "0.8178819121159085", "cos": "-0.5753861119575491"
        },
        "form": {},
        "canvas": {
            "hash": canvas_hash, "emailHash": None,
            "histogramBins": [13847, 42, 42, 40, 62, 33, 47, 29, 41, 37, 32, 25, 27, 53, 23, 22, 31, 20, 24,
                           30, 34, 20, 37, 15, 21, 32, 25, 26, 66, 25, 16, 27, 26, 19, 22, 32, 38, 15, 39, 35, 49, 9, 29,
                           43, 16, 26, 23, 15, 29, 30, 36, 46, 18, 29, 11, 30, 24, 27, 20, 27, 22, 19, 20, 38, 171, 32,
                           25, 33, 15, 15, 6, 22, 11, 39, 31, 24, 18, 12, 17, 34, 17, 30, 17, 27, 25, 28, 20, 19, 19, 19,
                           24, 34, 10, 24, 14, 27, 28, 18, 31, 27, 78, 28, 512, 41, 28, 22, 34, 15, 26, 29, 34, 16, 17,
                           21, 17, 43, 17, 9, 24, 34, 17, 14, 26, 6, 20, 39, 28, 25, 230, 20, 44, 19, 8, 24, 18, 12, 28,
                           16, 5, 28, 37, 21, 11, 27, 22, 30, 18, 16, 25, 18, 11, 25, 30, 104, 13, 38, 22, 22, 42, 18, 23,
                           22, 32, 9, 30, 18, 5, 31, 34, 18, 24, 17, 22, 25, 12, 16, 34, 18, 28, 23, 15, 55, 45, 18, 21,
                           31, 21, 28, 22, 21, 31, 30, 145, 29, 19, 34, 18, 21, 24, 37, 30, 19, 49, 34, 62, 62, 23, 24,
                           21, 40, 27, 30, 37, 22, 38, 51, 40, 37, 29, 27, 53, 28, 31, 27, 37, 36, 40, 57, 31, 22, 41, 32,
                           23, 35, 28, 58, 41, 45, 27, 38, 36, 48, 49, 30, 37, 78, 56, 36, 40, 62, 48, 81, 70, 59, 94, 13740]
        },
        "token": {"isCompatible": False, "pageHasCaptcha": 0},
        "auth": {"form": {"method": "get"}},
        "errors": [], "version": "4.0.0"
    }
    
    js = json.dumps(data, separators=(",", ":"), ensure_ascii=False)
    crc = format(binascii.crc32(js.encode()) & 0xFFFFFFFF, "08X")
    plain = crc + "#" + js
    enc = _xxtea_enc(plain, XXTEA_KEY)
    b64 = base64.b64encode(enc).decode().rstrip("=")
    return "ECdITeCs:" + b64

# ═══ 增强的浏览器数据生成 ═══
def generate_enhanced_browser_data(session_state, context="profile"):
    """生成增强的 browserData，包含更多真实特征"""
    now = time.strftime("%Y-%m-%dT%H:%M:%S.000Z", time.gmtime())
    
    # 基于会话状态计算真实停留时间
    if session_state.get('profile_load_ts'):
        elapsed = int((time.time() - session_state['profile_load_ts']) * 1000)
        # 添加一些随机波动，但保持合理性
        elapsed = max(elapsed + random.randint(-1000, 2000, 3000))
    else:
        elapsed = random.randint(5000, 15000)
    
    # 生成更真实的 cookies
    cookies = {}
    if session_state.get('cookies'):
        # 使用实际的会话 cookies
        cookies = session_state['cookies'].copy()
    
    # 添加一些常见的浏览器 cookies
    if context == "profile":
        cookies.update({
            "aws-locale": "zh-CN",
            "aws-theme": "light",
            "aws-priv": "1",
            "aws-targeting": "1"
        })
    
    # 构建增强的 browserData
    bd = {
        "attributes": {
            "fingerprint": session_state.get('fingerprint', ''),
            "eventTimestamp": now,
            "timeSpentOnPage": str(elapsed),
            "eventType": "PageSubmit",
            "ubid": session_state.get('profile_ubid', ''),
            "pageName": "EMAIL_COLLECTION" if context == "profile" else "SIGNIN",
            # 添加更多属性
            "screenResolution": "1440x900",
            "colorDepth": "24",
            "pixelRatio": "1",
            "timezoneOffset": "-480",
            "sessionStorage": "true",
            "localStorage": "true",
            "indexedDb": "true",
            "webGL": "true",
            "adBlock": random.choice([0, 1]),
            "doNotTrack": "1",
            "language": "zh-CN",
            "languages": ["zh-CN", "zh", "en-US", "en"]
        },
        "cookies": cookies
    }
    
    # 添加 visitorId 如果存在
    if session_state.get('visitor_id'):
        bd["attributes"]["visitorId"] = session_state['visitor_id']
    
    return bd

# ═══ 增强的 Kiro 注册类 ═══
class KiroPureEnhanced:
    """纯协议增强版 Kiro 注册器"""
    
    def __init__(self, proxy=None, tag="PURE-ENH"):
        self.tag = tag
        self.proxy = proxy
        
        # 初始化 HTTP 会话
        if USE_CURL_CFFI:
            try:
                self.s = curl_requests.Session(impersonate="chrome131")
            except Exception:
                self.s = curl_requests.Session()
        else:
            self.s = curl_requests.Session()
            
        if proxy:
            self.s.proxies = {"https": proxy, "http": proxy}
            
        # 初始化状态
        self.state = str(uuid.uuid4())
        self.vid = self._generate_vid()
        self.cv, self.cc = self._generate_pkce()
        self.wsh = None
        self.sid = None
        self.profile_wf_id = None
        self.profile_wf_state = None
        
        # TES 相关状态
        self._awsd2c_token = None
        self._tes_visitor_id = None
        self._profile_ubid = self._generate_ubid()
        self._profile_load_ts = None
        self._aws_ubid_main = None
        self._canvas_hash = random.randint(1000000000, 2147483647)
        
        # 会话状态存储
        self.session_state = {
            'cookies': {},
            'fingerprint': None,
            'visitor_id': None,
            'profile_ubid': self._profile_ubid,
            'profile_load_ts': None
        }
        
    def log(self, msg):
        print(f"[{self.tag}] {msg}")
        
    def _generate_vid(self):
        t = int(time.time() * 1000)
        r = "".join(random.choices(string.ascii_lowercase + string.digits, k=12))
        return f"{t}-{r}"
        
    def _generate_pkce(self):
        v = secrets.token_urlsafe(43)
        c = base64.urlsafe_b64encode(hashlib.sha256(v.encode()).digest()).rstrip(b"=").decode()
        return v, c
        
    def _generate_ubid(self):
        return f"{random.randint(100, 999)}-{random.randint(1000000, 9999999)}-{random.randint(1000000, 9999999)}"
        
    def _capture_cookies(self, response):
        """捕获响应中的 cookies"""
        hostname = urlparse(str(response.url)).hostname or "us-east-1.signin.aws"
        for key, value in response.headers.multi_items():
            if key.lower() != "set-cookie":
                continue
            m = re.match(r"([^=]+)=([^;]*)", value)
            if not m:
                continue
            name, cookie_value = m.group(1), m.group(2)
            domain_match = re.search(r"[Dd]omain=([^;,\s]+)", value)
            path_match = re.search(r"[Pp]ath=([^;,\s]+)", value)
            path = path_match.group(1) if path_match else "/"
            
            if name == "aws-ubid-main":
                self._aws_ubid_main = cookie_value
                
            if domain_match:
                domain = domain_match.group(1).lstrip(".")
                self.s.cookies.set(name, cookie_value, domain=domain, path=path)
            else:
                self.s.cookies.set(name, cookie_value, domain=hostname, path=path)
                
            # 更新会话状态
            self.session_state['cookies'][name] = cookie_value
            
    def _add_natural_delays(self, base_delay=1.0, variance=0.5):
        """添加自然的延迟"""
        delay = base_delay + random.uniform(-variance, variance)
        delay = max(0.1, delay)  # 确保最小延迟
        time.sleep(delay)
        
    def step1_initiate_login(self):
        """Step 1: Kiro InitiateLogin - 增强版"""
        self.log("Step 1: Kiro InitiateLogin...")
        
        body = cbor2.dumps({
            "idp": "BuilderId",
            "redirectUri": f"{KIRO}/signin/oauth",
            "state": self.state,
            "codeChallenge": self.cc,
            "codeChallengeMethod": "S256"
        })
        
        headers = {
            **UA,
            "accept": "application/cbor",
            "content-type": "application/cbor",
            "smithy-protocol": "rpc-v2-cbor",
            "origin": KIRO,
            "referer": f"{KIRO}/signin",
            "x-kiro-visitorid": self.vid,
            "amz-sdk-invocation-id": str(uuid.uuid4()),
            "amz-sdk-request": "attempt=1; max=1",
            "x-amz-user-agent": "aws-sdk-js/1.0.0 ua/2.1 os/macOS lang/js md/browser#Chromium_131 m/N,M,E"
        }
        
        response = self.s.post(
            f"{KIRO}/service/KiroWebPortalService/operation/InitiateLogin",
            headers=headers, data=body,
            cookies={"kiro-visitor-id": self.vid}
        )
        
        if response.status_code != 200:
            self.log(f"  ❌ {response.status_code}")
            return None
            
        try:
            data = cbor2.loads(response.content)
        except:
            data = response.json()
            
        redirect_url = data.get("redirectUrl")
        if not redirect_url:
            self.log(f"  ❌ 无redirectUrl: {data}")
            return None
            
        self.log(f"  ✅ {redirect_url[:100]}...")
        
        # 添加自然延迟
        self._add_natural_delays(1.5, 0.8)
        return redirect_url
        
    def step2_get_workflow_handle(self, redirect_url):
        """Step 2: 获取 workflow handle - 增强版"""
        self.log("Step 2: 获取 workflow handle...")
        
        response = self.s.get(redirect_url, headers=UA, allow_redirects=True)
        final_url = str(response.url)
        self.log(f"  2a final: {final_url[:120]}...")
        
        # 提取 workflowStateHandle
        wsh_match = re.search(r"workflowStateHandle=([^&#]+)", final_url)
        if wsh_match:
            self.wsh = wsh_match.group(1)
            self.log(f"  ✅ wsh={self.wsh[:60]}...")
            self._capture_cookies(response)
            
            # 添加自然延迟
            self._add_natural_delays(2.0, 1.0)
            return True
            
        self.log("  ❌ 未找到 workflowStateHandle")
        return False
        
    def step3_signin_workflow(self, email):
        """Step 3: signin.aws workflow - 增强版"""
        self.log("Step 3: signin.aws workflow...")
        
        # 生成增强的指纹
        loc_url = f"{SIGNIN}/platform/{DIR_ID}/signup?workflowStateHandle={self.wsh or ''}"
        ubid = self._aws_ubid_main or self._generate_ubid()
        fingerprint = gen_fwcim_enhanced(loc_url, ubid, self._canvas_hash, context="signin")
        
        fp_input = {"input_type": "FingerPrintRequestInput", "fingerPrint": fingerprint}
        user_input = {"input_type": "UserRequestInput", "username": email}
        
        # 3a: init
        self.log("  3a: init...")
        if not self._execute_workflow("", [fp_input]):
            return None
        self._add_natural_delays(1.2, 0.6)
        
        # 3b: start
        self.log("  3b: start...")
        if not self._execute_workflow("start", [fp_input]):
            return None
        self._add_natural_delays(1.8, 0.8)
        
        # 3c: SIGNUP
        self.log("  3c: SIGNUP...")
        result = self._execute_workflow("get-identity-user", [user_input, fp_input], action_id="SIGNUP")
        if not result:
            return None
            
        redirect = result.get("redirect", {}).get("url", "")
        if redirect:
            self.log(f"  ✅ signup redirect: {redirect[:100]}...")
            wsh_match = re.search(r"workflowStateHandle=([^&#]+)", redirect)
            if wsh_match:
                self.wsh = wsh_match.group(1)
                
        return result
        
    def _execute_workflow(self, step_id, inputs, action_id=None, prefix=""):
        """执行 workflow API"""
        url = f"{SIGNIN}/platform/{DIR_ID}{prefix}/api/execute"
        body = {
            "stepId": step_id,
            "workflowStateHandle": self.wsh or "",
            "inputs": inputs,
            "requestId": str(uuid.uuid4())
        }
        if action_id:
            body["actionId"] = action_id
            
        headers = {
            **UA,
            "accept": "application/json",
            "content-type": "application/json",
            "origin": SIGNIN,
            "referer": f"{SIGNIN}/platform/{DIR_ID}/login"
        }
        
        self.log(f"  POST {url}")
        self.log(f"  stepId='{step_id}' actionId={action_id} wsh={str(self.wsh)[:40]}...")
        
        response = self.s.post(url, headers=headers, json=body)
        self.log(f"  Status: {response.status_code}")
        self._capture_cookies(response)
        
        if response.status_code != 200:
            self.log(f"  ❌ {response.status_code}: {response.text[:500]}")
            return None
            
        try:
            data = response.json()
        except:
            self.log(f"  ❌ 非JSON: {response.text[:300]}")
            return None
            
        if data.get("workflowStateHandle"):
            self.wsh = data["workflowStateHandle"]
        if data.get("stepId") is not None:
            self.sid = data["stepId"]
            
        self.log(f"  → sid={self.sid} wsh={str(self.wsh)[:40]}...")
        self.log(f"  Resp: {json.dumps(data, ensure_ascii=False)[:400]}")
        return data
        
    def step4_signup_workflow(self, email):
        """Step 4: signup workflow - 增强版"""
        self.log("Step 4: signup workflow...")
        
        # 生成增强的指纹
        loc_url = f"{SIGNIN}/platform/{DIR_ID}/signup?workflowStateHandle={self.wsh or ''}"
        ubid = self._aws_ubid_main or self._generate_ubid()
        fingerprint = gen_fwcim_enhanced(loc_url, ubid, self._canvas_hash, context="signin")
        
        fp_input = {"input_type": "FingerPrintRequestInput", "fingerPrint": fingerprint}
        user_input = {"input_type": "UserRequestInput", "username": email}
        
        # 4a: signup init
        self.log("  4a: signup init...")
        if not self._execute_workflow("", [user_input, fp_input], prefix="/signup"):
            return None
        self._add_natural_delays(1.5, 0.7)
        
        # 4b: signup start
        self.log("  4b: signup start...")
        result = self._execute_workflow("start", [user_input, fp_input], prefix="/signup")
        if not result:
            return None
            
        redirect = result.get("redirect", {}).get("url", "")
        if "profile.aws" in redirect:
            self.log(f"  ✅ profile redirect: {redirect[:100]}...")
            wf_match = re.search(r"workflowID=([^&#]+)", redirect)
            if wf_match:
                self.profile_wf_id = wf_match.group(1)
                self.log(f"  workflowID: {self.profile_wf_id}")
                
        return result
        
    def step5_get_tes_token(self):
        """Step 5: 获取 TES token - 增强版"""
        self.log("Step 5: 获取 TES token...")
        
        self.log("  加载 signin.aws 资源...")
        # 加载关键资源
        resources = [
            "/assets/js/app.js",
            "/assets/css/app.css"
        ]
        
        for resource in resources:
            try:
                response = self.s.get(f"{SIGNIN}{resource}", headers={
                    **UA, "accept": "*/*",
                    "referer": f"{SIGNIN}/platform/{DIR_ID}/login"
                })
                self._capture_cookies(response)
                self._add_natural_delays(0.3, 0.2)
            except:
                pass
        
        # 发送指纹
        try:
            loc_url = f"{SIGNIN}/platform/{DIR_ID}/login?workflowStateHandle={self.wsh or ''}"
            ubid = self._aws_ubid_main or self._generate_ubid()
            fingerprint = gen_fwcim_enhanced(loc_url, ubid, self._canvas_hash, context="signin")
            
            self.s.post(f"{SIGNIN}/metrics/fingerprint", headers={
                **UA, "accept": "*/*", "content-type": "application/json",
                "origin": SIGNIN, "referer": f"{SIGNIN}/platform/{DIR_ID}/login"
            }, json={"fingerprint": fingerprint})
        except:
            pass
        
        # 获取 TES token
        self._add_natural_delays(1.0, 0.5)
        response = self.s.post("https://vs.aws.amazon.com/token", headers={
            **UA, "accept": "*/*", "content-type": "application/json",
            "origin": SIGNIN, "referer": f"{SIGNIN}/",
            "sec-fetch-site": "cross-site", "sec-fetch-mode": "cors",
            "sec-fetch-dest": "empty"
        }, json={})
        
        self._capture_cookies(response)
        self.log(f"  Status: {response.status_code}")
        
        if response.status_code == 200:
            data = response.json()
            token = data.get("token", "")
            self.log(f"  ✅ awsd2c-token: {token[:60]}...")
            self._awsd2c_token = token
            
            # 解析 visitorId
            try:
                parts = token.split(".")
                padded = parts[1] + "=" * (4 - len(parts[1]) % 4)
                decoded = json.loads(base64.urlsafe_b64decode(padded))
                self._tes_visitor_id = decoded.get("vid")
                self.log(f"  ✅ visitorId: {self._tes_visitor_id}")
            except:
                pass
            
            # 设置 cookies
            self.s.cookies.set("awsd2c-token", token, domain=".aws.amazon.com", path="/")
            self.s.cookies.set("awsd2c-token-c", token, domain=".aws.amazon.com", path="/")
            self.s.cookies.set("awsd2c-token-c", token, domain="us-east-1.signin.aws", path="/")
            
            return token
        else:
            self.log(f"  ❌ {response.status_code}: {response.text[:300]}")
            return None
            
    def step6_profile_load(self):
        """Step 6: profile.aws 页面加载 - 增强版"""
        self.log("Step 6: profile.aws 页面加载...")
        
        if not self.profile_wf_id:
            self.log("  ❌ 无workflowID")
            return None
            
        # 设置 profile cookies
        self._setup_profile_cookies()
        
        # 访问 profile 页面
        self.log("  6a: GET profile 页面...")
        response = self.s.get(f"{PROFILE}?workflowID={self.profile_wf_id}", headers={
            **UA, "accept": "text/html", "referer": f"{SIGNIN}/"
        }, allow_redirects=True)
        
        self._capture_cookies(response)
        self._profile_load_ts = time.time()
        self.log(f"  页面 status: {response.status_code}")
        
        # 加载静态资源
        self._add_natural_delays(0.8, 0.4)
        resources = [
            "/dist/main/app_3d2790dc68bef818e50a.min.js",
            "/dist/main/app_f95ebcaf22d26fd182da.min.css"
        ]
        
        for resource in resources:
            try:
                self.s.get(f"{PROFILE}{resource}", headers={
                    **UA, "accept": "*/*",
                    "referer": f"{PROFILE}/?workflowID={self.profile_wf_id}"
                })
                self._add_natural_delays(0.2, 0.1)
            except:
                pass
        
        # API 调用序列
        self.log("  6b: POST /api/get-config...")
        self._profile_post("/api/get-config", {})
        self._add_natural_delays(0.5, 0.3)
        
        self.log("  6c: POST /api/get-app-context...")
        self.s.post(f"{PROFILE}/api/get-app-context", headers={
            **UA, "accept": "*/*", "content-type": "application/json",
            "origin": PROFILE, "referer": f"{PROFILE}/?workflowID={self.profile_wf_id}",
            "sec-fetch-site": "same-origin", "sec-fetch-mode": "cors",
            "sec-fetch-dest": "empty"
        }, json={"workflowID": self.profile_wf_id})
        
        self._add_natural_delays(0.8, 0.4)
        
        self.log("  6d: POST /api/start...")
        # 更新会话状态
        self.session_state['fingerprint'] = gen_fwcim_enhanced(
            f"{PROFILE}/?workflowID={self.profile_wf_id}",
            self._aws_ubid_main or self._generate_ubid(),
            self._canvas_hash,
            context="profile"
        )
        
        browser_data = generate_enhanced_browser_data(self.session_state, context="profile")
        payload = {"workflowID": self.profile_wf_id, "browserData": browser_data}
        
        result = self._profile_post("/api/start", payload)
        if result and result.get("workflowState"):
            self.profile_wf_state = result["workflowState"]
            self.log(f"  ✅ workflowState: {self.profile_wf_state}")
            
        return result
        
    def _setup_profile_cookies(self):
        """设置 profile cookies"""
        self.s.cookies.set("i18next", "zh-CN", domain="profile.aws.amazon.com", path="/")
        
        if self._aws_ubid_main:
            self.s.cookies.set("aws-ubid-main", self._aws_ubid_main, domain=".amazon.com", path="/")
            
        awsccc = json.dumps({"e": 1, "p": 1, "f": 1, "a": 1, "i": str(uuid.uuid4()), "v": "1"}, separators=(",", ":"))
        self.s.cookies.set("awsccc", base64.b64encode(awsccc.encode()).decode(), domain="profile.aws.amazon.com", path="/")
        self.s.cookies.set("aws-user-profile-ubid", self._profile_ubid, domain="profile.aws.amazon.com", path="/")
        
    def step7_send_otp_enhanced(self, email):
        """Step 7: send-otp - 纯协议增强版"""
        self.log(f"Step 7: 增强版 send-otp to {email}...")
        
        # 更新会话状态
        self.session_state.update({
            'fingerprint': gen_fwcim_enhanced(
                f"{PROFILE}/?workflowID={self.profile_wf_id}",
                self._aws_ubid_main or self._generate_ubid(),
                self._canvas_hash,
                context="profile"
            ),
            'visitor_id': self._tes_visitor_id,
            'profile_load_ts': self._profile_load_ts
        })
        
        # 添加更真实的延迟序列
        self.log("  🕒 模拟真实用户思考时间...")
        self._add_natural_delays(8.0, 3.0)  # 5-11秒思考时间
        
        # 发送一些"预热"请求，模拟真实用户行为
        self._send_warmup_requests()
        
        # 生成增强的 browserData
        browser_data = generate_enhanced_browser_data(self.session_state, context="profile")
        
        # 发送 send-otp 请求
        payload = {
            "workflowState": self.profile_wf_state,
            "email": email,
            "browserData": browser_data
        }
        
        self.log("  📤 发送 send-otp 请求...")
        result = self._profile_post("/api/send-otp", payload)
        
        if result and not result.get("errorCode"):
            self.log("  ✅ send-otp 成功!")
        else:
            self.log(f"  ❌ send-otp 失败: {result}")
            
        return result
        
    def _send_warmup_requests(self):
        """发送预热请求，模拟真实用户行为"""
        self.log("  🔥 发送预热请求...")
        
        warmup_requests = [
            ("/api/ping", {"workflowID": self.profile_wf_id}),
            ("/api/get-config", {}),
            ("/api/get-app-context", {"workflowID": self.profile_wf_id})
        ]
        
        for endpoint, payload in warmup_requests:
            try:
                self._profile_post(endpoint, payload)
                self._add_natural_delays(1.5, 0.8)
            except Exception as e:
                self.log(f"  ⚠️ 预热请求失败 {endpoint}: {e}")
                
    def _profile_post(self, endpoint, payload):
        """Profile API POST 请求"""
        url = f"{PROFILE}{endpoint}"
        headers = {
            **UA,
            "accept": "*/*",
            "accept-language": "zh-CN,zh;q=0.9",
            "content-type": "application/json;charset=UTF-8",
            "origin": PROFILE,
            "priority": "u=1, i",
            "referer": f"{PROFILE}/?workflowID={self.profile_wf_id or ''}",
            "sec-fetch-site": "same-origin",
            "sec-fetch-mode": "cors",
            "sec-fetch-dest": "empty"
        }
        
        self.log(f"  POST {url}")
        response = self.s.post(url, headers=headers, json=payload)
        self.log(f"  Status: {response.status_code}")
        self._capture_cookies(response)
        
        if response.status_code not in (200, 201):
            self.log(f"  ❌ {response.status_code}: {response.text[:500]}")
            return None
            
        try:
            data = response.json()
            self.log(f"  Resp: {json.dumps(data, ensure_ascii=False)[:400]}")
            return data
        except:
            return {}
            
    def register_enhanced(self, email, full_name):
        """增强版完整注册流程"""
        self.log("🚀 开始纯协议增强版注册流程...")
        
        try:
            # Step 1: Kiro InitiateLogin
            redirect = self.step1_initiate_login()
            if not redirect:
                return None
                
            # Step 2: 获取 workflow handle
            if not self.step2_get_workflow_handle(redirect):
                return None
                
            # Step 3: signin workflow
            if not self.step3_signin_workflow(email):
                return None
                
            # Step 4: signup workflow
            if not self.step4_signup_workflow(email):
                return None
                
            # Step 5: 获取 TES token
            if not self.step5_get_tes_token():
                return None
                
            # Step 6: profile 页面加载
            if not self.step6_profile_load():
                return None
                
            # Step 7: send-otp (关键步骤)
            result = self.step7_send_otp_enhanced(email)
            if not result:
                return None
                
            self.log("✅ 纯协议增强版注册流程完成!")
            return result
            
        except Exception as e:
            self.log(f"❌ 注册失败: {e}")
            import traceback
            traceback.print_exc()
            return None
