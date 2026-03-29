import json
import base64
import os
import uuid
import time
import threading
import pickle
from io import BytesIO

import numpy as np
from sklearn.neighbors import KNeighborsClassifier
from sklearn.preprocessing import StandardScaler
from gtts import gTTS
from django.shortcuts import render
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.conf import settings

ml_model = None
ml_scaler = None
ml_model_lock = threading.Lock()
MODEL_PATH = 'gesture_model.pkl'
SCALER_PATH = 'gesture_scaler.pkl'

def load_ml_model():
    global ml_model, ml_scaler
    try:
        if os.path.exists(MODEL_PATH) and os.path.exists(SCALER_PATH):
            with open(MODEL_PATH, 'rb') as f:
                ml_model = pickle.load(f)
            with open(SCALER_PATH, 'rb') as f:
                ml_scaler = pickle.load(f)
            print("ML model loaded successfully")
            return True
    except Exception as e:
        print(f"Error loading ML model: {e}")
    return False

load_ml_model()

EMERGENCY_SIGNS = {
    'pain': {
        'en': 'I am in pain',
        'ta': 'எனக்கு வலிக்கிறது',
        'hi': 'मुझे दर्द हो रहा है',
        'priority': 5,
        'is_emergency': True
    },
    'chest_pain': {
        'en': 'I have chest pain',
        'ta': 'எனக்கு நெஞ்சு வலி',
        'hi': 'मेरे सीने में दर्द है',
        'priority': 10,
        'is_emergency': True
    },
    'breathing': {
        'en': 'I have difficulty breathing',
        'ta': 'எனக்கு மூச்சு விடுவதில் சிரமம்',
        'hi': 'मुझे सांस लेने में कठिनाई हो रही है',
        'priority': 10,
        'is_emergency': True
    },
    'dizzy': {
        'en': 'I feel dizzy',
        'ta': 'எனக்கு தலை சுற்றுகிறது',
        'hi': 'मुझे चक्कर आ रहा है',
        'priority': 7,
        'is_emergency': True
    },
    'head': {
        'en': 'My head hurts',
        'ta': 'என் தலை வலிக்கிறது',
        'hi': 'मेरे सिर में दर्द है',
        'priority': 6,
        'is_emergency': True
    },
    'stomach': {
        'en': 'My stomach hurts',
        'ta': 'என் வயிறு வலிக்கிறது',
        'hi': 'मेरे पेट में दर्द है',
        'priority': 5,
        'is_emergency': True
    },
    'yes': {
        'en': 'Yes',
        'ta': 'ஆம்',
        'hi': 'हाँ',
        'priority': 1,
        'is_emergency': False
    },
    'no': {
        'en': 'No',
        'ta': 'இல்லை',
        'hi': 'नहीं',
        'priority': 1,
        'is_emergency': False
    },
    'help': {
        'en': 'I need help',
        'ta': 'எனக்கு உதவி வேண்டும்',
        'hi': 'मुझे मदद चाहिए',
        'priority': 8,
        'is_emergency': True
    },
    'water': {
        'en': 'I need water',
        'ta': 'எனக்கு தண்ணீர் வேண்டும்',
        'hi': 'मुझे पानी चाहिए',
        'priority': 3,
        'is_emergency': False
    },
    'medicine': {
        'en': 'I need medicine',
        'ta': 'எனக்கு மருந்து வேண்டும்',
        'hi': 'मुझे दवा चाहिए',
        'priority': 4,
        'is_emergency': False
    },
    'thank_you': {
        'en': 'Thank you',
        'ta': 'நன்றி',
        'hi': 'धन्यवाद',
        'priority': 1,
        'is_emergency': False
    }
}

GESTURE_PATTERNS = {
    'thumbs_up': 'yes',
    'thumbs_down': 'no',
    'fist': 'pain',
    'open_palm': 'help',
    'pointing_up': 'head',
    'peace_sign': 'thank_you',
    'hand_on_chest': 'chest_pain',
    'waving': 'help',
}


