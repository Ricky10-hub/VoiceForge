/**
 * VoiceForge Audio Visualizer — Real-time waveform and bar rendering.
 */

class AudioVisualizer {
    constructor(canvasId) {
        this.canvas = document.getElementById(canvasId);
        this.ctx = this.canvas.getContext('2d');
        this.analyser = null;
        this.dataArray = null;
        this.animationId = null;
        this.mode = 'bars'; // 'waveform' or 'bars'
        this.isActive = false;

        // Colors
        this.primaryColor = 'hsl(250, 85%, 65%)';
        this.secondaryColor = 'hsl(180, 70%, 50%)';

        // Responsive canvas
        this._resize();
        this._resizeObserver = new ResizeObserver(() => this._resize());
        this._resizeObserver.observe(this.canvas.parentElement);
    }

    _resize() {
        const parent = this.canvas.parentElement;
        const dpr = window.devicePixelRatio || 1;
        const rect = parent.getBoundingClientRect();
        this.canvas.width = rect.width * dpr;
        this.canvas.height = (this.canvas.offsetHeight || 80) * dpr;
        this.ctx.scale(dpr, dpr);
        this.width = rect.width;
        this.height = this.canvas.offsetHeight || 80;
    }

    connectStream(mediaStream) {
        const audioCtx = new (window.AudioContext || window.webkitAudioContext)();
        const source = audioCtx.createMediaStreamSource(mediaStream);
        this.analyser = audioCtx.createAnalyser();
        this.analyser.fftSize = 256;
        this.analyser.smoothingTimeConstant = 0.8;
        source.connect(this.analyser);
        this.dataArray = new Uint8Array(this.analyser.frequencyBinCount);
        this._audioCtx = audioCtx;
    }

    connectAnalyser(analyser) {
        this.analyser = analyser;
        this.analyser.fftSize = 256;
        this.analyser.smoothingTimeConstant = 0.8;
        this.dataArray = new Uint8Array(this.analyser.frequencyBinCount);
    }

    start() {
        if (this.isActive) return;
        this.isActive = true;
        this._draw();
    }

    stop() {
        this.isActive = false;
        if (this.animationId) {
            cancelAnimationFrame(this.animationId);
            this.animationId = null;
        }
        this._drawIdle();
    }

    setMode(mode) {
        this.mode = mode;
    }

    _draw() {
        if (!this.isActive) return;
        this.animationId = requestAnimationFrame(() => this._draw());

        if (!this.analyser || !this.dataArray) {
            this._drawIdle();
            return;
        }

        this.analyser.getByteFrequencyData(this.dataArray);

        if (this.mode === 'bars') {
            this._drawBars();
        } else {
            this._drawWaveform();
        }
    }

    _drawBars() {
        const { ctx, width, height, dataArray } = this;
        ctx.clearRect(0, 0, width, height);

        const barCount = Math.min(dataArray.length, 64);
        const barWidth = (width / barCount) * 0.7;
        const gap = (width / barCount) * 0.3;
        const centerY = height / 2;

        for (let i = 0; i < barCount; i++) {
            const value = dataArray[i] / 255;
            const barHeight = Math.max(2, value * centerY * 0.9);
            const x = i * (barWidth + gap) + gap / 2;

            // Create gradient for each bar
            const gradient = ctx.createLinearGradient(0, centerY - barHeight, 0, centerY + barHeight);
            const hue = 250 + (i / barCount) * (180 - 250 + 360) % 360;
            gradient.addColorStop(0, `hsla(${250 - i * 2}, 85%, 65%, ${0.6 + value * 0.4})`);
            gradient.addColorStop(0.5, `hsla(${220 - i * 1.5}, 80%, 60%, ${0.7 + value * 0.3})`);
            gradient.addColorStop(1, `hsla(${180}, 70%, 50%, ${0.5 + value * 0.5})`);

            ctx.fillStyle = gradient;
            ctx.shadowColor = `hsla(250, 85%, 65%, ${value * 0.5})`;
            ctx.shadowBlur = value * 10;

            // Draw mirrored bars
            const radius = Math.min(barWidth / 2, 3);
            this._roundRect(ctx, x, centerY - barHeight, barWidth, barHeight, radius);
            this._roundRect(ctx, x, centerY, barWidth, barHeight, radius);
        }

        ctx.shadowBlur = 0;
    }

    _drawWaveform() {
        const { ctx, width, height, dataArray, analyser } = this;
        ctx.clearRect(0, 0, width, height);

        const timeData = new Uint8Array(analyser.fftSize);
        analyser.getByteTimeDomainData(timeData);

        const gradient = ctx.createLinearGradient(0, 0, width, 0);
        gradient.addColorStop(0, this.primaryColor);
        gradient.addColorStop(1, this.secondaryColor);

        ctx.strokeStyle = gradient;
        ctx.lineWidth = 2;
        ctx.lineJoin = 'round';
        ctx.lineCap = 'round';

        ctx.beginPath();
        const sliceWidth = width / timeData.length;

        for (let i = 0; i < timeData.length; i++) {
            const v = timeData[i] / 128.0;
            const y = (v * height) / 2;
            if (i === 0) ctx.moveTo(0, y);
            else ctx.lineTo(i * sliceWidth, y);
        }

        ctx.stroke();

        // Glow effect
        ctx.strokeStyle = `hsla(250, 85%, 65%, 0.3)`;
        ctx.lineWidth = 6;
        ctx.stroke();
    }

    _drawIdle() {
        const { ctx, width, height } = this;
        ctx.clearRect(0, 0, width, height);

        const centerY = height / 2;
        const barCount = 64;
        const barWidth = (width / barCount) * 0.7;
        const gap = (width / barCount) * 0.3;

        for (let i = 0; i < barCount; i++) {
            const barHeight = 2;
            const x = i * (barWidth + gap) + gap / 2;

            ctx.fillStyle = `hsla(250, 85%, 65%, 0.2)`;
            this._roundRect(ctx, x, centerY - barHeight / 2, barWidth, barHeight, 1);
        }
    }

    _roundRect(ctx, x, y, w, h, r) {
        ctx.beginPath();
        ctx.moveTo(x + r, y);
        ctx.lineTo(x + w - r, y);
        ctx.quadraticCurveTo(x + w, y, x + w, y + r);
        ctx.lineTo(x + w, y + h - r);
        ctx.quadraticCurveTo(x + w, y + h, x + w - r, y + h);
        ctx.lineTo(x + r, y + h);
        ctx.quadraticCurveTo(x, y + h, x, y + h - r);
        ctx.lineTo(x, y + r);
        ctx.quadraticCurveTo(x, y, x + r, y);
        ctx.closePath();
        ctx.fill();
    }

    destroy() {
        this.stop();
        this._resizeObserver?.disconnect();
        if (this._audioCtx) {
            this._audioCtx.close();
        }
    }
}
