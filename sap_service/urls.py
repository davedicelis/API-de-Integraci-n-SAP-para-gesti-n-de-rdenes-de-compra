from django.urls import path
from . import views

urlpatterns = [
    path('providers/', views.get_providers, name='sap_providers'),
    path('circuit-breaker/status/', views.circuit_breaker_status, name='circuit_breaker_status'),
]