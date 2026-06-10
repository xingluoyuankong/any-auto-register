"""代理格式自动识别与标准化解析器

支持识别以下常见代理格式：
1. protocol://user:pass@host:port     → http://user:pass@1.2.3.4:8080
2. protocol://host:port               → http://1.2.3.4:8080
3. user:pass@host:port                → user:pass@1.2.3.4:8080
4. host:port:user:pass                → 1.2.3.4:8080:user:pass
5. host:port                          → 1.2.3.4:8080
6. user:pass@host:port:protocol       → user:pass@1.2.3.4:8080:http
7. host:port:user:pass:protocol       → 1.2.3.4:8080:user:pass:http
8. IP:PORT:USER:PASS (常见于某些代理列表)
9. SOCKS格式: socks5://user:pass@host:port
10. 带区域的住宅代理: user-pass-country-session@gateway:port

标准化输出格式: protocol://user:pass@host:port 或 protocol://host:port
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Optional


@dataclass
class ParsedProxy:
    """解析后的代理结果"""
    original: str                     # 原始输入
    protocol: str = "http"            # 协议 (http/https/socks4/socks5)
    host: str = ""                    # 主机地址
    port: int = 0                     # 端口
    username: str = ""                # 用户名
    password: str = ""                # 密码
    region: str = ""                  # 地区标签（从代理信息中提取）
    normalized: str = ""              # 标准化后的URL
    format_detected: str = ""         # 检测到的格式类型描述
    valid: bool = False               # 是否解析成功
    warnings: list[str] = field(default_factory=list)  # 警告信息

    def __post_init__(self):
        if self.host and self.port:
            self.valid = True
            # 构建标准化URL
            auth = f"{self.username}:{self.password}@" if self.username else ""
            self.normalized = f"{self.protocol}://{auth}{self.host}:{self.port}"


# IPv4 正则
_IPV4_RE = re.compile(
    r'^(?:(?:25[0-5]|2[0-4]\d|[01]?\d\d?)\.){3}'
    r'(?:25[0-5]|2[0-4]\d|[01]?\d\d?)$'
)

# 域名正则（宽松匹配）
_DOMAIN_RE = re.compile(
    r'^[a-zA-Z0-9]([a-zA-Z0-9\-]*[a-zA-Z0-9])?'
    r'(\.[a-zA-Z0-9]([a-zA-Z0-9\-]*[a-zA-Z0-9])?)*$'
)

# 协议列表
_PROTOCOLS = {"http", "https", "socks4", "socks5", "socks"}

# 协议默认端口
_DEFAULT_PORTS = {
    "http": 80,
    "https": 443,
    "socks4": 1080,
    "socks5": 1080,
    "socks": 1080,
}


def _is_ipv4(s: str) -> bool:
    return bool(_IPV4_RE.match(s))


def _is_domain(s: str) -> bool:
    return bool(_DOMAIN_RE.match(s)) and '.' in s


def _is_host(s: str) -> bool:
    """判断是否是有效的主机地址（IP或域名）"""
    return _is_ipv4(s) or _is_domain(s)


def _is_port(s: str) -> bool:
    """判断是否是有效的端口号字符串"""
    try:
        port = int(s)
        return 1 <= port <= 65535
    except (ValueError, TypeError):
        return False


def _normalize_protocol(proto: str) -> str:
    """标准化协议名"""
    proto = proto.lower().strip().rstrip(":/")
    if proto == "socks":
        return "socks5"
    if proto in _PROTOCOLS:
        return proto
    return "http"


def _try_extract_region_from_auth(username: str, password: str, host: str) -> str:
    """从认证信息中尝试提取地区标签

    常见模式:
    - user-pass-CC-session@gateway  (CC = 国家代码如 JP, US)
    - password 中含 -CC- 或 -CC_
    - username 中含 country_ 前缀
    """
    region = ""

    # 模式1: password 中含 -CC- 或 _CC_ (如 96871744-JP-50487677)
    cc_pattern = re.compile(r'[-_]([A-Z]{2})[-_]\d+')
    m = cc_pattern.search(password)
    if m:
        region = m.group(1)

    # 模式2: username 中含 -CC- 或 country_CC
    if not region:
        m = cc_pattern.search(username)
        if m:
            region = m.group(1)

    # 模式3: password 尾部 -CC (如 pass-US)
    if not region:
        tail_cc = re.compile(r'[-_]([A-Z]{2})$')
        m = tail_cc.search(password)
        if m:
            region = m.group(1)

    # 模式4: username 中的 country 前缀 (如 country_US-user)
    if not region:
        country_prefix = re.compile(r'country[_\-]([A-Z]{2})', re.IGNORECASE)
        m = country_prefix.search(username)
        if m:
            region = m.group(1).upper()

    # 模式5: 从网关域名提取 (如 gate-jp.kookeey.info → JP)
    if not region and host:
        gate_cc = re.compile(r'gate[_\-]([a-z]{2})\.', re.IGNORECASE)
        m = gate_cc.search(host)
        if m:
            region = m.group(1).upper()

    return region


def parse_proxy_line(line: str) -> ParsedProxy:
    """解析单行代理文本，自动识别格式并标准化

    Returns:
        ParsedProxy: 解析结果
    """
    raw = line.strip()
    if not raw:
        return ParsedProxy(original=line, format_detected="空行")

    # 移除行尾注释
    if ' #' in raw:
        raw = raw[:raw.index(' #')].strip()
    if '\t#' in raw:
        raw = raw[:raw.index('\t#')].strip()

    # ===== 格式1: protocol://user:pass@host:port =====
    # 如: http://user:pass@1.2.3.4:8080
    #     socks5://user:pass@example.com:1080
    m = re.match(
        r'^(https?|socks[45]?)(://)([^:@\s]+):([^@\s]+)@([^:\s]+):(\d+)$',
        raw, re.IGNORECASE
    )
    if m:
        protocol = _normalize_protocol(m.group(1))
        username = m.group(3)
        password = m.group(4)
        host = m.group(5)
        port = int(m.group(6))
        region = _try_extract_region_from_auth(username, password, host)
        result = ParsedProxy(
            original=line, protocol=protocol, host=host, port=port,
            username=username, password=password, region=region,
            format_detected="protocol://user:pass@host:port"
        )
        return result

    # ===== 格式2: protocol://host:port =====
    # 如: http://1.2.3.4:8080
    #     socks5://example.com:1080
    m = re.match(r'^(https?|socks[45]?)(://)([^:\s]+):(\d+)$', raw, re.IGNORECASE)
    if m:
        protocol = _normalize_protocol(m.group(1))
        host = m.group(3)
        port = int(m.group(4))
        result = ParsedProxy(
            original=line, protocol=protocol, host=host, port=port,
            format_detected="protocol://host:port"
        )
        return result

    # ===== 格式3: user:pass@host:port =====
    # 如: user:pass@1.2.3.4:8080
    #     myuser-mypass-JP-12345@gate-jp.proxy.com:1000
    m = re.match(r'^([^:@\s]+):([^@\s]+)@([^:\s]+):(\d+)$', raw)
    if m:
        username = m.group(1)
        password = m.group(2)
        host = m.group(3)
        port = int(m.group(4))
        region = _try_extract_region_from_auth(username, password, host)
        result = ParsedProxy(
            original=line, protocol="http", host=host, port=port,
            username=username, password=password, region=region,
            format_detected="user:pass@host:port"
        )
        return result

    # ===== 格式4: user:pass@host:port:protocol =====
    # 如: user:pass@1.2.3.4:8080:socks5
    m = re.match(r'^([^:@\s]+):([^@\s]+)@([^:\s]+):(\d+):(https?|socks[45]?)$', raw, re.IGNORECASE)
    if m:
        username = m.group(1)
        password = m.group(2)
        host = m.group(3)
        port = int(m.group(4))
        protocol = _normalize_protocol(m.group(5))
        region = _try_extract_region_from_auth(username, password, host)
        result = ParsedProxy(
            original=line, protocol=protocol, host=host, port=port,
            username=username, password=password, region=region,
            format_detected="user:pass@host:port:protocol"
        )
        return result

    # ===== 格式5: host:port:user:pass:protocol =====
    # 必须在格式6之前匹配（更具体的先匹配）
    # 如: 1.2.3.4:8080:user:pass:socks5
    m = re.match(r'^([^:\s]+):(\d+):([^:\s]+):([^:\s]+):(https?|socks[45]?)$', raw, re.IGNORECASE)
    if m:
        host = m.group(1)
        port_str = m.group(2)
        username = m.group(3)
        password = m.group(4)
        protocol = _normalize_protocol(m.group(5))

        if _is_host(host) and _is_port(port_str):
            port = int(port_str)
            region = _try_extract_region_from_auth(username, password, host)
            result = ParsedProxy(
                original=line, protocol=protocol, host=host, port=port,
                username=username, password=password, region=region,
                format_detected="host:port:user:pass:protocol"
            )
            return result

    # ===== 格式6: host:port:user:pass =====
    # 如: 1.2.3.4:8080:user:pass
    #     example.com:1080:myuser:mypass
    m = re.match(r'^([^:\s]+):(\d+):([^:\s]+):(.+)$', raw)
    if m:
        host = m.group(1)
        port_str = m.group(2)
        username = m.group(3)
        password = m.group(4)

        if _is_host(host) and _is_port(port_str):
            port = int(port_str)
            region = _try_extract_region_from_auth(username, password, host)
            result = ParsedProxy(
                original=line, protocol="http", host=host, port=port,
                username=username, password=password, region=region,
                format_detected="host:port:user:pass"
            )
            return result

    # ===== 格式7: host:port =====
    # 如: 1.2.3.4:8080
    #     example.com:1080
    m = re.match(r'^([^:\s]+):(\d+)$', raw)
    if m:
        host = m.group(1)
        port_str = m.group(2)
        if _is_host(host) and _is_port(port_str):
            port = int(port_str)
            result = ParsedProxy(
                original=line, protocol="http", host=host, port=port,
                format_detected="host:port"
            )
            return result

    # ===== 格式8: 带复杂认证的住宅代理网关 =====
    # 如: user-pass-country-session@gateway:port (Kookeey等住宅代理)
    # 已被格式1和格式3覆盖，但这里处理更复杂的变体
    # 如: http://userid-zone-zonecountry-session-sessiontime-gateCountry:@gate.proxy.com:port
    m = re.match(
        r'^(https?|socks[45]?)(://)([^@\s]+)@([^:\s]+):(\d+)$',
        raw, re.IGNORECASE
    )
    if m:
        protocol = _normalize_protocol(m.group(1))
        auth_part = m.group(3)
        host = m.group(4)
        port = int(m.group(5))

        # 复杂认证可能用 - 分隔 username 和 password
        # 如: 7896618-c94a0f9d:96871744-JP-50487677
        if ':' in auth_part:
            username, password = auth_part.split(':', 1)
        else:
            # 只有 username，password 为空
            username = auth_part
            password = ""

        region = _try_extract_region_from_auth(username, password, host)
        result = ParsedProxy(
            original=line, protocol=protocol, host=host, port=port,
            username=username, password=password, region=region,
            format_detected="protocol://auth@gateway:port (住宅代理)"
        )
        return result

    # ===== 格式9: 逗号分隔格式 =====
    # 如: host,port,user,pass
    #     host,port,user,pass,protocol
    if ',' in raw and ':' not in raw:
        parts = [p.strip() for p in raw.split(',')]
        if len(parts) >= 2 and _is_host(parts[0]) and _is_port(parts[1]):
            host = parts[0]
            port = int(parts[1])
            username = parts[2] if len(parts) > 2 else ""
            password = parts[3] if len(parts) > 3 else ""
            protocol = _normalize_protocol(parts[4]) if len(parts) > 4 else "http"
            region = _try_extract_region_from_auth(username, password, host)
            result = ParsedProxy(
                original=line, protocol=protocol, host=host, port=port,
                username=username, password=password, region=region,
                format_detected="逗号分隔 (host,port,user,pass)"
            )
            return result

    # ===== 格式10: 制表符/空格分隔 =====
    # 如: host  port  user  pass
    parts = re.split(r'[\t\s]+', raw)
    if len(parts) >= 2 and _is_host(parts[0]) and _is_port(parts[1]):
        host = parts[0]
        port = int(parts[1])
        username = parts[2] if len(parts) > 2 else ""
        password = parts[3] if len(parts) > 3 else ""
        protocol = _normalize_protocol(parts[4]) if len(parts) > 4 else "http"
        region = _try_extract_region_from_auth(username, password, host)
        result = ParsedProxy(
            original=line, protocol=protocol, host=host, port=port,
            username=username, password=password, region=region,
            format_detected="空格/制表符分隔"
        )
        return result

    # ===== 格式11: @分隔的认证 =====
    # 如: user:pass@host:port (与格式3相同但更宽松)
    # 已在上面处理

    # ===== 格式12: 括号格式 =====
    # 如: [host]:port:user:pass  (IPv6)
    # 如: host:[port]:user:pass
    m = re.match(r'^\[([^\]]+)\]:(\d+)(?::([^:]+))?(?::(.+))?$', raw)
    if m:
        host = m.group(1)
        port = int(m.group(2))
        username = m.group(3) or ""
        password = m.group(4) or ""
        result = ParsedProxy(
            original=line, protocol="http", host=host, port=port,
            username=username, password=password,
            format_detected="[host]:port[:user[:pass]]"
        )
        return result

    # ===== 格式13: URL格式带路径 =====
    # 如: http://user:pass@host:port/path
    m = re.match(
        r'^(https?|socks[45]?)(://)([^:@\s]+):([^@\s]+)@([^:\s]+):(\d+)/.*$',
        raw, re.IGNORECASE
    )
    if m:
        protocol = _normalize_protocol(m.group(1))
        username = m.group(3)
        password = m.group(4)
        host = m.group(5)
        port = int(m.group(6))
        region = _try_extract_region_from_auth(username, password, host)
        result = ParsedProxy(
            original=line, protocol=protocol, host=host, port=port,
            username=username, password=password, region=region,
            format_detected="URL格式(带路径)",
            warnings=["已忽略URL路径部分"]
        )
        return result

    # ===== 无法识别 =====
    return ParsedProxy(
        original=line,
        format_detected="无法识别",
        warnings=["代理格式无法自动识别，请手动检查"]
    )


def parse_proxy_batch(text: str) -> list[ParsedProxy]:
    """批量解析代理文本

    支持多行输入，每行一个代理，也支持同一行用分号或逗号分隔多个代理。

    Args:
        text: 多行代理文本

    Returns:
        解析结果列表
    """
    results = []

    # 按行分割
    lines = text.strip().split('\n')

    for line in lines:
        line = line.strip()
        if not line or line.startswith('#'):
            continue

        # 检查是否是同一行多个代理（用分号分隔）
        # 但要小心不要误判包含分号的密码
        # 策略：只在一行内有多个 "可识别的代理片段" 时才拆分
        sub_lines = _try_split_multi_proxy_line(line)

        for sub_line in sub_lines:
            result = parse_proxy_line(sub_line)
            results.append(result)

    return results


def _try_split_multi_proxy_line(line: str) -> list[str]:
    """尝试拆分同一行内的多个代理

    只在用分号 (;) 分隔时拆分，且不会误判密码中的分号。
    策略：先尝试整行解析，如果成功就不拆分；如果失败再尝试按分号拆分。
    """
    # 先尝试整行解析
    test = parse_proxy_line(line)
    if test.valid:
        return [line]

    # 整行解析失败，尝试按分号拆分
    if ';' in line:
        parts = [p.strip() for p in line.split(';')]
        valid_parts = []
        for part in parts:
            if part:
                test = parse_proxy_line(part)
                if test.valid:
                    valid_parts.append(part)
        if valid_parts:
            return valid_parts

    return [line]


def batch_parse_summary(text: str) -> dict:
    """批量解析代理并返回汇总信息

    Returns:
        {
            "total": 总行数,
            "valid": 有效代理数,
            "invalid": 无效行数,
            "formats": {格式类型: 数量},
            "regions": {地区: 数量},
            "protocols": {协议: 数量},
            "results": [ParsedProxy.as_dict()...],
            "normalized_urls": [标准化后的URL列表],
        }
    """
    results = parse_proxy_batch(text)

    formats: dict[str, int] = {}
    regions: dict[str, int] = {}
    protocols: dict[str, int] = {}
    valid_count = 0
    invalid_count = 0
    normalized_urls = []

    for r in results:
        fmt = r.format_detected
        formats[fmt] = formats.get(fmt, 0) + 1

        if r.valid:
            valid_count += 1
            protocols[r.protocol] = protocols.get(r.protocol, 0) + 1
            if r.region:
                regions[r.region] = regions.get(r.region, 0) + 1
            normalized_urls.append(r.normalized)
        else:
            invalid_count += 1

    return {
        "total": len(results),
        "valid": valid_count,
        "invalid": invalid_count,
        "formats": formats,
        "regions": regions,
        "protocols": protocols,
        "results": [_parsed_proxy_to_dict(r) for r in results],
        "normalized_urls": normalized_urls,
    }


def _parsed_proxy_to_dict(p: ParsedProxy) -> dict:
    """将 ParsedProxy 转为字典"""
    return {
        "original": p.original,
        "protocol": p.protocol,
        "host": p.host,
        "port": p.port,
        "username": p.username,
        "password": p.password,
        "region": p.region,
        "normalized": p.normalized,
        "format_detected": p.format_detected,
        "valid": p.valid,
        "warnings": p.warnings,
    }