def home(request):
    return render(request, 'home.html')


def translator(request):
    return render(request, 'translator.html', {
        'emergency_signs': EMERGENCY_SIGNS
    })


def about(request):
    return render(request, 'about.html')


def analyze_finger_states(landmarks):
    """
    Pre-analyze each finger's state (extended/curled) from landmarks.
    Returns a dictionary with finger states and thumb direction.
    Uses robust detection that works with different hand orientations.
    """
    wrist = landmarks[0]
    thumb_cmc = landmarks[1]
    thumb_mcp = landmarks[2]
    thumb_ip = landmarks[3]
    thumb_tip = landmarks[4]
    
    index_mcp = landmarks[5]
    index_pip = landmarks[6]
    index_dip = landmarks[7]
    index_tip = landmarks[8]
    
    middle_mcp = landmarks[9]
    middle_pip = landmarks[10]
    middle_dip = landmarks[11]
    middle_tip = landmarks[12]
    
    ring_mcp = landmarks[13]
    ring_pip = landmarks[14]
    ring_dip = landmarks[15]
    ring_tip = landmarks[16]
    
    pinky_mcp = landmarks[17]
    pinky_pip = landmarks[18]
    pinky_dip = landmarks[19]
    pinky_tip = landmarks[20]
    
    palm_center_y = (index_mcp['y'] + middle_mcp['y'] + ring_mcp['y'] + pinky_mcp['y']) / 4
    palm_center_x = (index_mcp['x'] + pinky_mcp['x']) / 2
    
    def finger_extended(tip, dip, pip, mcp):
        tip_above_pip = tip['y'] < pip['y'] - 0.02
        tip_above_mcp = tip['y'] < mcp['y']
        return tip_above_pip and tip_above_mcp
    
    def finger_curled(tip, dip, pip, mcp):
        tip_below_pip = tip['y'] >= pip['y'] - 0.02
        tip_near_palm = abs(tip['y'] - mcp['y']) < 0.15
        return tip_below_pip or tip_near_palm
    
    index_ext = finger_extended(index_tip, index_dip, index_pip, index_mcp)
    middle_ext = finger_extended(middle_tip, middle_dip, middle_pip, middle_mcp)
    ring_ext = finger_extended(ring_tip, ring_dip, ring_pip, ring_mcp)
    pinky_ext = finger_extended(pinky_tip, pinky_dip, pinky_pip, pinky_mcp)
    
    index_curl = finger_curled(index_tip, index_dip, index_pip, index_mcp)
    middle_curl = finger_curled(middle_tip, middle_dip, middle_pip, middle_mcp)
    ring_curl = finger_curled(ring_tip, ring_dip, ring_pip, ring_mcp)
    pinky_curl = finger_curled(pinky_tip, pinky_dip, pinky_pip, pinky_mcp)
    
    thumb_vertical_dist = wrist['y'] - thumb_tip['y']
    thumb_extended_up = thumb_tip['y'] < thumb_ip['y'] < thumb_mcp['y']
    thumb_extended_down = thumb_tip['y'] > thumb_ip['y'] > thumb_mcp['y']
    
    thumb_up = thumb_vertical_dist > 0.18 and thumb_extended_up
    thumb_down = thumb_vertical_dist < -0.12 and thumb_extended_down
    
    return {
        'index': 'EXTENDED' if index_ext else ('CURLED' if index_curl else 'PARTIAL'),
        'middle': 'EXTENDED' if middle_ext else ('CURLED' if middle_curl else 'PARTIAL'),
        'ring': 'EXTENDED' if ring_ext else ('CURLED' if ring_curl else 'PARTIAL'),
        'pinky': 'EXTENDED' if pinky_ext else ('CURLED' if pinky_curl else 'PARTIAL'),
        'thumb_direction': 'UP' if thumb_up else ('DOWN' if thumb_down else 'NEUTRAL'),
        'extended_count': sum([index_ext, middle_ext, ring_ext, pinky_ext]),
        'curled_count': sum([index_curl, middle_curl, ring_curl, pinky_curl])
    }


