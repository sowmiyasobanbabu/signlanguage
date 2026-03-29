const videoElement = document.getElementById('video');
const canvasElement = document.getElementById('canvas');
const canvasCtx = canvasElement.getContext('2d');
const startBtn = document.getElementById('startBtn');
const stopBtn = document.getElementById('stopBtn');
const cameraStatus = document.getElementById('camera-status');
const recognitionOutput = document.getElementById('recognition-output');
const historyOutput = document.getElementById('history-output');
const confidenceFill = document.getElementById('confidence-fill');
const confidenceText = document.getElementById('confidence-text');
const languageSelect = document.getElementById('language');
const doctorText = document.getElementById('doctorText');
const speakBtn = document.getElementById('speakBtn');
const micBtn = document.getElementById('micBtn');
const clearHistoryBtn = document.getElementById('clearHistory');

let camera = null;
let hands = null;
let isRunning = false;
let lastRecognizedGesture = null;
let lastRecognitionTime = 0;
let recognition = null;
let isRecording = false;

function initializeHands() {
    hands = new Hands({
        locateFile: (file) => {
            return `https://cdn.jsdelivr.net/npm/@mediapipe/hands/${file}`;
        }
    });

    hands.setOptions({
        maxNumHands: 1,
        modelComplexity: 1,
        minDetectionConfidence: 0.7,
        minTrackingConfidence: 0.5
    });

    hands.onResults(onResults);
}

function onResults(results) {
    canvasElement.width = videoElement.videoWidth;
    canvasElement.height = videoElement.videoHeight;
    
    canvasCtx.save();
    canvasCtx.clearRect(0, 0, canvasElement.width, canvasElement.height);
    canvasCtx.drawImage(results.image, 0, 0, canvasElement.width, canvasElement.height);

    if (results.multiHandLandmarks && results.multiHandLandmarks.length > 0) {
        for (const landmarks of results.multiHandLandmarks) {
            drawConnectors(canvasCtx, landmarks, HAND_CONNECTIONS, {
                color: '#00FF00',
                lineWidth: 3
            });
            drawLandmarks(canvasCtx, landmarks, {
                color: '#FF0000',
                lineWidth: 2,
                radius: 5
            });

            const landmarkData = landmarks.map((lm, idx) => ({
                x: lm.x,
                y: lm.y,
                z: lm.z
            }));

            currentLandmarks = landmarkData;
            recognizeGesture(landmarkData);
        }
    } else {
        currentLandmarks = null;
        updateConfidence(0);
    }

    canvasCtx.restore();
}

async function recognizeGesture(landmarks) {
    const now = Date.now();
    if (now - lastRecognitionTime < 500) {
        return;
    }

    try {
        const response = await fetch('/api/recognize/', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
            },
            body: JSON.stringify({
                landmarks: landmarks,
                language: languageSelect.value
            })
        });

        const data = await response.json();

        if (data.recognized) {
            if (data.gesture !== lastRecognizedGesture) {
                lastRecognizedGesture = data.gesture;
                lastRecognitionTime = now;
                
                displayRecognition(data);
                addToHistory(data);
                
                if (data.is_emergency) {
                    playEmergencyAlert();
                }

                speakText(data.text, languageSelect.value);
            }
            
            updateConfidence(data.confidence);
        }
    } catch (error) {
        console.error('Recognition error:', error);
    }
}

function displayRecognition(data) {
    recognitionOutput.innerHTML = `
        <div class="recognized-text ${data.is_emergency ? 'emergency-text' : ''}">
            ${data.text}
        </div>
    `;
    
    if (data.is_emergency) {
        recognitionOutput.classList.add('emergency');
    } else {
        recognitionOutput.classList.remove('emergency');
    }
}

function addToHistory(data) {
    const time = new Date().toLocaleTimeString();
    const historyItem = document.createElement('div');
    historyItem.className = `history-item ${data.is_emergency ? 'emergency' : ''}`;
    historyItem.innerHTML = `
        <span class="timestamp">${time}</span>
        <div>${data.text}</div>
    `;
    
    historyOutput.insertBefore(historyItem, historyOutput.firstChild);
}

