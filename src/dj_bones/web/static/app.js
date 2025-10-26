// DJ Bones Status Monitor - JavaScript Client

class DJBonesMonitor {
    constructor() {
        this.updateInterval = 5000; // Update every 5 seconds
        this.jawUpdateInterval = 100; // Update jaw every 100ms
        this.intervalId = null;
        this.jawIntervalId = null;
        this.lastUpdate = null;
        this.isPlaying = false;
        this.activeDeviceName = null;
        this.currentTab = 'status';
        this.jawSyncEnabled = false;
        this.currentSyncMode = 'combo';
    }

    init() {
        console.log('DJ Bones Monitor initialized');
        this.setupEventListeners();
        this.initTTSEventListeners();
        this.startPolling();
    }

    setupEventListeners() {
        // Tab switching
        const tabButtons = document.querySelectorAll('.tab-button');
        tabButtons.forEach(button => {
            button.addEventListener('click', (e) => {
                const tab = e.target.getAttribute('data-tab');
                this.switchTab(tab);
            });
        });

        // Playback control buttons
        const playPauseBtn = document.getElementById('play-pause-btn');
        if (playPauseBtn) {
            playPauseBtn.addEventListener('click', () => this.togglePlayPause());
        }

        const prevBtn = document.getElementById('prev-btn');
        if (prevBtn) {
            prevBtn.addEventListener('click', () => this.previousTrack());
        }

        const nextBtn = document.getElementById('next-btn');
        if (nextBtn) {
            nextBtn.addEventListener('click', () => this.nextTrack());
        }

        // Jaw sync toggle
        const jawToggle = document.getElementById('jaw-enable-toggle');
        if (jawToggle) {
            jawToggle.addEventListener('change', (e) => this.toggleJawSync(e.target.checked));
        }

        // Sync mode buttons
        const modeButtons = document.querySelectorAll('.mode-btn');
        modeButtons.forEach(button => {
            button.addEventListener('click', (e) => {
                const mode = e.target.getAttribute('data-mode');
                this.setSyncMode(mode);
            });
        });

        // Jaw configuration inputs
        const jawClosedInput = document.getElementById('jaw-closed-input');
        const jawOpenInput = document.getElementById('jaw-open-input');
        const latencyInput = document.getElementById('latency-input');

        if (jawClosedInput) {
            jawClosedInput.addEventListener('input', (e) => {
                document.getElementById('jaw-closed-display').textContent = e.target.value + '°';
            });
        }

        if (jawOpenInput) {
            jawOpenInput.addEventListener('input', (e) => {
                document.getElementById('jaw-open-display').textContent = e.target.value + '°';
            });
        }

        if (latencyInput) {
            latencyInput.addEventListener('input', (e) => {
                document.getElementById('latency-display').textContent = e.target.value + 'ms';
            });
        }

        // Apply config button
        const applyConfigBtn = document.getElementById('apply-config-btn');
        if (applyConfigBtn) {
            applyConfigBtn.addEventListener('click', () => this.applyJawConfig());
        }

        // Bluetooth reconnect button
        const bluetoothReconnectBtn = document.getElementById('bluetooth-reconnect-btn');
        if (bluetoothReconnectBtn) {
            bluetoothReconnectBtn.addEventListener('click', () => this.reconnectBluetooth());
        }
    }

    switchTab(tabName) {
        // Update tab buttons
        const tabButtons = document.querySelectorAll('.tab-button');
        tabButtons.forEach(button => {
            if (button.getAttribute('data-tab') === tabName) {
                button.classList.add('active');
            } else {
                button.classList.remove('active');
            }
        });

        // Update tab content
        const tabContents = document.querySelectorAll('.tab-content');
        tabContents.forEach(content => {
            if (content.id === `${tabName}-tab`) {
                content.classList.add('active');
            } else {
                content.classList.remove('active');
            }
        });

        this.currentTab = tabName;

        // Start jaw polling if on jaw-sync tab
        if (tabName === 'jaw-sync') {
            this.startJawPolling();
        } else {
            this.stopJawPolling();
        }
    }

    startPolling() {
        // Initial update
        this.updateStatus();

        // Set up recurring updates
        this.intervalId = setInterval(() => {
            this.updateStatus();
        }, this.updateInterval);
    }

    stopPolling() {
        if (this.intervalId) {
            clearInterval(this.intervalId);
            this.intervalId = null;
        }
    }

    startJawPolling() {
        if (this.jawIntervalId) return; // Already polling

        this.updateJawStatus();
        this.jawIntervalId = setInterval(() => {
            this.updateJawStatus();
        }, this.jawUpdateInterval);
    }

    stopJawPolling() {
        if (this.jawIntervalId) {
            clearInterval(this.jawIntervalId);
            this.jawIntervalId = null;
        }
    }

    async updateStatus() {
        try {
            const response = await fetch('/api/status');
            if (!response.ok) {
                throw new Error(`HTTP error! status: ${response.status}`);
            }
            const data = await response.json();
            this.lastUpdate = new Date();

            this.updateConnectionStatus(data);
            this.updatePlayback(data.playback);
            this.updateDevices(data.devices);
            this.updateServos(data.servos);
            this.updateSystemInfo(data);

            // Update jaw sync state from status
            if (data.jaw_sync) {
                this.jawSyncEnabled = data.jaw_sync.enabled;
                this.currentSyncMode = data.jaw_sync.sync_mode;
                this.updateJawSyncUI(data.jaw_sync);
            }

            // Update TTS status
            if (data.tts) {
                this.updateTTSStatus(data.tts);
            }
        } catch (error) {
            console.error('Error updating status:', error);
            this.handleError(error);
        }
    }

