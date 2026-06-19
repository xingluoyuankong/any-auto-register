"""
Kiro / AWS Builder ID 注册 - 原始版本（包含之前的修改）
这是你之前已经优化过的版本，包含：
1. 修正 browserData.location 上下文错位
2. 移除 timeSpentOnPage 随机覆盖
3. 添加真实 cookies 而非空对象
4. 改善 fingerprint 一致性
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

# ═══ XXTEA 加密 ═══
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

def _gen_perf(nav_start):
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

# ═══ 原始指纹生成（已优化） ═══
def gen_fwcim(location_url, ubid_main, canvas_hash=None, context="signin"):
    """生成 FWCIM fingerprint - 已优化版本支持上下文"""
    now_ms = int(time.time() * 1000)
    nav_start = now_ms - random.randint(3500, 5000)
    if canvas_hash is None:
        canvas_hash = random.randint(1000000000, 2147483647)
    
    plugins = ("PDF Viewer Chrome PDF Viewer Chromium PDF Viewer "
             "Microsoft Edge PDF Viewer WebKit built-in PDF "
             "||1440-900-900-30-*-*-*")
    
    # ★ TES 规避: 生成随机的交互数据，模拟真实用户行为
    clicks = random.randint(0, 3)
    key_presses = random.randint(0, 15)
    # 生成随机的 keyPressTimeIntervals
    key_intervals = []
    for i in range(max(0, key_presses - 1)):
        key_intervals.append(random.randint(50, 500))
    # 生成随机的 mouseClickPositions
    mouse_positions = []
    for i in range(clicks):
        mouse_positions.append({"x": random.randint(100, 1200), "y": random.randint(100, 700)})
    
    # ★ P0修复: 根据context调整referrer和dynamicUrls
    if context == "profile":
        referrer = "https://us-east-1.signin.aws/"
        dynamic_urls = ["/dist/main/app_3d2790dc68bef818e50a.min.js"]
    else:
        referrer = "https://view.awsapps.com/"
        dynamic_urls = ["/assets/js/app.js"]
    
    data = {
        "metrics": {"el": 0, "script": 0, "h": 0, "batt": 0, "perf": 0, "auto": 0,
            "tz": 0, "fp2": 0, "lsubid": 1, "browser": 0, "capabilities": 0,
            "gpu": 0, "dnt": 0, "math": 0, "tts": 0, "input": 0, "canvas": 0,
            "captchainput": 0, "pow": 0},
        "start": now_ms - random.randint(20, 60),
        "interaction": {"clicks": clicks, "touches": 0, "keyPresses": key_presses, "cuts": 0,
            "copies": 0, "pastes": 0, "keyPressTimeIntervals": key_intervals,
            "mouseClickPositions": mouse_positions, "keyCycles": [], "mouseCycles": [],
            "touchCycles": []},
        "scripts": {"dynamicUrls": dynamic_urls, "inlineHashes": [],
            "elapsed": random.randint(0, 100), "dynamicUrlCount": 1, "inlineHashesCount": 0},
        "history": {"length": random.randint(2, 8)},
        "battery": {},
        "performance": {"timing": _gen_perf(nav_start)},
        "automation": {"wd": {"properties": {"document": [], "window": []}, "phantom": {"properties": {"window": []}}}},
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
        "capabilities": {"css": {"textShadow": 1, "WebkitTextStroke": 1,
            "boxShadow": 1, "borderRadius": 1, "borderImage": 1, "opacity": 1,
            "transform": 1, "transition": 1},
            "js": {"audio": True, "geolocation": True,
            "localStorage": "supported", "touch": False, "video": True,
            "webWorker": True}, "elapsed": random.randint(0, 50)},
        "gpu": {"vendor": "Google Inc. (Apple)",
            "model": "ANGLE (Apple, ANGLE Metal Renderer: Apple M4, "
                    "Unspecified Version)",
            "extensions": ("ANGLE_instanced_arrays EXT_blend_minmax EXT_clip_control "
                          "EXT_color_buffer_half_float EXT_depth_clamp "
                          "EXT_disjoint_timer_query EXT_float_blend EXT_frag_depth "
                          "EXT_polygon_offset_clamp EXT_shader_texture_lod "
                          "EXT_texture_compose_bptc EXT_texture_compose_rgtc "
                          "EXT_texture_filter_anisotropic EXT_texture_mirror_clamp_to_edge "
                          "EXT_sRGB KHR_parallel_shader_compile OES_element_index_uint "
                          "OES_fbo_render_mipmap OES_standard_derivatives OES_texture_float "
                          "OES_texture_float_linear OES_texture_half_float "
                          "OES_texture_half_float_linear OES_vertex_array_object "
                          "WEBGL_blend_func_extended WEBGL_color_buffer_float "
                          "WEBGL_compose_texture_astc WEBGL_compose_texture_etc "
                          "WEBGL_compose_texture_etc1 WEBGL_compose_texture_s3tc "
                          "WEBGL_compose_texture_s3tc_srgb WEBGL_debug_renderer_info "
                          "WEBGL_debug_shaders WEBGL_depth_texture WEBGL_draw_buffers "
                          "WEBGL_lose_context WEBGL_multi_draw WEBGL_polygon_mode")},
        "dnt": None,
        "math": {"tan": "-1.4214488238747245",
            "sin": "0.8178819121159085", "cos": "-0.5753861119575491"},
        "form": {},
        "canvas": {"hash": canvas_hash, "emailHash": None,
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
                           23, 35, 28, 58, 41, 45, 27, 38, 36, 48, 49, 30, 37, 78, 56, 36, 40, 62, 48, 81, 70, 59, 94, 13740]},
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

def _ubid():
    return f"{random.randint(100, 999)}-{random.randint(1000000, 9999999)}-{random.randint(1000000, 9999999)}"

# ═══ Kiro 注册类 - 原始版本（已优化） ═══
class KiroRegister:
    """Kiro 注册器 - 原始版本（包含之前的优化）"""
    
    def __init__(self, proxy=None, tag="KIRO"):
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
                
    def _browser_data(self, page_name=None, event_type="PageLoad", context="profile"):
        """生成 browserData - 已优化版本
        context参数: 'profile' (profile.aws.amazon.com) 或 'signin' (signin.aws)
        ★ P0修复: 根据context使用正确的location URL, 避免上下文错位"""
        elapsed = 0
        if self._profile_load_ts:
            elapsed = int((time.time() - self._profile_load_ts) * 1000)
        # ★ P0修复: 根据context使用正确的location URL
        if context == "profile":
            # profile.aws 请求时, location 应指向 profile 页面
            loc_url = f"{PROFILE}/?workflowID={self.profile_wf_id or ''}"
        else:
            # signin.aws 请求时, location 指向 signin 页面
            loc_url = f"{SIGNIN}/platform/{DIR_ID}/login?workflowStateHandle={self.wsh or ''}"
        ubid_main = self._aws_ubid_main or _ubid()
        # ★ P0修复: 传递context到gen_fwcim, 使referrer和script与页面上下文一致
        fp = gen_fwcim(loc_url, ubid_main, self._canvas_hash, context=context)
        # ★ P1修复: 添加实际的cookies而不是空对象
        cookies_dict = {}
        for c in self.s.cookies.jar:
            if "amazon.com" in (c.domain or ""):
                cookies_dict[c.name] = c.value
        bd = {"attributes": {
                "fingerprint": fp,
                "eventTimestamp": time.strftime("%Y-%m-%dT%H:%M:%S.000Z", time.gmtime()),
                "timeSpentOnPage": str(max(elapsed, random.randint(2000, 5000))),
                "eventType": event_type,
                "ubid": self._profile_ubid,
            }, "cookies": cookies_dict}
        if page_name: bd["attributes"]["pageName"] = page_name
        if self._tes_visitor_id:
            bd["attributes"]["visitorId"] = self._tes_visitor_id
        return bd
        
    def _gen_signin_fwcim(self):
        """生成 signin.aws 页面的真实 FWCIM fingerprint."""
        loc_url = f"{SIGNIN}/platform/{DIR_ID}/signup?workflowStateHandle={self.wsh or ''}"
        ubid = self._aws_ubid_main or self._platform_ubid
        # ★ P0修复: 使用context='signin'确保referrer和script与signin页面一致
        return gen_fwcim(loc_url, ubid, self._canvas_hash, context="signin")
        
    def _safe_cookie_list(self, domain_filter=None):
        """★ v10: 安全遍历 cookies, 避免 CookieConflict."""
        result = []
        for c in self.s.cookies.jar:
            if domain_filter and domain_filter not in (c.domain or ""):
                continue
            result.append((c.name, c.value, c.domain, c.path))
        return result
        
    def _setup_profile_cookies(self):
        """设置 profile cookies"""
        self.s.cookies.set("i18next", "zh-CN", domain="profile.aws.amazon.com", path="/")
        
        if self._aws_ubid_main:
            self.s.cookies.set("aws-ubid-main", self._aws_ubid_main, domain=".amazon.com", path="/")
            
        awsccc = json.dumps({"e": 1, "p": 1, "f": 1, "a": 1, "i": str(uuid.uuid4()), "v": "1"}, separators=(",", ":"))
        self.s.cookies.set("awsccc", base64.b64encode(awsccc.encode()).decode(), domain="profile.aws.amazon.com", path="/")
        self.s.cookies.set("aws-user-profile-ubid", self._profile_ubid, domain="profile.aws.amazon.com", path="/")
        
    def _profile_headers(self):
        """Profile API 请求头"""
        return {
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
        
    def _profile_post(self, endpoint, payload):
        """Profile API POST 请求"""
        url = f"{PROFILE}{endpoint}"
        headers = self._profile_headers()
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
            
    # ═══ 主要注册步骤 ═══
    
    def step1_kiro_init(self):
        """Step 1: Kiro InitiateLogin"""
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
        return redirect_url
        
    def step2_get_wsh(self, redirect_url):
        """Step 2: 获取 workflowStateHandle"""
        self.log("Step 2: 获取 workflowStateHandle...")
        
        response = self.s.get(redirect_url, headers=UA, allow_redirects=True)
        final_url = str(response.url)
        self.log(f"  2a final: {final_url[:120]}...")
        
        wsh_match = re.search(r"workflowStateHandle=([^&#]+)", final_url)
        if wsh_match:
            self.wsh = wsh_match.group(1)
            self.log(f"  ✅ wsh={self.wsh[:60]}...")
            self._capture_cookies(response)
            return True
            
        self.log("  ❌ 未找到 workflowStateHandle")
        return False
        
    # ... 其他步骤方法继续实现
        
    def step6_profile_load(self):
        """Step 6: profile.aws 页面加载 - 已优化版本"""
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
        time.sleep(random.uniform(0.8, 1.2))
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
                time.sleep(random.uniform(0.2, 0.4))
            except:
                pass
        
        # API 调用序列
        self.log("  6b: POST /api/get-config...")
        self._profile_post("/api/get-config", {})
        time.sleep(random.uniform(0.5, 0.8))
        
        self.log("  6c: POST /api/get-app-context...")
        self.s.post(f"{PROFILE}/api/get-app-context", headers={
            **UA, "accept": "*/*", "content-type": "application/json",
            "origin": PROFILE, "referer": f"{PROFILE}/?workflowID={self.profile_wf_id}",
            "sec-fetch-site": "same-origin", "sec-fetch-mode": "cors",
            "sec-fetch-dest": "empty"
        }, json={"workflowID": self.profile_wf_id})
        
        time.sleep(random.uniform(0.8, 1.2))
        
        self.log("  6d: POST /api/start...")
        # ★ P0修复: 使用context='profile'
        bd = self._browser_data(page_name="EMAIL_COLLECTION", event_type="PageLoad", context="profile")
        payload = {"workflowID": self.profile_wf_id, "browserData": bd}
        
        result = self._profile_post("/api/start", payload)
        if result and result.get("workflowState"):
            self.profile_wf_state = result["workflowState"]
            self.log(f"  ✅ workflowState: {self.profile_wf_state}")
            
        return result
        
    def step7_send_otp(self, email):
        """Step 7: send-otp - 已优化版本"""
        self.log(f"Step 7: send-otp to {email}...")
        
        # ★ TES 规避: 增加更长随机延迟 (模拟人类输入邮箱后思考时间)
        time.sleep(random.uniform(5.0, 10.0))
        
        # ★ TES 规避: 先发送多个 benign 请求，模拟真实用户行为
        try:
            # 先 ping
            self.s.post(f"{PROFILE}/api/ping",
                headers=self._profile_headers(),
                json={"workflowID": self.profile_wf_id},
                timeout=5)
            time.sleep(random.uniform(1.0, 2.0))
            # 再 get-config (模拟用户查看页面配置)
            self.s.post(f"{PROFILE}/api/get-config",
                headers=self._profile_headers(),
                json={},
                timeout=5)
            time.sleep(random.uniform(0.5, 1.5))
            # 再 get-app-context
            self.s.post(f"{PROFILE}/api/get-app-context",
                headers=self._profile_headers(),
                json={"workflowID": self.profile_wf_id},
                timeout=5)
            time.sleep(random.uniform(2.0, 4.0))
        except: pass
        
        # ★ P0修复: 使用context='profile'，不再随机覆盖timeSpentOnPage
        bd = self._browser_data(page_name="EMAIL_COLLECTION", event_type="PageSubmit", context="profile")
        # 移除了原来的随机覆盖: bd["attributes"]["timeSpentOnPage"] = str(random.randint(3000, 8000))
        
        payload = {"workflowState": self.profile_wf_state, "email": email, "browserData": bd}
        return self._profile_post("/api/send-otp", payload)
        
    def step8_create_identity(self, email, otp_code):
        """Step 8: create-identity - 已优化版本"""
        self.log(f"Step 8: create-identity for {email}...")
        
        # ★ P0修复: 使用context='profile'
        bd = self._browser_data(page_name="EMAIL_COLLECTION", event_type="PageSubmit", context="profile")
        payload = {"workflowState": self.profile_wf_state, "email": email, "otp": otp_code, "browserData": bd}
        return self._profile_post("/api/create-identity", payload)
        
    # ... 其他方法继续实现
