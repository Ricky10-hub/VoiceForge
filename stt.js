/**
 * VoiceForge STT Client — Browser-side speech-to-text with WebSocket streaming.
 */

class STTClient {
    constructor(options = {}) {
        this.wsUrl = options.wsUrl || getWSUrl('/ws/stt');
        this.sampleRate = 16000;
        this.bufferSize = 4096;

        // State
        this.isRecording = false;
        this.mediaStream = null;
        this.audioContext = null;
        this.processor = null;
        this.ws = null;
        this.recordingStartTime = null;
        this.timerInterval = null;

        // Transcript data
        this.currentPartial = '';
        this.finalTranscripts = [];

        // Callbacks
        this.onPartial = options.onPartial || (() => {});
        this.onFinal = options.onFinal || (() => {});
        this.onStateChange = options.onStateChange || (() => {});
        this.onError = options.onError || (() => {});
        this.onTimer = options.onTimer || (() => {});
    }

    async start() {
        if (this.isRecording) return;

        try {
            // Request microphone access
            this.mediaStream = await navigator.mediaDevices.getUserMedia({
                audio: {
                    channelCount: 1,
                    sampleRate: { ideal: this.sampleRate },
                    echoCancellation: true,
                    noiseSuppression: true,
                    autoGainControl: true,
                }
            });

            // Create audio context
            this.audioContext = new (window.AudioContext || window.webkitAudioContext)({
                sampleRate: this.sampleRate,
            });

            // Create source from mic
            const source = this.audioContext.createMediaStreamSource(this.mediaStream);

            // Create script processor for raw PCM access
            this.processor = this.audioContext.createScriptProcessor(this.bufferSize, 1, 1);

            // Connect WebSocket
            this._connectWS();

            // Process audio chunks
            this.processor.onaudioprocess = (e) => {
                if (!this.isRecording || !this.ws || !this.ws.connected) return;

                const inputData = e.inputBuffer.getChannelData(0);
                // Send as Float32 binary
                const buffer = new Float32Array(inputData);
                this.ws.send(buffer.buffer);
            };

            source.connect(this.processor);
            this.processor.connect(this.audioContext.destination);

            this.isRecording = true;
            this.recordingStartTime = Date.now();
            this._startTimer();
            this.onStateChange('recording');

            return this.mediaStream;

        } catch (err) {
            if (err.name === 'NotAllowedError') {
                this.onError('Microphone access denied. Please allow microphone access.');
            } else if (err.name === 'NotFoundError') {
                this.onError('No microphone found. Please connect a microphone.');
            } else {
                this.onError(`Failed to start recording: ${err.message}`);
            }
            throw err;
        }
    }

    stop() {
        if (!this.isRecording) return;

        this.isRecording = false;
        this._stopTimer();

        // Promote any pending partial transcript to final
        if (this.currentPartial && this.currentPartial.trim()) {
            this.finalTranscripts.push({
                text: this.currentPartial.trim(),
                language: this._lastLanguage || '',
                timestamp: Date.now() / 1000,
            });
            this.onFinal(this.currentPartial.trim(), this._lastLanguage || '');
            this.currentPartial = '';
        }

        // Disconnect audio
        if (this.processor) {
            this.processor.disconnect();
            this.processor = null;
        }

        if (this.audioContext) {
            this.audioContext.close();
            this.audioContext = null;
        }

        // Stop mic
        if (this.mediaStream) {
            this.mediaStream.getTracks().forEach(t => t.stop());
            this.mediaStream = null;
        }

        // Close WebSocket
        if (this.ws) {
            this.ws.close();
            this.ws = null;
        }

        this.onStateChange('idle');
    }

    toggleRecording() {
        if (this.isRecording) {
            this.stop();
        } else {
            this.start();
        }
    }

    getFullTranscript() {
        let text = this.finalTranscripts.map(t => t.text).join(' ');
        // Include any current partial that hasn't been finalized yet
        if (this.currentPartial && this.currentPartial.trim()) {
            text = text ? text + ' ' + this.currentPartial.trim() : this.currentPartial.trim();
        }
        return text;
    }

    clearTranscript() {
        this.finalTranscripts = [];
        this.currentPartial = '';
    }

    _connectWS() {
        this.ws = new WebSocketManager(this.wsUrl, {
            onopen: () => {
                console.log('[STT] WebSocket connected');
            },
            onclose: () => {
                console.log('[STT] WebSocket closed');
            },
            onmessage: (e) => {
                this._handleMessage(e);
            },
            onerror: (err) => {
                console.error('[STT] WebSocket error:', err);
            },
            onreconnect: (attempt, delay) => {
                console.log(`[STT] Reconnecting (attempt ${attempt}, ${delay}ms delay)`);
            },
        });
        this.ws.connect();
    }

    _handleMessage(event) {
        try {
            // Text messages are JSON
            if (typeof event.data === 'string') {
                const msg = JSON.parse(event.data);

                if (msg.type === 'partial') {
                    this.currentPartial = msg.text;
                    this._lastLanguage = msg.language;
                    this.onPartial(msg.text, msg.language);
                } else if (msg.type === 'final') {
                    this.currentPartial = '';
                    this.finalTranscripts.push({
                        text: msg.text,
                        language: msg.language,
                        timestamp: msg.timestamp || Date.now() / 1000,
                    });
                    this.onFinal(msg.text, msg.language);
                } else if (msg.type === 'error') {
                    this.onError(msg.message);
                }
            }
        } catch (err) {
            console.error('[STT] Message parse error:', err);
        }
    }

    _startTimer() {
        this.timerInterval = setInterval(() => {
            if (this.recordingStartTime) {
                const elapsed = (Date.now() - this.recordingStartTime) / 1000;
                this.onTimer(elapsed);
            }
        }, 100);
    }

    _stopTimer() {
        if (this.timerInterval) {
            clearInterval(this.timerInterval);
            this.timerInterval = null;
        }
    }
}
