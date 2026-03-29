from django.urls import path
from . import views

urlpatterns = [
    path('', views.home, name='home'),
    path('translator/', views.translator, name='translator'),
    path('about/', views.about, name='about'),
    path('api/recognize/', views.recognize_sign, name='recognize_sign'),
    path('api/text-to-speech/', views.text_to_speech, name='text_to_speech'),
    path('api/speech-to-text/', views.speech_to_text, name='speech_to_text'),
    path('api/emergency-signs/', views.get_emergency_signs, name='emergency_signs'),
    path('api/collect-sample/', views.collect_training_sample, name='collect_sample'),
    path('api/train/', views.train_model, name='train_model'),
    path('api/training-stats/', views.get_training_stats, name='training_stats'),
    path('api/clear-training/', views.clear_training_data, name='clear_training'),
]
