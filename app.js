/**
 * VoiceForge App — Main application controller.
 */

document.addEventListener('DOMContentLoaded', () => {
    // ── Elements ──────────────────────────────────────────
    const statusBadge = document.getElementById('statusBadge');
    const statusText = statusBadge.querySelector('.status-badge__text');
    const themeToggle = document.getElementById('themeToggle');
    const tabs = document.querySelectorAll('.tab');
    const panels = document.querySelectorAll('.panel');

    // STT elements
    const micBtn = document.getElementById('micBtn');
    const micWrapper = document.getElementById('micWrapper');
    const micHint = document.getElementById('micHint');
    const recordingTimer = document.getElementById('recordingTimer');
    const recordingTime = document.getElementById('recordingTime');
    const transcriptArea = document.getElementById('transcriptArea');
    const transcriptPlaceholder = document.getElementById('transcriptPlaceholder');
    const langSelect = document.getElementById('langSelect');
    const copyBtn = document.getElementById('copyBtn');
    const downloadTxtBtn = document.getElementById('downloadTxtBtn');
    const clearBtn = document.getElementById('clearBtn');

    // TTS elements
    const ttsInput = document.getElementById('ttsInput');
    const charCounter = document.getElementById('charCounter');
    const voiceSelect = document.getElementById('voiceSelect');
    const speedSlider = document.getElementById('speedSlider');
    const speedValue = document.getElementById('speedValue');
    const speakBtn = document.getElementById('speakBtn');
    const stopTtsBtn = document.getElementById('stopTtsBtn');
    const ttsStatus = document.getElementById('ttsStatus');
    const downloadAudioBtn = document.getElementById('downloadAudioBtn');

    // History
    const historyList = document.getElementById('historyList');
    const clearHistoryBtn = document.getElementById('clearHistoryBtn');

    // ── Theme Management ──────────────────────────────────
    const savedTheme = localStorage.getItem('voiceforge-theme') || 'dark';
    document.documentElement.setAttribute('data-theme', savedTheme);

    themeToggle.addEventListener('click', () => {
        const current = document.documentElement.getAttribute('data-theme');
        const next = current === 'dark' ? 'light' : 'dark';
        document.documentElement.setAttribute('data-theme', next);
        localStorage.setItem('voiceforge-theme', next);
    });

    // ── Tab Switching ─────────────────────────────────────
    tabs.forEach(tab => {
        tab.addEventListener('click', () => {
            const target = tab.dataset.tab;

            tabs.forEach(t => {
                t.classList.remove('active');
                t.setAttribute('aria-selected', 'false');
            });
            tab.classList.add('active');
            tab.setAttribute('aria-selected', 'true');

            panels.forEach(p => {
                p.classList.remove('active');
                p.hidden = true;
            });

            const panel = document.getElementById(target === 'stt' ? 'panelSTT' : 'panelTTS');
            panel.classList.add('active');
            panel.hidden = false;
        });
    });

    // ── Audio Visualizer ──────────────────────────────────
    const visualizer = new AudioVisualizer('waveformCanvas');

    // ── STT Client ────────────────────────────────────────
    const sttClient = new STTClient({
        onPartial: (text, language) => {
            updateTranscriptPartial(text);
        },
        onFinal: (text, language) => {
            addTranscriptFinal(text, language);
            addHistoryItem(text, language);
        },
        onStateChange: (state) => {
            updateRecordingUI(state);
        },
        onError: (msg) => {
            showToast(msg, 'error');
        },
        onTimer: (elapsed) => {
            recordingTime.textContent = formatTime(elapsed);
        },
    });

    // ── TTS Client ────────────────────────────────────────
    const ttsClient = new TTSClient({
        onStateChange: (state) => {
            updateTTSUI(state);
        },
        onError: (msg) => {
            showToast(msg, 'error');
        },
        onComplete: () => {
            showToast('Speech generation complete', 'success');
        },
    });

    // ── Microphone Button ─────────────────────────────────
    micBtn.addEventListener('click', async () => {
        if (sttClient.isRecording) {
            sttClient.stop();
            visualizer.stop();
        } else {
            try {
                const stream = await sttClient.start();
                if (stream) {
                    visualizer.connectStream(stream);
                    visualizer.start();
                }
            } catch (err) {
                console.error('Recording failed:', err);
            }
        }
    });

    // ── Recording UI Updates ──────────────────────────────
    function updateRecordingUI(state) {
        if (state === 'recording') {
            micWrapper.classList.add('recording');
            recordingTimer.classList.add('visible');
            micHint.textContent = 'Recording... Click to stop';
            statusBadge.className = 'status-badge recording';
            statusText.textContent = 'Recording';
        } else {
            micWrapper.classList.remove('recording');
            recordingTimer.classList.remove('visible');
            micHint.innerHTML = 'Click the microphone or press <kbd>Ctrl+Shift+Space</kbd> to start';
            statusBadge.className = 'status-badge connected';
            statusText.textContent = 'Ready';
            recordingTime.textContent = '00:00';
        }
    }

    // ── Transcript Management ─────────────────────────────
    let partialElement = null;

    function updateTranscriptPartial(text) {
        if (transcriptPlaceholder) {
            transcriptPlaceholder.style.display = 'none';
        }

        if (!partialElement) {
            partialElement = document.createElement('div');
            partialElement.className = 'transcript-segment partial';
            transcriptArea.appendChild(partialElement);
        }

        partialElement.textContent = text;
        transcriptArea.scrollTop = transcriptArea.scrollHeight;
    }

    function addTranscriptFinal(text, language) {
        if (transcriptPlaceholder) {
            transcriptPlaceholder.style.display = 'none';
        }

        // Remove partial element
        if (partialElement) {
            partialElement.remove();
            partialElement = null;
        }

        const seg = document.createElement('div');
        seg.className = 'transcript-segment final';
        seg.textContent = text;
        transcriptArea.appendChild(seg);
        transcriptArea.scrollTop = transcriptArea.scrollHeight;
    }

    // ── Copy / Download / Clear ───────────────────────────
    copyBtn.addEventListener('click', () => {
        const text = sttClient.getFullTranscript();
        if (text) {
            copyToClipboard(text);
        } else {
            showToast('Nothing to copy', 'warning');
        }
    });

    downloadTxtBtn.addEventListener('click', () => {
        const text = sttClient.getFullTranscript();
        if (text) {
            downloadFile(text, `voiceforge_transcript_${Date.now()}.txt`);
            showToast('Transcript downloaded', 'success');
        } else {
            showToast('Nothing to download', 'warning');
        }
    });

    clearBtn.addEventListener('click', () => {
        sttClient.clearTranscript();
        transcriptArea.innerHTML = '<p class="transcript-placeholder">Your transcription will appear here in real time...</p>';
        partialElement = null;
        showToast('Transcript cleared', 'info');
    });

    // ── TTS Controls ──────────────────────────────────────
    ttsInput.addEventListener('input', () => {
        charCounter.textContent = `${ttsInput.value.length} / 5000`;
    });

    speedSlider.addEventListener('input', () => {
        speedValue.textContent = `${parseFloat(speedSlider.value).toFixed(1)}x`;
    });

    speakBtn.addEventListener('click', () => {
        const text = ttsInput.value.trim();
        const voice = voiceSelect.value;
        const speed = parseFloat(speedSlider.value);
        ttsClient.speak(text, voice, speed);
    });

    stopTtsBtn.addEventListener('click', () => {
        ttsClient.stop();
    });

    downloadAudioBtn.addEventListener('click', () => {
        ttsClient.downloadAudio();
    });

    function updateTTSUI(state) {
        const statusEl = ttsStatus.querySelector('.tts-status__text');
        if (state === 'generating') {
            statusEl.textContent = '⏳ Generating speech...';
            ttsStatus.className = 'tts-status generating';
            speakBtn.disabled = true;
            stopTtsBtn.disabled = false;
            downloadAudioBtn.disabled = true;
        } else if (state === 'playing') {
            statusEl.textContent = '🔊 Playing audio...';
            ttsStatus.className = 'tts-status playing';
            speakBtn.disabled = true;
            stopTtsBtn.disabled = false;
        } else {
            statusEl.textContent = 'Ready';
            ttsStatus.className = 'tts-status';
            speakBtn.disabled = false;
            stopTtsBtn.disabled = true;
            downloadAudioBtn.disabled = ttsClient.collectedAudio.length === 0;
        }
    }

    // ── History ───────────────────────────────────────────
    function addHistoryItem(text, language) {
        // Remove placeholder
        const placeholder = historyList.querySelector('.transcript-placeholder');
        if (placeholder) placeholder.remove();

        const item = document.createElement('div');
        item.className = 'history-item';

        const now = new Date();
        const time = now.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });

        item.innerHTML = `
            <span class="history-item__time">${time}</span>
            <span class="history-item__text">${escapeHtml(text)}</span>
            ${language ? `<span class="history-item__lang">${language}</span>` : ''}
        `;

        historyList.prepend(item);
    }

    clearHistoryBtn.addEventListener('click', () => {
        historyList.innerHTML = '<p class="transcript-placeholder">No transcriptions yet. Start recording to see history.</p>';
        showToast('History cleared', 'info');
    });

    // ── Keyboard Shortcuts ────────────────────────────────
    document.addEventListener('keydown', (e) => {
        // Ctrl+Shift+Space to toggle recording
        if (e.ctrlKey && e.shiftKey && e.code === 'Space') {
            e.preventDefault();
            micBtn.click();
        }
    });

    // ── Fetch API data ────────────────────────────────────
    async function loadLanguages() {
        try {
            const res = await fetch('/api/languages');
            const data = await res.json();
            langSelect.innerHTML = '';
            data.languages.forEach(lang => {
                const opt = document.createElement('option');
                opt.value = lang.code;
                opt.textContent = lang.name;
                langSelect.appendChild(opt);
            });
        } catch {
            console.warn('Could not fetch languages');
        }
    }

    async function loadVoices() {
        try {
            const res = await fetch('/api/voices');
            const data = await res.json();
            voiceSelect.innerHTML = '';
            data.voices.forEach(v => {
                const opt = document.createElement('option');
                opt.value = v.id;
                opt.textContent = `${v.name} (${v.gender}, ${v.accent})`;
                voiceSelect.appendChild(opt);
            });
            if (data.default) voiceSelect.value = data.default;
        } catch {
            console.warn('Could not fetch voices');
        }
    }

    async function checkStatus() {
        try {
            const res = await fetch('/api/status');
            const data = await res.json();
            if (data.status === 'ready') {
                statusBadge.className = 'status-badge connected';
                statusText.textContent = 'Ready';
            }
        } catch {
            statusBadge.className = 'status-badge error';
            statusText.textContent = 'Offline';
        }
    }

    // ── Helper ────────────────────────────────────────────
    function escapeHtml(str) {
        const div = document.createElement('div');
        div.textContent = str;
        return div.innerHTML;
    }

    // ── Initialize ────────────────────────────────────────
    checkStatus();
    loadLanguages();
    loadVoices();
    visualizer._drawIdle();

    console.log('%c VoiceForge v1.0.0 ', 'background: linear-gradient(135deg, hsl(250,85%,65%), hsl(180,70%,50%)); color: white; font-size: 14px; font-weight: bold; padding: 4px 8px; border-radius: 4px;');
});
