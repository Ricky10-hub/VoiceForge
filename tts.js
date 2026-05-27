/**
 * VoiceForge TTS Client — Browser-side text-to-speech with WebSocket streaming.
 */

class TTSClient {
    constructor(options = {}) {
        this.wsUrl = options.wsUrl || getWSUrl('/ws/tts');
        this.ws = null;
        this.audioContext = null;
        this.audioQueue = [];
        this.isPlaying = false;
        this.isGenerating = false;
        this.currentSampleRate = 24000;
        this.collectedAudio = []; // For download

        // Callbacks
        this.onStateChange = options.onStateChange || (() => {});
        this.onError = options.onError || (() => {});
        this.onComplete = options.onComplete || (() => {});
    }

    connect() {
        if (this.ws && this.ws.connected) return;

        this.ws = new WebSocketManager(this.wsUrl, {
            onopen: () => {
                console.log('[TTS] WebSocket connected');
            },
            onclose: () => {
                console.log('[TTS] WebSocket closed');
            },
            onmessage: (e) => {
                this._handleMessage(e);
            },
            onerror: (err) => {
                console.error('[TTS] WebSocket error:', err);
                this.onError('TTS connection error');
            },
        });
        this.ws.connect();
    }

    speak(text, voice = 'af_heart', speed = 1.0) {
        if (!text.trim()) {
            this.onError('Please enter some text');
            return;
        }

        this.connect();

        // Wait for connection
        const trySpeak = () => {
            if (this.ws && this.ws.connected) {
                this.isGenerating = true;
                this.audioQueue = [];
                this.collectedAudio = [];
                this.onStateChange('generating');

                this.ws.send(JSON.stringify({ text, voice, speed }));
            } else {
                setTimeout(trySpeak, 200);
            }
        };

        trySpeak();
    }

    stop() {
        this.isPlaying = false;
        this.isGenerating = false;
        this.audioQueue = [];
        this.onStateChange('idle');
    }

    _handleMessage(event) {
        if (typeof event.data === 'string') {
            // JSON message
            try {
                const msg = JSON.parse(event.data);

                if (msg.type === 'info') {
                    this.currentSampleRate = msg.sample_rate || 24000;
                } else if (msg.type === 'done') {
                    this.isGenerating = false;
                    this._playQueue();
                } else if (msg.type === 'error') {
                    this.isGenerating = false;
                    this.onError(msg.message);
                    this.onStateChange('idle');
                }
            } catch (err) {
                console.error('[TTS] JSON parse error:', err);
            }
        } else {
            // Binary audio data (Float32)
            const audioData = new Float32Array(event.data);
            this.audioQueue.push(audioData);
            this.collectedAudio.push(audioData);
        }
    }

    async _playQueue() {
        if (this.audioQueue.length === 0) {
            this.onStateChange('idle');
            this.onComplete();
            return;
        }

        this.isPlaying = true;
        this.onStateChange('playing');

        try {
            // Combine all chunks
            const totalLength = this.audioQueue.reduce((sum, chunk) => sum + chunk.length, 0);
            const combined = new Float32Array(totalLength);
            let offset = 0;
            for (const chunk of this.audioQueue) {
                combined.set(chunk, offset);
                offset += chunk.length;
            }

            // Create audio context and buffer
            if (!this.audioContext || this.audioContext.state === 'closed') {
                this.audioContext = new (window.AudioContext || window.webkitAudioContext)();
            }

            const audioBuffer = this.audioContext.createBuffer(
                1,
                combined.length,
                this.currentSampleRate
            );
            audioBuffer.getChannelData(0).set(combined);

            // Play
            const source = this.audioContext.createBufferSource();
            source.buffer = audioBuffer;
            source.connect(this.audioContext.destination);

            source.onended = () => {
                this.isPlaying = false;
                this.onStateChange('idle');
                this.onComplete();
            };

            source.start(0);
            this._currentSource = source;

        } catch (err) {
            console.error('[TTS] Playback error:', err);
            this.onError('Audio playback failed');
            this.isPlaying = false;
            this.onStateChange('idle');
        }

        this.audioQueue = [];
    }

    downloadAudio() {
        if (this.collectedAudio.length === 0) {
            this.onError('No audio to download');
            return;
        }

        // Combine all collected audio
        const totalLength = this.collectedAudio.reduce((sum, c) => sum + c.length, 0);
        const combined = new Float32Array(totalLength);
        let offset = 0;
        for (const chunk of this.collectedAudio) {
            combined.set(chunk, offset);
            offset += chunk.length;
        }

        // Convert to WAV
        const wavBlob = this._createWavBlob(combined, this.currentSampleRate);
        downloadBlob(wavBlob, `voiceforge_speech_${Date.now()}.wav`);
        showToast('Audio downloaded', 'success');
    }

    _createWavBlob(audioData, sampleRate) {
        const numChannels = 1;
        const bitsPerSample = 16;
        const bytesPerSample = bitsPerSample / 8;
        const blockAlign = numChannels * bytesPerSample;
        const dataSize = audioData.length * bytesPerSample;
        const buffer = new ArrayBuffer(44 + dataSize);
        const view = new DataView(buffer);

        // WAV Header
        const writeString = (offset, str) => {
            for (let i = 0; i < str.length; i++) {
                view.setUint8(offset + i, str.charCodeAt(i));
            }
        };

        writeString(0, 'RIFF');
        view.setUint32(4, 36 + dataSize, true);
        writeString(8, 'WAVE');
        writeString(12, 'fmt ');
        view.setUint32(16, 16, true);
        view.setUint16(20, 1, true); // PCM
        view.setUint16(22, numChannels, true);
        view.setUint32(24, sampleRate, true);
        view.setUint32(28, sampleRate * blockAlign, true);
        view.setUint16(32, blockAlign, true);
        view.setUint16(34, bitsPerSample, true);
        writeString(36, 'data');
        view.setUint32(40, dataSize, true);

        // PCM data
        let idx = 44;
        for (let i = 0; i < audioData.length; i++) {
            const sample = Math.max(-1, Math.min(1, audioData[i]));
            view.setInt16(idx, sample * 32767, true);
            idx += 2;
        }

        return new Blob([buffer], { type: 'audio/wav' });
    }

    destroy() {
        this.stop();
        if (this.ws) this.ws.close();
        if (this.audioContext) this.audioContext.close();
    }
}
