from django.db import models

class File(models.Model):
    compose_key = models.CharField(max_length=200, primary_key=True)
    user = models.ForeignKey('users.User', on_delete=models.CASCADE, db_column='primary_compose')
    name = models.CharField(max_length=100)
    file_type = models.CharField(max_length=50)
    size_kb = models.IntegerField(null=True, blank=True)
    storage_path = models.CharField(max_length=200)
    row_count = models.IntegerField(null=True, blank=True)
    column_names = models.CharField(max_length=500, null=True, blank=True)
    date_column = models.CharField(max_length=50, null=True, blank=True)
    target_column = models.CharField(max_length=50, null=True, blank=True)
    date_add = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'tbl_file'