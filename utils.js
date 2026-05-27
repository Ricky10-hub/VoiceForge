/**
 * VoiceForge Utilities — WebSocket manager, toasts, and helpers.
 */

// ── WebSocket Manager ────────────────────────────────────────
class WebSocketManager {
    constructor(url, options = {}) {
        this.url = url;
        this.maxRetries = options.maxRetries ?? 10;
        this.retryDelay = options.retryDelay ?? 1000;
        this.maxRetryDelay = options.maxRetryDelay ?? 30000;

        this._ws = null;
        this._retries = 0;
        this._intentionalClose = false;

        // Callbacks
        this.onopen = options.onopen || (() => {});
        this.onclose = options.onclose || (() => {});
        this.onmessage = options.onmessage || (() => {});
        this.onerror = options.onerror || (() => {});
        this.onreconnect = options.onreconnect || (() => {});
    }

    connect() {
        this._intentionalClose = false;
        this._createSocket();
    }

    _createSocket() {
        try {
            this._ws = new WebSocket(this.url);
            this._ws.binaryType = 'arraybuffer';

            this._ws.onopen = () => {
                this._retries = 0;
                this.onopen();
            };

            this._ws.onclose = (e) => {
                this.onclose(e);
                if (!this._intentionalClose && this._retries < this.maxRetries) {
                    this._scheduleReconnect();
                }
            };

            this._ws.onmessage = (e) => {
                this.onmessage(e);
            };

            this._ws.onerror = (e) => {
                this.onerror(e);
            };
        } catch (err) {
            this.onerror(err);
            if (this._retries < this.maxRetries) {
                this._scheduleReconnect();
            }
        }
    }

    _scheduleReconnect() {
        const delay = Math.min(
            this.retryDelay * Math.pow(2, this._retries),
            this.maxRetryDelay
        );
        this._retries++;
        this.onreconnect(this._retries, delay);
        setTimeout(() => this._createSocket(), delay);
    }

    send(data) {
        if (this._ws && this._ws.readyState === WebSocket.OPEN) {
            this._ws.send(data);
            return true;
        }
        return false;
    }

    close() {
        this._intentionalClose = true;
        if (this._ws) {
            this._ws.close();
            this._ws = null;
        }
    }

    get connected() {
        return this._ws && this._ws.readyState === WebSocket.OPEN;
    }

    get state() {
        if (!this._ws) return 'CLOSED';
        return ['CONNECTING', 'OPEN', 'CLOSING', 'CLOSED'][this._ws.readyState];
    }
}

// ── Toast Notifications ──────────────────────────────────────
const TOAST_ICONS = {
    info: 'ℹ️',
    success: '✅',
    warning: '⚠️',
    error: '❌'
};

function showToast(message, type = 'info', duration = 3500) {
    const container = document.getElementById('toastContainer');
    if (!container) return;

    const toast = document.createElement('div');
    toast.className = `toast ${type}`;
    toast.innerHTML = `
        <span class="toast-icon">${TOAST_ICONS[type] || TOAST_ICONS.info}</span>
        <span>${message}</span>
    `;

    container.appendChild(toast);

    // Auto-remove
    setTimeout(() => {
        toast.classList.add('removing');
        setTimeout(() => toast.remove(), 300);
    }, duration);
}

// ── Helpers ──────────────────────────────────────────────────
function formatTime(seconds) {
    const m = Math.floor(seconds / 60).toString().padStart(2, '0');
    const s = Math.floor(seconds % 60).toString().padStart(2, '0');
    return `${m}:${s}`;
}

async function copyToClipboard(text) {
    try {
        await navigator.clipboard.writeText(text);
        showToast('Copied to clipboard', 'success');
    } catch {
        // Fallback
        const ta = document.createElement('textarea');
        ta.value = text;
        ta.style.position = 'fixed';
        ta.style.opacity = '0';
        document.body.appendChild(ta);
        ta.select();
        document.execCommand('copy');
        document.body.removeChild(ta);
        showToast('Copied to clipboard', 'success');
    }
}

function downloadFile(content, filename, mimeType = 'text/plain') {
    const blob = new Blob([content], { type: mimeType });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
}

function downloadBlob(blob, filename) {
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
}

function generateId() {
    return 'vf_' + Date.now().toString(36) + Math.random().toString(36).substr(2, 5);
}

function getWSUrl(path) {
    const proto = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
    return `${proto}//${window.location.host}${path}`;
}