function updateConfidence(confidence) {
    const percent = Math.round(confidence * 100);
    confidenceFill.style.width = `${percent}%`;
    confidenceText.textContent = `${percent}%`;
    
    if (percent > 70) {
        confidenceFill.style.background = '#10b981';
    } else if (percent > 40) {
        confidenceFill.style.background = '#f59e0b';
    } else {
        confidenceFill.style.background = '#ef4444';
    }
}

function playEmergencyAlert() {
    try {
        const audioContext = new (window.AudioContext || window.webkitAudioContext)();
        const oscillator = audioContext.createOscillator();
        const gainNode = audioContext.createGain();
        
        oscillator.connect(gainNode);
        gainNode.connect(audioContext.destination);
        
        oscillator.frequency.value = 800;
        oscillator.type = 'sine';
        
        gainNode.gain.setValueAtTime(0.3, audioContext.currentTime);
        gainNode.gain.exponentialRampToValueAtTime(0.01, audioContext.currentTime + 0.5);
        
        oscillator.start(audioContext.currentTime);
        oscillator.stop(audioContext.currentTime + 0.5);
    } catch (e) {
        console.log('Audio alert not available');
    }
}

async function speakText(text, language) {
    try {
        const response = await fetch('/api/text-to-speech/', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
            },
            body: JSON.stringify({
                text: text,
                language: language
            })
        });

        const data = await response.json();
        
        if (data.success && data.audio) {
            const audio = new Audio('data:audio/mp3;base64,' + data.audio);
            audio.play();
        }
    } catch (error) {
        console.error('TTS error:', error);
        if ('speechSynthesis' in window) {
            const utterance = new SpeechSynthesisUtterance(text);
            utterance.lang = language === 'ta' ? 'ta-IN' : language === 'hi' ? 'hi-IN' : 'en-US';
            speechSynthesis.speak(utterance);
        }
    }
}

async function startCamera() {
    try {
        const stream = await navigator.mediaDevices.getUserMedia({
            video: {
                width: 640,
                height: 480,
                facingMode: 'user'
            }
        });

        videoElement.srcObject = stream;
        await videoElement.play();

        cameraStatus.classList.add('hidden');
        startBtn.disabled = true;
        stopBtn.disabled = false;
        isRunning = true;
        updateTrainingButtonsState(true);

        processVideo();
    } catch (error) {
        console.error('Camera error:', error);
        cameraStatus.innerHTML = `
            <span class="status-icon">⚠️</span>
            <span>Camera access denied. Please allow camera access.</span>
        `;
    }
}

async function processVideo() {
    if (!isRunning) return;

    await hands.send({ image: videoElement });
    requestAnimationFrame(processVideo);
}

function stopCamera() {
    isRunning = false;
    
    if (videoElement.srcObject) {
        videoElement.srcObject.getTracks().forEach(track => track.stop());
        videoElement.srcObject = null;
    }

    canvasCtx.clearRect(0, 0, canvasElement.width, canvasElement.height);
    cameraStatus.classList.remove('hidden');
    cameraStatus.innerHTML = `
        <span class="status-icon">📷</span>
        <span>Camera stopped. Click "Start Camera" to begin.</span>
    `;

    startBtn.disabled = false;
    stopBtn.disabled = true;
    lastRecognizedGesture = null;
    currentLandmarks = null;
    updateTrainingButtonsState(false);
}

function initSpeechRecognition() {
    if ('webkitSpeechRecognition' in window || 'SpeechRecognition' in window) {
        const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
        recognition = new SpeechRecognition();
        recognition.continuous = false;
        recognition.interimResults = true;

        recognition.onresult = (event) => {
            let transcript = '';
            for (let i = event.resultIndex; i < event.results.length; i++) {
                transcript += event.results[i][0].transcript;
            }
            doctorText.value = transcript;
        };

        recognition.onend = () => {
            isRecording = false;
            micBtn.classList.remove('recording');
            micBtn.innerHTML = '<span class="btn-icon">🎤</span> Use Microphone';
        };

        recognition.onerror = (event) => {
            console.error('Speech recognition error:', event.error);
            isRecording = false;
            micBtn.classList.remove('recording');
        };
    }
}