def classify_gesture_accurate(landmarks):
    """
    Accurate rule-based gesture classification using pre-analyzed finger states.
    No external API needed - fast and reliable.
    """
    if not landmarks or len(landmarks) < 21:
        return None, 0.0
    
    try:
        fs = analyze_finger_states(landmarks)
        
        ext = fs['extended_count']
        curl = fs['curled_count']
        thumb = fs['thumb_direction']
        
        idx = fs['index']
        mid = fs['middle']
        ring = fs['ring']
        pinky = fs['pinky']
        
        gesture = None
        confidence = 0.0
        
        if ext >= 3:
            gesture = 'help'
            confidence = 0.92
        
        elif idx == 'EXTENDED' and mid == 'EXTENDED' and ring == 'CURLED' and pinky == 'CURLED':
            gesture = 'thank_you'
            confidence = 0.90
        
        elif idx == 'EXTENDED' and mid == 'CURLED' and ring == 'CURLED' and pinky == 'CURLED':
            gesture = 'head'
            confidence = 0.88
        
        elif curl >= 3 and thumb == 'UP':
            gesture = 'yes'
            confidence = 0.92
        
        elif curl >= 3 and thumb == 'DOWN':
            gesture = 'no'
            confidence = 0.92
        
        elif curl >= 3 and thumb == 'NEUTRAL':
            gesture = 'pain'
            confidence = 0.90
        
        elif curl >= 3:
            gesture = 'pain'
            confidence = 0.85
        
        if gesture:
            print(f"Gesture: {ext}ext/{curl}curl, thumb={thumb} -> {gesture} ({confidence})")
            return gesture, confidence
        
        return None, 0.0
        
    except Exception as e:
        print(f"Classification error: {e}")
        return None, 0.0


def classify_gesture_fallback(landmarks):
    """
    Fallback rule-based classification when OpenAI is unavailable.
    """
    if not landmarks or len(landmarks) < 21:
        return None, 0.0
    
    try:
        wrist = landmarks[0]
        thumb_tip = landmarks[4]
        thumb_ip = landmarks[3]
        thumb_mcp = landmarks[2]
        index_tip = landmarks[8]
        index_pip = landmarks[6]
        index_mcp = landmarks[5]
        middle_tip = landmarks[12]
        middle_pip = landmarks[10]
        middle_mcp = landmarks[9]
        ring_tip = landmarks[16]
        ring_pip = landmarks[14]
        ring_mcp = landmarks[13]
        pinky_tip = landmarks[20]
        pinky_pip = landmarks[18]
        pinky_mcp = landmarks[17]
        
        def is_open(tip, pip, mcp):
            return tip['y'] < pip['y'] and tip['y'] < mcp['y']
        
        def is_closed(tip, pip, mcp):
            return tip['y'] >= pip['y'] - 0.02
        
        open_count = sum([
            is_open(index_tip, index_pip, index_mcp),
            is_open(middle_tip, middle_pip, middle_mcp),
            is_open(ring_tip, ring_pip, ring_mcp),
            is_open(pinky_tip, pinky_pip, pinky_mcp)
        ])
        
        closed_count = sum([
            is_closed(index_tip, index_pip, index_mcp),
            is_closed(middle_tip, middle_pip, middle_mcp),
            is_closed(ring_tip, ring_pip, ring_mcp),
            is_closed(pinky_tip, pinky_pip, pinky_mcp)
        ])
        
        thumb_up = thumb_tip['y'] < thumb_ip['y'] and thumb_tip['y'] < wrist['y'] - 0.05
        thumb_down = thumb_tip['y'] > thumb_ip['y'] and thumb_tip['y'] > wrist['y'] + 0.03
        
        if open_count >= 3:
            return 'help', 0.85
        
        if closed_count >= 3:
            if thumb_up:
                return 'yes', 0.85
            elif thumb_down:
                return 'no', 0.85
            else:
                return 'pain', 0.85
        
        return None, 0.0
        
    except Exception as e:
        print(f"Fallback classification error: {e}")
        return None, 0.0


