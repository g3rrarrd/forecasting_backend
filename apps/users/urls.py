from django.urls import path
from . import views

urlpatterns = [
    # ─── Auth ────────────────────────────────────────────────────────────────
    path('register/', views.register, name='register'),
    path('login/', views.login, name='login'),
    path('refresh-token/', views.refresh_token, name='refresh_token'),

    # ─── Users ───────────────────────────────────────────────────────────────
    path('list/', views.list_users, name='list_users'),
    path('<str:primary_compose>/', views.get_user, name='get_user'),
    path('<str:primary_compose>/update/', views.update_user, name='update_user'),
    path('<str:primary_compose>/delete/', views.delete_user, name='delete_user'),
    path('<str:primary_compose>/tier/', views.get_user_tier, name='get_user_tier'),
    path('<str:primary_compose>/tier/purchase/', views.purchase_tier, name='purchase_tier'),

    # ─── Tiers ───────────────────────────────────────────────────────────────
    path('tier/list/', views.list_tiers, name='list_tiers'),
    path('tier/register/', views.register_tier, name='register_tier'),
    path('tier/<int:id_tier>/update/', views.update_tier, name='update_tier'),
    path('tier/<int:id_tier>/delete/', views.delete_tier, name='delete_tier'),

    # ─── Organizations ────────────────────────────────────────────────────────
    path('organization/list/', views.list_organizations, name='list_organizations'),
    path('organization/register/', views.register_organization, name='register_organization'),
    path('organization/<int:id_organization>/', views.get_organization, name='get_organization'),
    path('organization/<int:id_organization>/update/', views.update_organization, name='update_organization'),
    path('organization/<int:id_organization>/delete/', views.delete_organization, name='delete_organization'),
    path('organization/<int:id_organization>/tier/', views.get_organization_tier, name='get_organization_tier'),
    path('organization/<int:id_organization>/tier/purchase/', views.purchase_organization_tier, name='purchase_organization_tier'),
    path('organization/<int:id_organization>/tier/update/', views.update_organization_tier, name='update_organization_tier'),
    path('organization/<int:id_organization>/tier/delete/', views.delete_organization_tier, name='delete_organization_tier'),

    # ─── Payment Methods ─────────────────────────────────────────────────────
    path('<str:primary_compose>/payment-methods/', views.list_payment_methods, name='list_payment_methods'),
    path('<str:primary_compose>/payment-methods/register/', views.register_payment_method, name='register_payment_method'),
    path('<str:primary_compose>/payment-methods/<int:id_method_pay>/update/', views.update_payment_method, name='update_payment_method'),
    path('<str:primary_compose>/payment-methods/<int:id_method_pay>/delete/', views.delete_payment_method, name='delete_payment_method'),

    # ─── Transactions ─────────────────────────────────────────────────────────
    path('<str:primary_compose>/transactions/', views.list_transactions, name='list_transactions'),
    path('transactions/register/', views.register_transaction, name='register_transaction'),
    path('transactions/<int:id_transaction>/', views.get_transaction, name='get_transaction'),
    path('transactions/<int:id_transaction>/update/', views.update_transaction, name='update_transaction'),
    path('transactions/<int:id_transaction>/delete/', views.delete_transaction, name='delete_transaction'),
]