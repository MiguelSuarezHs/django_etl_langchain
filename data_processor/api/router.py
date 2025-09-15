from .view import ProcessFileView
from django.urls import path

urlpatterns = [
    path('process-file/', ProcessFileView.as_view(), name='process-file'),
]