@csrf_exempt
def recognize_sign(request):
    if request.method != 'POST':
        return JsonResponse({'error': 'POST required'}, status=405)
    
    try:
        data = json.loads(request.body)
        landmarks = data.get('landmarks', [])
        language = data.get('language', 'en')
        
        if not landmarks:
            return JsonResponse({'recognized': False})
        
        gesture_type, confidence = None, 0.0
        
        if ml_model is not None:
            gesture_type, confidence = classify_gesture_ml(landmarks)
        
        if gesture_type is None:
            gesture_type, confidence = classify_gesture_accurate(landmarks)
        
        if gesture_type and gesture_type in EMERGENCY_SIGNS:
            sign_data = EMERGENCY_SIGNS[gesture_type]
            text = sign_data.get(language, sign_data['en'])
            
            return JsonResponse({
                'recognized': True,
                'gesture': gesture_type,
                'text': text,
                'confidence': confidence,
                'is_emergency': sign_data['is_emergency'],
                'priority': sign_data['priority']
            })
        
        return JsonResponse({'recognized': False})
    
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)


@csrf_exempt
def text_to_speech(request):
    if request.method != 'POST':
        return JsonResponse({'error': 'POST required'}, status=405)
    
    try:
        data = json.loads(request.body)
        text = data.get('text', '')
        language = data.get('language', 'en')
        
        if not text:
            return JsonResponse({'error': 'No text provided'}, status=400)
        
        lang_map = {'en': 'en', 'ta': 'ta', 'hi': 'hi'}
        gtts_lang = lang_map.get(language, 'en')
        
        tts = gTTS(text=text, lang=gtts_lang)
        audio_buffer = BytesIO()
        tts.write_to_fp(audio_buffer)
        audio_buffer.seek(0)
        
        audio_base64 = base64.b64encode(audio_buffer.read()).decode('utf-8')
        
        return JsonResponse({
            'success': True,
            'audio': audio_base64
        })
    
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)


@csrf_exempt
def speech_to_text(request):
    if request.method != 'POST':
        return JsonResponse({'error': 'POST required'}, status=405)
    
    try:
        data = json.loads(request.body)
        text = data.get('text', '')
        language = data.get('language', 'en')
        
        return JsonResponse({
            'success': True,
            'text': text,
            'language': language
        })
    
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)


def get_emergency_signs(request):
    language = request.GET.get('language', 'en')
    
    signs = []
    for key, data in EMERGENCY_SIGNS.items():
        signs.append({
            'id': key,
            'text': data.get(language, data['en']),
            'is_emergency': data['is_emergency'],
            'priority': data['priority']
        })
    
    signs.sort(key=lambda x: -x['priority'])
    
    return JsonResponse({'signs': signs})


def landmarks_to_features(landmarks):
    """Convert 21 landmarks to feature vector for ML."""
    features = []
    wrist = landmarks[0]
    for lm in landmarks:
        features.append(lm['x'] - wrist['x'])
        features.append(lm['y'] - wrist['y'])
    return features


def classify_gesture_ml(landmarks):
    """Use trained ML model to classify gesture."""
    global ml_model, ml_scaler
    
    if ml_model is None or ml_scaler is None:
        return None, 0.0
    
    try:
        features = landmarks_to_features(landmarks)
        features_scaled = ml_scaler.transform([features])
        
        prediction = ml_model.predict(features_scaled)[0]
        probabilities = ml_model.predict_proba(features_scaled)[0]
        confidence = max(probabilities)
        
        return prediction, float(confidence)
    except Exception as e:
        print(f"ML classification error: {e}")
        return None, 0.0


