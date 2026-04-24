from django.contrib import admin
from .models import User, Organization, Tier, UserXTier, OrganizationXTier


@admin.register(Organization)
class OrganizationAdmin(admin.ModelAdmin):
    list_display = ('id_organization', 'name', 'size', 'industry', 'contact_email')
    search_fields = ('name', 'industry', 'contact_email')
    list_filter = ('industry',)


@admin.register(Tier)
class TierAdmin(admin.ModelAdmin):
    list_display = (
        'id_tier', 'name', 'price', 'duration_days',
        'max_requests_month', 'max_file_size_mb',
        'max_files_stored', 'allow_api_access'
    )
    list_filter = ('allow_api_access',)
    search_fields = ('name',)


@admin.register(User)
class UserAdmin(admin.ModelAdmin):
    list_display = (
        'primary_compose', 'nickname', 'email', 'name', 'last_name',
        'organization', 'create_date', 'last_connection', 'disable',
        'receive_notification'
    )
    list_filter = ('disable', 'receive_notification', 'organization')
    search_fields = ('nickname', 'email', 'name', 'last_name')
    readonly_fields = ('primary_compose', 'compose_key', 'create_date')


@admin.register(UserXTier)
class UserXTierAdmin(admin.ModelAdmin):
    list_display = ('user', 'tier', 'date_purchase', 'date_limit', 'requests_used')
    list_filter = ('tier',)
    search_fields = ('user__nickname', 'tier__name')


@admin.register(OrganizationXTier)
class OrganizationXTierAdmin(admin.ModelAdmin):
    list_display = ('organization', 'tier', 'date_purchase', 'date_limit', 'requests_used')
    list_filter = ('tier',)
    search_fields = ('organization__name', 'tier__name')