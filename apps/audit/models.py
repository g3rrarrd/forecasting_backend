from django.db import models

class AuditLog(models.Model):
    id_log = models.BigAutoField(primary_key=True)
    user = models.ForeignKey('users.User', on_delete=models.CASCADE, db_column='primary_compose')
    request = models.ForeignKey('engine.ForecastRequest', on_delete=models.SET_NULL, null=True, blank=True, db_column='id_request')
    action = models.CharField(max_length=50)
    detail = models.CharField(max_length=500, null=True, blank=True)
    ip_address = models.CharField(max_length=50, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'tbl_audit_log'