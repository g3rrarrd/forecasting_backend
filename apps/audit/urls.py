from django.urls import path
from . import views

urlpatterns = [
    # ─── Crear log ────────────────────────────────────────────────────────────
    path('log/', views.create_log, name='create_log'),

    # ─── Logs por usuario ─────────────────────────────────────────────────────
    path('<str:primary_compose>/logs/', views.list_logs, name='list_logs'),

    # ─── Logs por request de forecast ─────────────────────────────────────────
    path('request/<int:id_request>/logs/', views.list_logs_by_request, name='list_logs_by_request'),

    # ─── Log individual ───────────────────────────────────────────────────────
    path('logs/<int:id_log>/', views.get_log, name='get_log'),
    path('logs/<int:id_log>/delete/', views.delete_log, name='delete_log'),
]
