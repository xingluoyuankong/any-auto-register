"""
共享 Turnstile 点击处理器
在所有平台的 browser_register 中注入使用
"""
import time
import random
from typing import Optional, Callable


def _has_turnstile_iframe(page) -> bool:
    try:
        for frame in page.frames:
            if "challenges.cloudflare.com" in frame.url:
                return True
        return bool(page.evaluate("""
            () => Array.from(document.querySelectorAll('iframe')).some(
                iframe => (iframe.src || '').includes('challenges.cloudflare.com')
            )
        """))
    except Exception:
        return False


def _is_turnstile_modal_visible(page) -> bool:
    try:
        content = page.content().lower()
        signals = [
            "confirm you are human",
            "verify you are human", 
            "verifying you are human",
            "performing security verification",
        ]
        if any(token in content for token in signals):
            return True
        return _has_turnstile_iframe(page)
    except Exception:
        return False


def click_turnstile_in_iframe(page, log_fn: Callable = print) -> bool:
    """
    在 Cloudflare Turnstile iframe 中点击 checkbox
    来自 OpenBlockLabs 的经过验证的实现
    """
    deadline = time.time() + 15
    cf_frame = None
    while time.time() < deadline:
        for frame in page.frames:
            if "challenges.cloudflare.com" in frame.url:
                cf_frame = frame
                break
        if cf_frame:
            break
        time.sleep(0.5)

    if not cf_frame:
        log_fn("[Turnstile] 未找到 Cloudflare iframe，跳过")
        return False

    iframe_el = None
    for el in page.query_selector_all("iframe"):
        try:
            src = el.get_attribute("src") or ""
            if "cloudflare.com" in src:
                iframe_el = el
                break
        except Exception:
            continue

    if not iframe_el:
        try:
            iframe_el = cf_frame.frame_element()
        except Exception:
            pass

    if iframe_el:
        try:
            box = None
            for _ in range(10):
                maybe_box = iframe_el.bounding_box()
                if maybe_box and maybe_box["height"] > 10 and maybe_box["y"] >= 0:
                    box = maybe_box
                    break
                time.sleep(0.5)
            if box:
                cx = box["x"] + 24
                cy = box["y"] + box["height"] / 2
                page.mouse.move(cx + random.randint(-5, 5), cy + random.randint(-3, 3))
                time.sleep(random.uniform(0.1, 0.25))
                page.mouse.down()
                time.sleep(random.uniform(0.08, 0.15))
                page.mouse.up()
                log_fn(f"[Turnstile] 点击 checkbox ({cx:.0f}, {cy:.0f})")
                time.sleep(1.5)
                if _is_turnstile_modal_visible(page):
                    page.mouse.move(cx + 12, cy)
                    time.sleep(0.1)
                    page.mouse.down()
                    time.sleep(0.1)
                    page.mouse.up()
                    time.sleep(1)
                return True
        except Exception as exc:
            log_fn(f"[Turnstile] 坐标点击失败: {exc}")

    try:
        cf_frame.locator("body").click(position={"x": 24, "y": 32}, timeout=5000)
        log_fn("[Turnstile] frame内坐标点击成功")
        return True
    except Exception as exc:
        log_fn(f"[Turnstile] frame内点击失败: {exc}")

    return False


def wait_and_click_turnstile(page, timeout: int = 30, log_fn: Callable = print) -> bool:
    """等待 Turnstile 出现并点击，超时返回 False"""
    deadline = time.time() + timeout
    while time.time() < deadline:
        if _has_turnstile_iframe(page):
            result = click_turnstile_in_iframe(page, log_fn)
            if result:
                time.sleep(3)  # 等Turnstile验证完成
            return result
        time.sleep(0.5)
    log_fn(f"[Turnstile] 等待{timeout}秒未出现Turnstile")
    return False


TURNSTILE_PATCH_SCRIPT = """
(function() {
    var screenX = Math.floor(Math.random() * (1200 - 800 + 1)) + 800;
    var screenY = Math.floor(Math.random() * (600 - 400 + 1)) + 400;
    Object.defineProperty(MouseEvent.prototype, 'screenX', {
        get: function() { return this.clientX + screenX; },
        configurable: true
    });
    Object.defineProperty(MouseEvent.prototype, 'screenY', {
        get: function() { return this.clientY + screenY; },
        configurable: true
    });
    Object.defineProperty(PointerEvent.prototype, 'screenX', {
        get: function() { return this.clientX + screenX; },
        configurable: true
    });
    Object.defineProperty(PointerEvent.prototype, 'screenY', {
        get: function() { return this.clientY + screenY; },
        configurable: true
    });
    var origGetContext = HTMLCanvasElement.prototype.getContext;
    HTMLCanvasElement.prototype.getContext = function() {
        var ctx = origGetContext.apply(this, arguments);
        if (ctx && arguments[0] === '2d') {
            Object.defineProperty(ctx, 'getImageData', {
                value: function() { return origGetContext.apply(HTMLCanvasElement.prototype.createElement('canvas'), ['2d']).getImageData(0,0,1,1); }
            });
        }
        return ctx;
    };
})();
"""

def inject_turnstile_patch(page):
    """在 page 创建后注入 Turnstile MouseEvent 补丁，需在 page.goto 前调用"""
    try:
        page.add_init_script(TURNSTILE_PATCH_SCRIPT)
    except Exception:
        pass
