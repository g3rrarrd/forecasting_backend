from django.urls import path
from . import views

urlpatterns = [
    # ─── Files ────────────────────────────────────────────────────────────────
    path('<str:primary_compose>/upload/', views.upload_file, name='upload_file'),
    path('<str:primary_compose>/files/', views.list_files, name='list_files'),
    path('<str:primary_compose>/files/<str:compose_key>/', views.get_file, name='get_file'),
    path('<str:primary_compose>/files/<str:compose_key>/update/', views.update_file_metadata, name='update_file_metadata'),
    path('<str:primary_compose>/files/<str:compose_key>/delete/', views.delete_file, name='delete_file'),
]