function toggleMicrophone() {
    if (!recognition) {
        alert('Speech recognition is not supported in this browser.');
        return;
    }

    if (isRecording) {
        recognition.stop();
        isRecording = false;
    } else {
        const lang = languageSelect.value;
        recognition.lang = lang === 'ta' ? 'ta-IN' : lang === 'hi' ? 'hi-IN' : 'en-US';
        recognition.start();
        isRecording = true;
        micBtn.classList.add('recording');
        micBtn.innerHTML = '<span class="btn-icon">🔴</span> Recording...';
    }
}

function speakDoctorResponse() {
    const text = doctorText.value.trim();
    if (!text) {
        alert('Please enter a response to speak.');
        return;
    }

    speakText(text, languageSelect.value);
}

function clearHistory() {
    historyOutput.innerHTML = '';
    recognitionOutput.innerHTML = `
        <div class="placeholder-text">
            Show hand signs to the camera to communicate
        </div>
    `;
    recognitionOutput.classList.remove('emergency');
    lastRecognizedGesture = null;
}

const SIGN_TEXTS = {
    'pain': { 'en': 'I am in pain', 'ta': 'எனக்கு வலிக்கிறது', 'hi': 'मुझे दर्द हो रहा है' },
    'chest_pain': { 'en': 'I have chest pain', 'ta': 'எனக்கு நெஞ்சு வலி', 'hi': 'मेरे सीने में दर्द है' },
    'breathing': { 'en': 'I have difficulty breathing', 'ta': 'எனக்கு மூச்சு விடுவதில் சிரமம்', 'hi': 'मुझे सांस लेने में कठिनाई हो रही है' },
    'help': { 'en': 'I need help', 'ta': 'எனக்கு உதவி வேண்டும்', 'hi': 'मुझे मदद चाहिए' },
    'head': { 'en': 'My head hurts', 'ta': 'என் தலை வலிக்கிறது', 'hi': 'मेरे सिर में दर्द है' },
    'dizzy': { 'en': 'I feel dizzy', 'ta': 'எனக்கு தலை சுற்றுகிறது', 'hi': 'मुझे चक्कर आ रहा है' },
    'stomach': { 'en': 'My stomach hurts', 'ta': 'என் வயிறு வலிக்கிறது', 'hi': 'मेरे पेट में दर्द है' },
    'yes': { 'en': 'Yes', 'ta': 'ஆம்', 'hi': 'हाँ' },
    'no': { 'en': 'No', 'ta': 'இல்லை', 'hi': 'नहीं' },
    'water': { 'en': 'I need water', 'ta': 'எனக்கு தண்ணீர் வேண்டும்', 'hi': 'मुझे पानी चाहिए' },
    'medicine': { 'en': 'I need medicine', 'ta': 'எனக்கு மருந்து வேண்டும்', 'hi': 'मुझे दवा चाहिए' },
    'thank_you': { 'en': 'Thank you', 'ta': 'நன்றி', 'hi': 'धन्यवाद' }
};

function handleManualSign(signId, isEmergency) {
    const language = languageSelect.value;
    const signTexts = SIGN_TEXTS[signId];
    if (!signTexts) return;
    
    const text = signTexts[language] || signTexts['en'];
    
    const data = {
        recognized: true,
        gesture: signId,
        text: text,
        confidence: 1.0,
        is_emergency: isEmergency === 'true',
        priority: isEmergency === 'true' ? 10 : 1
    };
    
    displayRecognition(data);
    addToHistory(data);
    updateConfidence(1.0);
    
    if (data.is_emergency) {
        playEmergencyAlert();
    }
    
    speakText(data.text, language);
}

function initManualButtons() {
    const manualBtns = document.querySelectorAll('.manual-sign-btn');
    manualBtns.forEach(btn => {
        btn.addEventListener('click', () => {
            const signId = btn.dataset.sign;
            const isEmergency = btn.dataset.emergency;
            
            btn.classList.add('active');
            setTimeout(() => btn.classList.remove('active'), 500);
            
            handleManualSign(signId, isEmergency);
        });
    });
}

let currentLandmarks = null;

function toggleTraining() {
    const content = document.getElementById('training-content');
    const toggle = document.getElementById('training-toggle');
    if (content.style.display === 'none') {
        content.style.display = 'block';
        toggle.textContent = '-';
        loadTrainingStats();
    } else {
        content.style.display = 'none';
        toggle.textContent = '+';
    }
}

