from django.db import models

class ForecastingModel(models.Model):
    id_model = models.AutoField(primary_key=True)
    name = models.CharField(max_length=50)
    description = models.CharField(max_length=200, null=True, blank=True)
    hyperparameters_schema = models.CharField(max_length=500, null=True, blank=True)
    requires_date_col = models.BooleanField(default=True)
    requires_target_col = models.BooleanField(default=True)

    class Meta:
        db_table = 'tbl_model'

class Status(models.Model):
    id_status = models.AutoField(primary_key=True)
    status = models.CharField(max_length=50)
    description = models.CharField(max_length=100, null=True, blank=True)

    class Meta:
        db_table = 'tbl_status'

class ForecastRequest(models.Model):
    id_request = models.BigAutoField(primary_key=True)
    user = models.ForeignKey('users.User', on_delete=models.CASCADE, db_column='primary_compose')
    model = models.ForeignKey(ForecastingModel, on_delete=models.PROTECT, db_column='id_model')
    status = models.ForeignKey(Status, on_delete=models.PROTECT, db_column='id_status')
    file = models.ForeignKey('data_manager.File', on_delete=models.CASCADE, db_column='compose_key_file')
    model_params = models.CharField(max_length=500, null=True, blank=True)
    forecast_horizon = models.IntegerField()
    frequency = models.CharField(max_length=50)
    date_request = models.DateTimeField(auto_now_add=True)
    date_process = models.DateTimeField(null=True, blank=True)
    date_success = models.DateTimeField(null=True, blank=True)
    error_message = models.CharField(max_length=500, null=True, blank=True)

    class Meta:
        db_table = 'tbl_requests'

class ForecastResult(models.Model):
    request = models.ForeignKey(ForecastRequest, on_delete=models.CASCADE, db_column='id_request')
    user = models.ForeignKey('users.User', on_delete=models.CASCADE, db_column='primary_compose')
    result_name = models.CharField(max_length=100)
    storage_path = models.CharField(max_length=200, null=True, blank=True)
    metric_mae = models.FloatField(null=True, blank=True)
    metric_rmse = models.FloatField(null=True, blank=True)
    metric_mape = models.FloatField(null=True, blank=True)
    rows_predicted = models.IntegerField(null=True, blank=True)
    date_create = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'tbl_results'
        constraints = [
            models.UniqueConstraint(fields=['request', 'user'], name='pk_tbl_results')
        ]

class ForecastRow(models.Model):
    id_forecast = models.BigAutoField(primary_key=True)
    request = models.ForeignKey(ForecastRequest, on_delete=models.CASCADE, db_column='id_request')
    forecast_date = models.DateTimeField()
    predicted_value = models.FloatField()
    lower_bound = models.FloatField(null=True, blank=True)
    upper_bound = models.FloatField(null=True, blank=True)

    class Meta:
        db_table = 'tbl_forecast_rows'