@csrf_exempt
def collect_training_sample(request):
    """Collect a labeled training sample."""
    if request.method != 'POST':
        return JsonResponse({'error': 'POST required'}, status=405)
    
    try:
        from .models import GestureTrainingSample
        
        data = json.loads(request.body)
        landmarks = data.get('landmarks', [])
        label = data.get('label', '')
        
        if not landmarks or len(landmarks) < 21:
            return JsonResponse({'error': 'Invalid landmarks'}, status=400)
        
        if not label or label not in EMERGENCY_SIGNS:
            return JsonResponse({'error': 'Invalid label'}, status=400)
        
        sample = GestureTrainingSample.objects.create(
            gesture_label=label,
            landmarks_json=json.dumps(landmarks)
        )
        
        count = GestureTrainingSample.objects.filter(gesture_label=label).count()
        
        return JsonResponse({
            'success': True,
            'sample_id': sample.id,
            'label': label,
            'count': count
        })
    
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)


@csrf_exempt
def train_model(request):
    """Train ML model from collected samples."""
    if request.method != 'POST':
        return JsonResponse({'error': 'POST required'}, status=405)
    
    global ml_model, ml_scaler
    
    try:
        from .models import GestureTrainingSample
        
        samples = GestureTrainingSample.objects.all()
        
        if samples.count() < 10:
            return JsonResponse({
                'error': f'Need at least 10 samples to train. Have {samples.count()}.'
            }, status=400)
        
        X = []
        y = []
        
        for sample in samples:
            landmarks = json.loads(sample.landmarks_json)
            features = landmarks_to_features(landmarks)
            X.append(features)
            y.append(sample.gesture_label)
        
        X = np.array(X)
        y = np.array(y)
        
        labels, counts = np.unique(y, return_counts=True)
        if len(labels) < 2:
            return JsonResponse({
                'error': 'Need samples from at least 2 different gestures'
            }, status=400)
        
        scaler = StandardScaler()
        X_scaled = scaler.fit_transform(X)
        
        model = KNeighborsClassifier(n_neighbors=min(5, len(X)//2), weights='distance')
        model.fit(X_scaled, y)
        
        with ml_model_lock:
            ml_model = model
            ml_scaler = scaler
            
            with open(MODEL_PATH, 'wb') as f:
                pickle.dump(model, f)
            with open(SCALER_PATH, 'wb') as f:
                pickle.dump(scaler, f)
        
        label_counts = {label: int(count) for label, count in zip(labels, counts)}
        
        return JsonResponse({
            'success': True,
            'total_samples': len(X),
            'gestures': label_counts,
            'message': 'Model trained successfully!'
        })
    
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)


def get_training_stats(request):
    """Get training sample statistics."""
    try:
        from .models import GestureTrainingSample
        
        stats = {}
        for label in EMERGENCY_SIGNS.keys():
            stats[label] = GestureTrainingSample.objects.filter(gesture_label=label).count()
        
        total = sum(stats.values())
        model_ready = ml_model is not None
        
        return JsonResponse({
            'stats': stats,
            'total': total,
            'model_ready': model_ready
        })
    
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)


@csrf_exempt
def clear_training_data(request):
    """Clear all training samples."""
    if request.method != 'POST':
        return JsonResponse({'error': 'POST required'}, status=405)
    
    try:
        from .models import GestureTrainingSample
        
        count = GestureTrainingSample.objects.count()
        GestureTrainingSample.objects.all().delete()
        
        global ml_model, ml_scaler
        ml_model = None
        ml_scaler = None
        
        if os.path.exists(MODEL_PATH):
            os.remove(MODEL_PATH)
        if os.path.exists(SCALER_PATH):
            os.remove(SCALER_PATH)
        
        return JsonResponse({
            'success': True,
            'deleted': count
        })
    
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)
