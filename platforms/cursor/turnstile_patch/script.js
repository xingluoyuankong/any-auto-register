
// Turnstile Patcher
try {
    (function() {
        'use strict';
        let screenX = Math.floor(Math.random() * (1200 - 800 + 1)) + 800;
        let screenY = Math.floor(Math.random() * (600 - 400 + 1)) + 400;
        Object.defineProperty(MouseEvent.prototype, 'screenX', {get: () => screenX, configurable: true});
        Object.defineProperty(MouseEvent.prototype, 'screenY', {get: () => screenY, configurable: true});
        Object.defineProperty(PointerEvent.prototype, 'screenX', {get: () => screenX, configurable: true});
        Object.defineProperty(PointerEvent.prototype, 'screenY', {get: () => screenY, configurable: true});
        console.log('[TurnstilePatch] patched');
    })();
} catch(e) { console.error('[TurnstilePatch]', e); }