async function loadTrainingStats() {
    try {
        const response = await fetch('/api/training-stats/');
        const data = await response.json();
        
        if (data.stats) {
            for (const [gesture, count] of Object.entries(data.stats)) {
                const countEl = document.getElementById(`count-${gesture}`);
                if (countEl) countEl.textContent = count;
            }
        }
        
        document.getElementById('sample-count').textContent = `Total Samples: ${data.total}`;
        
        const statusEl = document.getElementById('model-status');
        if (data.model_ready) {
            statusEl.textContent = 'Model: Trained';
            statusEl.classList.add('trained');
        } else {
            statusEl.textContent = 'Model: Not Trained';
            statusEl.classList.remove('trained');
        }
        
        const trainBtn = document.getElementById('trainModelBtn');
        trainBtn.disabled = data.total < 10;
        
    } catch (err) {
        console.error('Error loading training stats:', err);
    }
}

async function collectSample(gesture) {
    if (!currentLandmarks) {
        alert('No hand detected. Please show your hand to the camera.');
        return;
    }
    
    try {
        const response = await fetch('/api/collect-sample/', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                landmarks: currentLandmarks,
                label: gesture
            })
        });
        
        const data = await response.json();
        
        if (data.success) {
            const countEl = document.getElementById(`count-${gesture}`);
            if (countEl) countEl.textContent = data.count;
            
            const btn = document.querySelector(`[data-gesture="${gesture}"]`);
            if (btn) {
                btn.classList.add('recording');
                setTimeout(() => btn.classList.remove('recording'), 500);
            }
            
            loadTrainingStats();
        } else {
            alert(data.error || 'Failed to save sample');
        }
    } catch (err) {
        console.error('Error collecting sample:', err);
        alert('Error saving sample');
    }
}

async function trainModel() {
    const trainBtn = document.getElementById('trainModelBtn');
    trainBtn.disabled = true;
    trainBtn.textContent = 'Training...';
    
    try {
        const response = await fetch('/api/train/', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' }
        });
        
        const data = await response.json();
        
        if (data.success) {
            alert(`Model trained successfully with ${data.total_samples} samples!`);
            loadTrainingStats();
        } else {
            alert(data.error || 'Training failed');
        }
    } catch (err) {
        console.error('Error training model:', err);
        alert('Error training model');
    } finally {
        trainBtn.textContent = 'Train Model (min 10 samples, 2 gestures)';
        loadTrainingStats();
    }
}

async function clearTrainingData() {
    if (!confirm('Are you sure you want to clear all training data? This cannot be undone.')) {
        return;
    }
    
    try {
        const response = await fetch('/api/clear-training/', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' }
        });
        
        const data = await response.json();
        
        if (data.success) {
            alert(`Cleared ${data.deleted} training samples.`);
            loadTrainingStats();
        } else {
            alert(data.error || 'Failed to clear data');
        }
    } catch (err) {
        console.error('Error clearing data:', err);
        alert('Error clearing data');
    }
}

function updateTrainingButtonsState(enabled) {
    const trainBtns = document.querySelectorAll('.train-btn');
    trainBtns.forEach(btn => btn.disabled = !enabled);
}

function initTraining() {
    const trainBtns = document.querySelectorAll('.train-btn');
    trainBtns.forEach(btn => {
        btn.addEventListener('click', () => {
            const gesture = btn.dataset.gesture;
            collectSample(gesture);
        });
    });
    
    document.getElementById('trainModelBtn').addEventListener('click', trainModel);
    document.getElementById('clearTrainingBtn').addEventListener('click', clearTrainingData);
    
    document.getElementById('training-header-btn').addEventListener('click', toggleTraining);
}

document.addEventListener('DOMContentLoaded', () => {
    initializeHands();
    initSpeechRecognition();
    initManualButtons();
    initTraining();

    startBtn.addEventListener('click', startCamera);
    stopBtn.addEventListener('click', stopCamera);
    speakBtn.addEventListener('click', speakDoctorResponse);
    micBtn.addEventListener('click', toggleMicrophone);
    clearHistoryBtn.addEventListener('click', clearHistory);
});