    async updateJawStatus() {
        try {
            const response = await fetch('/api/jaw/status');
            if (!response.ok) {
                return; // Silently fail for jaw status
            }
            const data = await response.json();
            this.updateJawVisualization(data);
        } catch (error) {
            // Silently fail for jaw updates
        }
    }

    updateConnectionStatus(data) {
        const spotifyIndicator = document.getElementById('spotify-status');
        const servoIndicator = document.getElementById('servo-status');

        if (data.spotify_connected) {
            spotifyIndicator.classList.add('connected');
        } else {
            spotifyIndicator.classList.remove('connected');
        }

        if (data.servo_controller_ready) {
            servoIndicator.classList.add('connected');
        } else {
            servoIndicator.classList.remove('connected');
        }
    }

    async togglePlayPause() {
        const btn = document.getElementById('play-pause-btn');
        if (!btn) return;

        // Disable button during request
        btn.disabled = true;

        try {
            const endpoint = this.isPlaying ? '/api/playback/pause' : '/api/playback/play';
            const response = await fetch(endpoint, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                }
            });

            if (!response.ok) {
                const error = await response.json();
                throw new Error(error.detail || 'Failed to toggle playback');
            }

            // Update immediately
            await this.updateStatus();
        } catch (error) {
            console.error('Error toggling playback:', error);
            alert(`Failed to ${this.isPlaying ? 'pause' : 'play'}: ${error.message}`);
        } finally {
            btn.disabled = false;
        }
    }

    async nextTrack() {
        const btn = document.getElementById('next-btn');
        if (!btn) return;

        btn.disabled = true;
        try {
            const response = await fetch('/api/playback/next', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' }
            });

            if (!response.ok) {
                throw new Error('Failed to skip to next track');
            }

            await this.updateStatus();
        } catch (error) {
            console.error('Error skipping track:', error);
            alert(`Failed to skip: ${error.message}`);
        } finally {
            btn.disabled = false;
        }
    }

    async previousTrack() {
        const btn = document.getElementById('prev-btn');
        if (!btn) return;

        btn.disabled = true;
        try {
            const response = await fetch('/api/playback/previous', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' }
            });

            if (!response.ok) {
                throw new Error('Failed to skip to previous track');
            }

            await this.updateStatus();
        } catch (error) {
            console.error('Error going to previous track:', error);
            alert(`Failed to go back: ${error.message}`);
        } finally {
            btn.disabled = false;
        }
    }

    updatePlaybackButton(isPlaying) {
        const btn = document.getElementById('play-pause-btn');
        if (!btn) return;

        this.isPlaying = isPlaying;

        // Update button appearance
        if (isPlaying) {
            btn.classList.add('playing');
            btn.classList.remove('paused');
            btn.querySelector('.play-icon').style.display = 'none';
            btn.querySelector('.pause-icon').style.display = 'inline';
        } else {
            btn.classList.add('paused');
            btn.classList.remove('playing');
            btn.querySelector('.play-icon').style.display = 'inline';
            btn.querySelector('.pause-icon').style.display = 'none';
        }
    }

    updateNowPlayingHeader(deviceName) {
        const header = document.getElementById('now-playing-header');
        if (!header) return;

        if (deviceName) {
            header.textContent = `Now Playing on ${deviceName}`;
            this.activeDeviceName = deviceName;
        } else {
            header.textContent = 'Now Playing';
            this.activeDeviceName = null;
        }
    }

    updatePlayback(playback) {
        const playbackInfo = document.getElementById('playback-info');

        // Update header with device name
        this.updateNowPlayingHeader(playback.device_name);

        // Update play/pause button state
        this.updatePlaybackButton(playback.is_playing);

        if (playback.is_playing && playback.track_name) {
            playbackInfo.innerHTML = `
                ${playback.album_art_url ? `<img src="${this.escapeHtml(playback.album_art_url)}" alt="Album Art" class="album-art">` : ''}
                <div class="track-info">
                    <div class="track-name">${this.escapeHtml(playback.track_name)}</div>
                    <div class="track-artist">${this.escapeHtml(playback.artist || 'Unknown Artist')}</div>
                    <div class="track-album">${this.escapeHtml(playback.album || '')}</div>
                    ${playback.device_name ? `<div class="playing-indicator">Playing on ${this.escapeHtml(playback.device_name)}</div>` : ''}
                    <div class="progress-bar">
                        <div class="progress-fill" style="width: ${this.calculateProgress(playback.progress_ms, playback.duration_ms)}%"></div>
                    </div>
                    <div class="progress-time">
                        <span>${this.formatTime(playback.progress_ms)}</span>
                        <span>${this.formatTime(playback.duration_ms)}</span>
                    </div>
                </div>
            `;
        } else if (playback.track_name) {
            // Track info exists but not playing
            playbackInfo.innerHTML = `
                ${playback.album_art_url ? `<img src="${this.escapeHtml(playback.album_art_url)}" alt="Album Art" class="album-art">` : ''}
                <div class="track-info">
                    <div class="track-name">${this.escapeHtml(playback.track_name)}</div>
                    <div class="track-artist">${this.escapeHtml(playback.artist || 'Unknown Artist')}</div>
                    <div class="track-album">${this.escapeHtml(playback.album || '')}</div>
                    <div style="color: var(--text-secondary); margin-top: 10px;">Paused</div>
                </div>
            `;
        } else {
            playbackInfo.innerHTML = '<div class="no-playback">No playback active</div>';
        }
    }

    updateDevices(devices) {
        const devicesList = document.getElementById('devices-list');

        if (!devices || devices.length === 0) {
            devicesList.innerHTML = '<div class="loading">No devices found</div>';
            return;
        }

        devicesList.innerHTML = devices.map(device => {
            const isActive = device.is_active || false;
            return `
                <div class="device-item ${isActive ? 'active' : ''}">
                    <div>
                        <div class="device-name">${this.escapeHtml(device.name || 'Unknown Device')}</div>
                        <div class="device-type">${this.escapeHtml(device.type || 'unknown')}</div>
                    </div>
                    <div class="device-status ${isActive ? 'active' : 'inactive'}">
                        ${isActive ? 'ACTIVE' : 'Available'}
                    </div>
                </div>
            `;
        }).join('');

        // Update header if we have a new active device
        const activeDevice = devices.find(d => d.is_active);
        if (activeDevice && activeDevice.name !== this.activeDeviceName) {
            this.updateNowPlayingHeader(activeDevice.name);
        } else if (!activeDevice && this.activeDeviceName) {
            this.updateNowPlayingHeader(null);
        }
    }

    updateServos(servos) {
        const servosList = document.getElementById('servos-list');

        const servoArray = Object.values(servos);

        if (servoArray.length === 0) {
            servosList.innerHTML = '<div class="no-servos">No servos active</div>';
            return;
        }

        // Sort by channel number
        servoArray.sort((a, b) => a.channel - b.channel);

        servosList.innerHTML = servoArray.map(servo => {
            const angle = servo.angle !== null ? servo.angle : 0;
            const percentage = (angle / 180) * 100;

            return `
                <div class="servo-item">
                    <div class="servo-header">
                        <span class="servo-channel">Servo ${servo.channel}</span>
                        <span class="servo-angle">${angle.toFixed(1)}°</span>
                    </div>
                    <div class="servo-bar">
                        <div class="servo-fill" style="width: ${percentage}%"></div>
                    </div>
                </div>
            `;
        }).join('');
    }

    updateSystemInfo(data) {
        const uptimeEl = document.getElementById('uptime');
        const lastUpdateEl = document.getElementById('last-update');
        const errorRow = document.getElementById('error-row');
        const errorMessage = document.getElementById('error-message');

        // Update uptime
        uptimeEl.textContent = this.formatUptime(data.uptime_seconds || 0);

        // Update last update time
        lastUpdateEl.textContent = this.lastUpdate ? this.lastUpdate.toLocaleTimeString() : '--';

        // Update Bluetooth status
        if (data.bluetooth) {
            this.updateBluetoothStatus(data.bluetooth);
        }

        // Handle errors
        if (data.error_message) {
            errorRow.style.display = 'flex';
            errorMessage.textContent = data.error_message;
        } else {
            errorRow.style.display = 'none';
        }
    }

    updateJawSyncUI(jawData) {
        // Update toggle state
        const jawToggle = document.getElementById('jaw-enable-toggle');
        if (jawToggle && jawToggle.checked !== jawData.enabled) {
            jawToggle.checked = jawData.enabled;
        }

        // Update mode buttons
        const modeButtons = document.querySelectorAll('.mode-btn');
        modeButtons.forEach(button => {
            if (button.getAttribute('data-mode') === jawData.sync_mode) {
                button.classList.add('active');
            } else {
                button.classList.remove('active');
            }
        });

        // Update mode description
        const descriptions = {
            'beat': 'Jaw opens on beat detection',
            'loudness': 'Jaw opening proportional to loudness',
            'combo': 'Beat timing + loudness intensity (Recommended)'
        };
        const modeDesc = document.getElementById('mode-description');
        if (modeDesc) {
            modeDesc.textContent = descriptions[jawData.sync_mode] || '';
        }

        // Update config inputs
        const jawClosedInput = document.getElementById('jaw-closed-input');
        const jawOpenInput = document.getElementById('jaw-open-input');
        const latencyInput = document.getElementById('latency-input');

        if (jawClosedInput && jawData.jaw_closed_angle !== undefined) {
            jawClosedInput.value = jawData.jaw_closed_angle;
            document.getElementById('jaw-closed-display').textContent = jawData.jaw_closed_angle + '°';
        }

        if (jawOpenInput && jawData.jaw_open_angle !== undefined) {
            jawOpenInput.value = jawData.jaw_open_angle;
            document.getElementById('jaw-open-display').textContent = jawData.jaw_open_angle + '°';
        }

        if (latencyInput && jawData.latency_compensation_ms !== undefined) {
            latencyInput.value = jawData.latency_compensation_ms;
            document.getElementById('latency-display').textContent = jawData.latency_compensation_ms + 'ms';
        }
    }

    updateJawVisualization(jawData) {
        // Update current angle display
        const angleValue = document.getElementById('jaw-current-angle');
        const angleFill = document.getElementById('jaw-angle-fill');
        const skullJaw = document.getElementById('skull-jaw');

        if (angleValue) {
            angleValue.textContent = jawData.current_angle.toFixed(1) + '°';
        }

        if (angleFill) {
            const percentage = (jawData.current_angle / 180) * 100;
            angleFill.style.width = percentage + '%';
        }

        // Animate skull jaw
        if (skullJaw) {
            // Rotate jaw based on angle (0° = closed, 90° = open)
            const rotationDegrees = jawData.current_angle * 0.3; // Scale down for visual effect
            skullJaw.style.transform = `rotate(${rotationDegrees}deg)`;
        }

        // Update beat indicator
        const beatIndicator = document.getElementById('beat-indicator');
        if (beatIndicator && jawData.is_on_beat) {
            beatIndicator.classList.add('active');
            setTimeout(() => {
                beatIndicator.classList.remove('active');
            }, 100);
        }

        // Update stats
        const statBpm = document.getElementById('stat-bpm');
        const statConfidence = document.getElementById('stat-confidence');
        const statLoudness = document.getElementById('stat-loudness');
        const statEnergy = document.getElementById('stat-energy');

        if (statBpm) {
            statBpm.textContent = jawData.current_bpm ? jawData.current_bpm.toFixed(1) : '--';
        }

        if (statConfidence) {
            const confidence = jawData.beat_confidence;
            statConfidence.textContent = confidence ? (confidence * 100).toFixed(0) + '%' : '--';
        }

        if (statLoudness) {
            statLoudness.textContent = jawData.segment_loudness !== null && jawData.segment_loudness !== undefined
                ? jawData.segment_loudness.toFixed(1) + ' dB'
                : '--';
        }

        if (statEnergy && jawData.audio_features) {
            const energy = jawData.audio_features.energy;
            statEnergy.textContent = energy !== null && energy !== undefined
                ? (energy * 100).toFixed(0) + '%'
                : '--';
        }
    }

    async toggleJawSync(enabled) {
        try {
            const response = await fetch('/api/jaw/enable', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify({ enabled })
            });

            if (!response.ok) {
                throw new Error('Failed to toggle jaw sync');
            }

            this.jawSyncEnabled = enabled;
            console.log(`Jaw sync ${enabled ? 'enabled' : 'disabled'}`);
        } catch (error) {
            console.error('Error toggling jaw sync:', error);
            alert('Failed to toggle jaw sync: ' + error.message);

            // Revert toggle
            const jawToggle = document.getElementById('jaw-enable-toggle');
            if (jawToggle) {
                jawToggle.checked = !enabled;
            }
        }
    }

    async setSyncMode(mode) {
        try {
            const response = await fetch('/api/jaw/mode', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify({ mode })
            });

            if (!response.ok) {
                throw new Error('Failed to set sync mode');
            }

            this.currentSyncMode = mode;
            console.log(`Sync mode set to: ${mode}`);

            // Update UI
            const modeButtons = document.querySelectorAll('.mode-btn');
            modeButtons.forEach(button => {
                if (button.getAttribute('data-mode') === mode) {
                    button.classList.add('active');
                } else {
                    button.classList.remove('active');
                }
            });

            // Update description
            const descriptions = {
                'beat': 'Jaw opens on beat detection',
                'loudness': 'Jaw opening proportional to loudness',
                'combo': 'Beat timing + loudness intensity (Recommended)'
            };
            const modeDesc = document.getElementById('mode-description');
            if (modeDesc) {
                modeDesc.textContent = descriptions[mode] || '';
            }
        } catch (error) {
            console.error('Error setting sync mode:', error);
            alert('Failed to set sync mode: ' + error.message);
        }
    }

    async applyJawConfig() {
        const jawClosedInput = document.getElementById('jaw-closed-input');
        const jawOpenInput = document.getElementById('jaw-open-input');
        const latencyInput = document.getElementById('latency-input');

        const config = {
            jaw_closed_angle: parseFloat(jawClosedInput.value),
            jaw_open_angle: parseFloat(jawOpenInput.value),
            latency_compensation_ms: parseInt(latencyInput.value)
        };

        try {
            const response = await fetch('/api/jaw/config', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify(config)
            });

            if (!response.ok) {
                const error = await response.json();
                throw new Error(error.detail || 'Failed to apply configuration');
            }

            console.log('Jaw configuration applied:', config);

            // Visual feedback
            const applyBtn = document.getElementById('apply-config-btn');
            const originalText = applyBtn.textContent;
            applyBtn.textContent = 'Applied!';
            applyBtn.style.backgroundColor = 'var(--accent-green)';

            setTimeout(() => {
                applyBtn.textContent = originalText;
                applyBtn.style.backgroundColor = '';
            }, 2000);
        } catch (error) {
            console.error('Error applying jaw config:', error);
            alert('Failed to apply configuration: ' + error.message);
        }
    }

    calculateProgress(current, total) {
        if (!total || total === 0) return 0;
        return Math.min(100, (current / total) * 100);
    }

    formatTime(milliseconds) {
        if (!milliseconds) return '0:00';

        const totalSeconds = Math.floor(milliseconds / 1000);
        const minutes = Math.floor(totalSeconds / 60);
        const seconds = totalSeconds % 60;

        return `${minutes}:${seconds.toString().padStart(2, '0')}`;
    }

    formatUptime(seconds) {
        if (seconds < 60) {
            return `${Math.floor(seconds)}s`;
        } else if (seconds < 3600) {
            const minutes = Math.floor(seconds / 60);
            return `${minutes}m`;
        } else if (seconds < 86400) {
            const hours = Math.floor(seconds / 3600);
            const minutes = Math.floor((seconds % 3600) / 60);
            return `${hours}h ${minutes}m`;
        } else {
            const days = Math.floor(seconds / 86400);
            const hours = Math.floor((seconds % 86400) / 3600);
            return `${days}d ${hours}h`;
        }
    }

    escapeHtml(text) {
        if (!text) return '';
        const map = {
            '&': '&amp;',
            '<': '&lt;',
            '>': '&gt;',
            '"': '&quot;',
            "'": '&#039;'
        };
        return text.replace(/[&<>"']/g, m => map[m]);
    }

    // TTS Methods

    initTTSEventListeners() {
        // Text input character counter
        const textInput = document.getElementById('tts-text-input');
        const charCount = document.getElementById('char-count');

        if (textInput && charCount) {
            textInput.addEventListener('input', () => {
                charCount.textContent = textInput.value.length;
            });
        }

        // Speak button
        const speakBtn = document.getElementById('tts-speak-btn');
        if (speakBtn) {
            speakBtn.addEventListener('click', () => this.handleTTSSpeak());
        }

        // Stop button
        const stopBtn = document.getElementById('tts-stop-btn');
        if (stopBtn) {
            stopBtn.addEventListener('click', () => this.handleTTSStop());
        }

        // Jaw sync toggle
        const jawSyncToggle = document.getElementById('tts-jaw-sync-toggle');
        if (jawSyncToggle) {
            jawSyncToggle.addEventListener('change', (e) => {
                this.setTTSJawSync(e.target.checked);
            });
        }

        // Sensitivity slider
        const sensitivitySlider = document.getElementById('tts-sensitivity-slider');
        const sensitivityValue = document.getElementById('tts-sensitivity-value');
        if (sensitivitySlider && sensitivityValue) {
            sensitivitySlider.addEventListener('input', (e) => {
                sensitivityValue.textContent = parseFloat(e.target.value).toFixed(1);
            });
            sensitivitySlider.addEventListener('change', (e) => {
                this.setTTSSensitivity(parseFloat(e.target.value));
            });
        }

        // Audio device selector
        const deviceSelect = document.getElementById('tts-audio-device-select');
        if (deviceSelect) {
            deviceSelect.addEventListener('change', (e) => {
                this.setTTSAudioDevice(parseInt(e.target.value));
            });
        }

        // Quick phrase buttons
        const phraseButtons = document.querySelectorAll('.quick-phrase-btn');
        phraseButtons.forEach(btn => {
            btn.addEventListener('click', () => {
                const text = btn.getAttribute('data-text');
                if (text && textInput) {
                    textInput.value = text;
                    charCount.textContent = text.length;
                    this.handleTTSSpeak();
                }
            });
        });

        // Clip buttons
        this.initClipButtons();

        // Load audio devices
        this.loadAudioDevices();

        // Audio Effects controls
        this.initAudioEffectsListeners();
    }

    initClipButtons() {
        const clipButtons = document.querySelectorAll('.clip-btn');
        clipButtons.forEach(btn => {
            btn.addEventListener('click', () => {
                const text = btn.getAttribute('data-text');
                if (text) {
                    this.handleClipSpeak(text, btn);
                }
            });
        });
    }

    async handleClipSpeak(text, button) {
        try {
            // Update clips status badge
            const statusBadge = document.getElementById('clips-status-badge');
            if (statusBadge) {
                statusBadge.textContent = 'Speaking';
                statusBadge.classList.add('speaking');
            }

            // Disable all clip buttons
            this.setClipButtonsEnabled(false);

            // Add speaking class to current button
            if (button) {
                button.classList.add('speaking');
            }

            const response = await fetch('/api/tts/speak', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ text })
            });

            if (!response.ok) {
                const error = await response.json();
                throw new Error(error.detail || 'Failed to start speech');
            }

            console.log('Clip speech started:', text);

            // Poll for completion (wait for TTS to finish)
            this.pollForClipCompletion(button);

        } catch (error) {
            console.error('Error speaking clip:', error);
            alert('Failed to speak: ' + error.message);

            // Reset UI on error
            this.resetClipUI(button);
        }
    }

    async pollForClipCompletion(button) {
        const pollInterval = setInterval(async () => {
            try {
                const response = await fetch('/api/tts/status');
                if (!response.ok) return;

                const data = await response.json();

                if (!data.is_speaking) {
                    clearInterval(pollInterval);
                    this.resetClipUI(button);
                }
            } catch (error) {
                console.error('Error polling TTS status:', error);
                clearInterval(pollInterval);
                this.resetClipUI(button);
            }
        }, 500);

        // Timeout after 30 seconds
        setTimeout(() => {
            clearInterval(pollInterval);
            this.resetClipUI(button);
        }, 30000);
    }

    resetClipUI(button) {
        // Reset status badge
        const statusBadge = document.getElementById('clips-status-badge');
        if (statusBadge) {
            statusBadge.textContent = 'Ready';
            statusBadge.classList.remove('speaking');
        }

        // Remove speaking class from button
        if (button) {
            button.classList.remove('speaking');
        }

        // Re-enable all clip buttons
        this.setClipButtonsEnabled(true);
    }

    setClipButtonsEnabled(enabled) {
        const clipButtons = document.querySelectorAll('.clip-btn');
        clipButtons.forEach(btn => {
            btn.disabled = !enabled;
        });
    }

    initAudioEffectsListeners() {
        // Effects enable toggle
        const effectsToggle = document.getElementById('effects-enable-toggle');
        if (effectsToggle) {
            effectsToggle.addEventListener('change', (e) => {
                this.toggleAudioEffects(e.target.checked);
            });
        }

        // Preset selector
        const presetSelect = document.getElementById('effects-preset-select');
        if (presetSelect) {
            presetSelect.addEventListener('change', (e) => {
                this.loadAudioEffectPreset(e.target.value);
            });
        }

        // Pitch slider
        const pitchSlider = document.getElementById('effects-pitch-slider');
        const pitchValue = document.getElementById('effects-pitch-value');
        if (pitchSlider && pitchValue) {
            pitchSlider.addEventListener('input', (e) => {
                pitchValue.textContent = parseFloat(e.target.value).toFixed(1);
            });
        }

        // Speed slider
        const speedSlider = document.getElementById('effects-speed-slider');
        const speedValue = document.getElementById('effects-speed-value');
        if (speedSlider && speedValue) {
            speedSlider.addEventListener('input', (e) => {
                speedValue.textContent = parseFloat(e.target.value).toFixed(2);
            });
        }

        // Reverb slider
        const reverbSlider = document.getElementById('effects-reverb-slider');
        const reverbValue = document.getElementById('effects-reverb-value');
        if (reverbSlider && reverbValue) {
            reverbSlider.addEventListener('input', (e) => {
                const percent = Math.round(parseFloat(e.target.value) * 100);
                reverbValue.textContent = percent;
            });
        }

        // Distortion slider
        const distortionSlider = document.getElementById('effects-distortion-slider');
        const distortionValue = document.getElementById('effects-distortion-value');
        if (distortionSlider && distortionValue) {
            distortionSlider.addEventListener('input', (e) => {
                const percent = Math.round(parseFloat(e.target.value) * 100);
                distortionValue.textContent = percent;
            });
        }

        // Apply effects button
        const applyBtn = document.getElementById('effects-apply-btn');
        if (applyBtn) {
            applyBtn.addEventListener('click', () => this.applyAudioEffects());
        }

        // Load current effects settings
        this.loadAudioEffects();
    }

    async loadAudioEffects() {
        try {
            const response = await fetch('/api/tts/effects');
            if (!response.ok) {
                throw new Error('Failed to load effects');
            }

            const data = await response.json();
            console.log('Loaded audio effects:', data);

            // Update UI with current settings
            const effectsToggle = document.getElementById('effects-enable-toggle');
            if (effectsToggle) {
                effectsToggle.checked = data.enabled;
            }

            if (data.enabled) {
                this.updateEffectSliders({
                    pitch_shift: data.pitch_shift,
                    speed_factor: data.speed_factor,
                    reverb_amount: data.reverb_amount,
                    distortion: data.distortion
                });
            }
        } catch (error) {
            console.error('Error loading audio effects:', error);
        }
    }

    updateEffectSliders(settings) {
        // Update pitch
        const pitchSlider = document.getElementById('effects-pitch-slider');
        const pitchValue = document.getElementById('effects-pitch-value');
        if (pitchSlider && pitchValue && settings.pitch_shift !== undefined) {
            pitchSlider.value = settings.pitch_shift;
            pitchValue.textContent = parseFloat(settings.pitch_shift).toFixed(1);
        }

        // Update speed
        const speedSlider = document.getElementById('effects-speed-slider');
        const speedValue = document.getElementById('effects-speed-value');
        if (speedSlider && speedValue && settings.speed_factor !== undefined) {
            speedSlider.value = settings.speed_factor;
            speedValue.textContent = parseFloat(settings.speed_factor).toFixed(2);
        }

        // Update reverb
        const reverbSlider = document.getElementById('effects-reverb-slider');
        const reverbValue = document.getElementById('effects-reverb-value');
        if (reverbSlider && reverbValue && settings.reverb_amount !== undefined) {
            reverbSlider.value = settings.reverb_amount;
            const percent = Math.round(settings.reverb_amount * 100);
            reverbValue.textContent = percent;
        }

        // Update distortion
        const distortionSlider = document.getElementById('effects-distortion-slider');
        const distortionValue = document.getElementById('effects-distortion-value');
        if (distortionSlider && distortionValue && settings.distortion !== undefined) {
            distortionSlider.value = settings.distortion;
            const percent = Math.round(settings.distortion * 100);
            distortionValue.textContent = percent;
        }
    }

    async loadAudioEffectPreset(presetName) {
        try {
            const response = await fetch('/api/tts/effects/presets');
            if (!response.ok) {
                throw new Error('Failed to load presets');
            }

            const data = await response.json();
            const preset = data.presets[presetName];

            if (preset) {
                // Update sliders with preset values
                this.updateEffectSliders(preset);

                // Auto-apply preset
                await this.applyAudioEffects(presetName);
            }
        } catch (error) {
            console.error('Error loading preset:', error);
            alert('Failed to load preset: ' + error.message);
        }
    }

    async toggleAudioEffects(enabled) {
        try {
            const response = await fetch('/api/tts/effects', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ enabled })
            });

            if (!response.ok) {
                throw new Error('Failed to toggle effects');
            }

            console.log('Audio effects ' + (enabled ? 'enabled' : 'disabled'));
            this.showEffectsStatus(enabled ? 'Effects enabled' : 'Effects disabled', 'success');
        } catch (error) {
            console.error('Error toggling effects:', error);
            alert('Failed to toggle effects: ' + error.message);
        }
    }

    async applyAudioEffects(presetName = null) {
        try {
            let payload;

            if (presetName) {
                // Apply preset
                payload = { preset: presetName };
            } else {
                // Apply custom settings from sliders
                const pitchSlider = document.getElementById('effects-pitch-slider');
                const speedSlider = document.getElementById('effects-speed-slider');
                const reverbSlider = document.getElementById('effects-reverb-slider');
                const distortionSlider = document.getElementById('effects-distortion-slider');

                payload = {
                    pitch_shift: parseFloat(pitchSlider.value),
                    speed_factor: parseFloat(speedSlider.value),
                    reverb_amount: parseFloat(reverbSlider.value),
                    distortion: parseFloat(distortionSlider.value)
                };
            }

            const response = await fetch('/api/tts/effects', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(payload)
            });

            if (!response.ok) {
                const error = await response.json();
                throw new Error(error.detail || 'Failed to apply effects');
            }

            console.log('Audio effects applied:', payload);
            this.showEffectsStatus('Effects applied!', 'success');

        } catch (error) {
            console.error('Error applying effects:', error);
            this.showEffectsStatus('Failed: ' + error.message, 'error');
        }
    }

    showEffectsStatus(message, type) {
        const statusElement = document.getElementById('effects-status');
        if (statusElement) {
            statusElement.textContent = message;
            statusElement.className = 'effects-status ' + type;
            statusElement.style.display = 'inline';

            setTimeout(() => {
                statusElement.style.display = 'none';
            }, 3000);
        }
    }

    async handleTTSSpeak() {
        const textInput = document.getElementById('tts-text-input');
        const text = textInput.value.trim();

        if (!text) {
            alert('Please enter some text to speak');
            return;
        }

        try {
            const response = await fetch('/api/tts/speak', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ text })
            });

            if (!response.ok) {
                const error = await response.json();
                throw new Error(error.detail || 'Failed to start speech');
            }

            console.log('Speech started');

            // Update UI
            this.updateTTSUIForSpeaking(true);

        } catch (error) {
            console.error('Error starting TTS:', error);
            alert('Failed to speak: ' + error.message);
        }
    }

    async handleTTSStop() {
        try {
            const response = await fetch('/api/tts/stop', {
                method: 'POST'
            });

            if (!response.ok) {
                throw new Error('Failed to stop speech');
            }

            console.log('Speech stopped');

        } catch (error) {
            console.error('Error stopping TTS:', error);
            alert('Failed to stop: ' + error.message);
        }
    }

    async setTTSJawSync(enabled) {
        try {
            const response = await fetch('/api/tts/jaw-sync', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ enabled })
            });

            if (!response.ok) {
                throw new Error('Failed to set jaw sync');
            }

            console.log(`TTS jaw sync ${enabled ? 'enabled' : 'disabled'}`);

        } catch (error) {
            console.error('Error setting TTS jaw sync:', error);
            alert('Failed to set jaw sync: ' + error.message);

            // Revert toggle
            const toggle = document.getElementById('tts-jaw-sync-toggle');
            if (toggle) toggle.checked = !enabled;
        }
    }

    async setTTSSensitivity(sensitivity) {
        try {
            const response = await fetch('/api/tts/jaw-sync', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ sensitivity })
            });

            if (!response.ok) {
                throw new Error('Failed to set sensitivity');
            }

            console.log(`TTS sensitivity set to ${sensitivity}`);

        } catch (error) {
            console.error('Error setting TTS sensitivity:', error);
        }
    }

    async loadAudioDevices() {
        try {
            const response = await fetch('/api/audio/devices');
            if (!response.ok) return;

            const data = await response.json();
            this.updateAudioDevices(data.devices || []);

        } catch (error) {
            console.error('Error loading audio devices:', error);
        }
    }

    updateAudioDevices(devices) {
        const select = document.getElementById('tts-audio-device-select');
        if (!select) return;

        select.innerHTML = devices.map(device =>
            `<option value="${device.index}">${this.escapeHtml(device.name)}</option>`
        ).join('');
    }

    async setTTSAudioDevice(deviceIndex) {
        try {
            const select = document.getElementById('tts-audio-device-select');
            const deviceName = select.options[select.selectedIndex].text;

            const response = await fetch('/api/audio/device', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    device_index: deviceIndex,
                    device_name: deviceName
                })
            });

            if (!response.ok) {
                throw new Error('Failed to set audio device');
            }

            console.log(`Audio device set to: ${deviceName}`);

        } catch (error) {
            console.error('Error setting audio device:', error);
            alert('Failed to set audio device: ' + error.message);
        }
    }

    updateTTSStatus(ttsData) {
        if (!ttsData) return;

        const statusBadge = document.getElementById('tts-status-badge');
        const progressContainer = document.getElementById('tts-progress-container');
        const progressFill = document.getElementById('tts-progress-fill');
        const progressText = document.getElementById('tts-progress-text');
        const currentTextDisplay = document.getElementById('tts-current-text-display');
        const currentText = document.getElementById('tts-current-text');

        // Update status badge
        if (statusBadge) {
            if (ttsData.is_speaking) {
                statusBadge.textContent = 'Speaking';
                statusBadge.className = 'status-badge active';
            } else {
                statusBadge.textContent = 'Idle';
                statusBadge.className = 'status-badge';
            }
        }

        // Update progress
        if (ttsData.is_speaking) {
            if (progressContainer) progressContainer.style.display = 'block';
            if (progressFill) progressFill.style.width = ttsData.progress_percent + '%';
            if (progressText) progressText.textContent = Math.round(ttsData.progress_percent) + '%';

            if (currentTextDisplay) currentTextDisplay.style.display = 'block';
            if (currentText) currentText.textContent = ttsData.current_text || '--';

            this.updateTTSUIForSpeaking(true);
        } else {
            if (progressContainer) progressContainer.style.display = 'none';
            if (currentTextDisplay) currentTextDisplay.style.display = 'none';

            this.updateTTSUIForSpeaking(false);
        }

        // Update jaw sync toggle
        const jawSyncToggle = document.getElementById('tts-jaw-sync-toggle');
        if (jawSyncToggle && jawSyncToggle.checked !== ttsData.jaw_sync_enabled) {
            jawSyncToggle.checked = ttsData.jaw_sync_enabled;
        }
    }

    updateTTSUIForSpeaking(isSpeaking) {
        const speakBtn = document.getElementById('tts-speak-btn');
        const stopBtn = document.getElementById('tts-stop-btn');
        const textInput = document.getElementById('tts-text-input');

        if (speakBtn) speakBtn.disabled = isSpeaking;
        if (stopBtn) stopBtn.disabled = !isSpeaking;
        if (textInput) textInput.disabled = isSpeaking;
    }

    updateBluetoothStatus(bluetoothData) {
        const bluetoothIcon = document.getElementById('bluetooth-icon');
        const bluetoothDeviceName = document.getElementById('bluetooth-device-name');
        const bluetoothReconnectBtn = document.getElementById('bluetooth-reconnect-btn');

        if (!bluetoothIcon || !bluetoothDeviceName || !bluetoothReconnectBtn) {
            return;
        }

        // Check if bluetoothctl is available
        if (!bluetoothData.available) {
            bluetoothIcon.textContent = '🔇';
            bluetoothIcon.style.color = 'var(--text-secondary)';
            bluetoothDeviceName.textContent = 'Not available';
            bluetoothReconnectBtn.style.display = 'none';
            return;
        }

        // Update based on connection status
        if (bluetoothData.connected && bluetoothData.device_name) {
            bluetoothIcon.textContent = '🔊';
            bluetoothIcon.style.color = 'var(--accent-orange)';
            bluetoothDeviceName.textContent = bluetoothData.device_name;
            bluetoothReconnectBtn.style.display = 'none';
        } else {
            bluetoothIcon.textContent = '🔇';
            bluetoothIcon.style.color = 'var(--text-secondary)';
            bluetoothDeviceName.textContent = 'Not connected';
            bluetoothReconnectBtn.style.display = 'inline-block';
        }

        // Show error if present
        if (bluetoothData.error && bluetoothData.error !== 'bluetoothctl not available') {
            console.warn('Bluetooth error:', bluetoothData.error);
        }
    }

    async reconnectBluetooth() {
        const bluetoothReconnectBtn = document.getElementById('bluetooth-reconnect-btn');
        const bluetoothDeviceName = document.getElementById('bluetooth-device-name');

        if (!bluetoothReconnectBtn || !bluetoothDeviceName) {
            return;
        }

        try {
            // Disable button and show loading state
            bluetoothReconnectBtn.disabled = true;
            bluetoothReconnectBtn.textContent = 'Connecting...';
            bluetoothDeviceName.textContent = 'Reconnecting...';

            // Call reconnect API
            const response = await fetch('/api/bluetooth/reconnect', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                },
                body: JSON.stringify({})
            });

            if (!response.ok) {
                throw new Error(`HTTP error! status: ${response.status}`);
            }

            const data = await response.json();
            console.log('Bluetooth reconnect response:', data);

            // Update status immediately
            await this.updateStatus();

            // Show success message briefly
            bluetoothDeviceName.textContent = 'Connected!';
            setTimeout(() => {
                this.updateStatus(); // Refresh to show actual device name
            }, 1000);

        } catch (error) {
            console.error('Error reconnecting Bluetooth:', error);
            bluetoothDeviceName.textContent = 'Connection failed';

            // Reset button after error
            setTimeout(() => {
                bluetoothReconnectBtn.disabled = false;
                bluetoothReconnectBtn.textContent = 'Reconnect';
            }, 2000);
        } finally {
            bluetoothReconnectBtn.disabled = false;
            bluetoothReconnectBtn.textContent = 'Reconnect';
        }
    }

    handleError(error) {
        console.error('Monitor error:', error);
        // Could add visual error indication here
    }
}

// Toggle collapsible sections
function toggleSection(sectionId) {
    const content = document.getElementById(sectionId);
    const header = content.previousElementSibling;
    const icon = header.querySelector('.toggle-icon');

    if (content.classList.contains('collapsed')) {
        content.classList.remove('collapsed');
        icon.textContent = '−';
    } else {
        content.classList.add('collapsed');
        icon.textContent = '+';
    }
}

// Toggle clips category
function toggleClipsCategory(categoryId) {
    const content = document.getElementById(categoryId + '-clips');
    const header = content.previousElementSibling;
    const icon = header.querySelector('.category-toggle');

    if (content.classList.contains('collapsed')) {
        content.classList.remove('collapsed');
        icon.textContent = '−';
    } else {
        content.classList.add('collapsed');
        icon.textContent = '+';
    }
}

// Initialize when DOM is ready
document.addEventListener('DOMContentLoaded', () => {
    const monitor = new DJBonesMonitor();
    monitor.init();

    // Make monitor available globally for debugging
    window.djBonesMonitor = monitor;
});
