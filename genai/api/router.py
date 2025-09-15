from rest_framework.urls import urlpatterns
from .view import AgentETLQueryView
from django.urls import path

urlpatterns = [
    path('agent-etl-query/', AgentETLQueryView.as_view(), name='agent-etl-query'),
]