from django.urls import path
from . import views

urlpatterns = [
    # ─── Forecasting Models (catálogo) ────────────────────────────────────────
    path('models/', views.list_models, name='list_models'),
    path('models/register/', views.register_model, name='register_model'),
    path('models/<int:id_model>/', views.get_model, name='get_model'),

    # ─── Statuses (catálogo) ──────────────────────────────────────────────────
    path('statuses/', views.list_statuses, name='list_statuses'),

    # ─── Forecast Requests (por usuario) ─────────────────────────────────────
    path('<str:primary_compose>/requests/', views.create_forecast_request, name='create_forecast_request'),
    path('<str:primary_compose>/requests/list/', views.list_forecast_requests, name='list_forecast_requests'),
    path('<str:primary_compose>/results/', views.list_user_results, name='list_user_results'),

    # ─── Forecast Requests (por id_request) ───────────────────────────────────
    path('requests/<int:id_request>/', views.get_forecast_request, name='get_forecast_request'),
    path('requests/<int:id_request>/status/', views.update_forecast_request_status, name='update_forecast_request_status'),
    path('requests/<int:id_request>/delete/', views.delete_forecast_request, name='delete_forecast_request'),

    # ─── Forecast Results ─────────────────────────────────────────────────────
    path('requests/<int:id_request>/result/', views.get_forecast_result, name='get_forecast_result'),
    path('requests/<int:id_request>/result/create/', views.create_forecast_result, name='create_forecast_result'),

    # ─── Forecast Rows ────────────────────────────────────────────────────────
    path('requests/<int:id_request>/rows/', views.get_forecast_rows, name='get_forecast_rows'),
    path('requests/<int:id_request>/rows/save/', views.save_forecast_rows, name='save_forecast_rows'),
    path('requests/<int:id_request>/rows/delete/', views.delete_forecast_rows, name='delete_forecast_rows'),
]
