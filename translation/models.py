from django.db import models

class SignGesture(models.Model):
    name = models.CharField(max_length=100)
    name_tamil = models.CharField(max_length=100, blank=True)
    name_hindi = models.CharField(max_length=100, blank=True)
    description = models.TextField(blank=True)
    is_emergency = models.BooleanField(default=False)
    priority = models.IntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-priority', 'name']

    def __str__(self):
        return self.name


class TranslationSession(models.Model):
    session_id = models.CharField(max_length=100, unique=True)
    started_at = models.DateTimeField(auto_now_add=True)
    ended_at = models.DateTimeField(null=True, blank=True)
    language = models.CharField(max_length=20, default='en')
    is_active = models.BooleanField(default=True)

    def __str__(self):
        return f"Session {self.session_id}"


class RecognitionEvent(models.Model):
    session = models.ForeignKey(TranslationSession, on_delete=models.CASCADE, related_name='events')
    gesture = models.ForeignKey(SignGesture, on_delete=models.CASCADE, null=True, blank=True)
    recognized_text = models.CharField(max_length=500)
    confidence = models.FloatField(default=0.0)
    timestamp = models.DateTimeField(auto_now_add=True)
    is_emergency = models.BooleanField(default=False)

    class Meta:
        ordering = ['-timestamp']

    def __str__(self):
        return f"{self.recognized_text} ({self.confidence:.2f})"


class DoctorResponse(models.Model):
    session = models.ForeignKey(TranslationSession, on_delete=models.CASCADE, related_name='responses')
    speech_text = models.TextField()
    translated_text = models.TextField(blank=True)
    language = models.CharField(max_length=20, default='en')
    timestamp = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-timestamp']

    def __str__(self):
        return f"Response: {self.speech_text[:50]}..."


class GestureTrainingSample(models.Model):
    gesture_label = models.CharField(max_length=50)
    landmarks_json = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.gesture_label} sample"
