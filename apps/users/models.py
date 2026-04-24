from django.db import models

class Organization(models.Model):
    id_organization = models.AutoField(primary_key=True)
    name = models.CharField(max_length=100)
    size = models.IntegerField(null=True, blank=True)
    industry = models.CharField(max_length=200, null=True, blank=True)
    contact_email = models.EmailField(max_length=100, null=True, blank=True)
    owner = models.ForeignKey(
        'User',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='owned_organizations',
        db_column='owner_id',
    )

    class Meta:
        db_table = 'tbl_organization'

class Tier(models.Model):
    id_tier = models.AutoField(primary_key=True)
    name = models.CharField(max_length=100)
    price = models.FloatField()
    duration_days = models.IntegerField()
    max_requests_month = models.IntegerField()
    max_file_size_mb = models.IntegerField()
    max_files_stored = models.IntegerField()
    allow_api_access = models.BooleanField(default=False)

    class Meta:
        db_table = 'tbl_tier'

class User(models.Model):
    # Definimos primary_compose directamente como la PK
    primary_compose = models.CharField(max_length=100, primary_key=True)
    compose_key = models.CharField(max_length=300)
    organization = models.ForeignKey(Organization, on_delete=models.SET_NULL, null=True, blank=True, db_column='id_organization')
    name = models.CharField(max_length=100)
    last_name = models.CharField(max_length=100)
    nickname = models.CharField(max_length=50, unique=True)
    email = models.EmailField(max_length=100, unique=True)
    password = models.CharField(max_length=200)
    create_date = models.DateTimeField(auto_now_add=True)
    last_connection = models.DateTimeField(null=True, blank=True)
    disable = models.BooleanField(default=False)
    receive_notification = models.BooleanField(default=True)

    class Meta:
        db_table = 'tbl_user'

class UserXTier(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, db_column='primary_compose')
    tier = models.ForeignKey(Tier, on_delete=models.CASCADE, db_column='id_tier')
    date_purchase = models.DateTimeField()
    date_limit = models.DateTimeField(null=True, blank=True)
    requests_used = models.IntegerField(default=0)

    class Meta:
        db_table = 'user_x_tier'
        constraints = [
            models.UniqueConstraint(fields=['user', 'tier', 'date_purchase'], name='pk_user_x_tier')
        ]

class OrganizationXTier(models.Model):
    organization = models.ForeignKey(Organization, on_delete=models.CASCADE, db_column='id_organization')
    tier = models.ForeignKey(Tier, on_delete=models.CASCADE, db_column='id_tier')
    date_purchase = models.DateTimeField()
    date_limit = models.DateTimeField(null=True, blank=True)
    requests_used = models.IntegerField(default=0)

    class Meta:
        db_table = 'organization_x_tier'
        constraints = [
            models.UniqueConstraint(fields=['organization', 'tier', 'date_purchase'], name='pk_organization_x_tier')
        ]

class method_pay(models.Model):
    id_method_pay = models.AutoField(primary_key=True)
    user = models.ForeignKey(User, on_delete=models.CASCADE, db_column='primary_compose')
    organization = models.ForeignKey(Organization, on_delete=models.CASCADE, db_column='id_organization')
    type = models.CharField(max_length=20)
    num_card = models.CharField(max_length=40)
    cvv = models.CharField(max_length=3)
    expiration_date = models.DateField()
    owner = models.CharField(max_length=100)
    is_default = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)

    class Meta:
        db_table = 'tbl_method_pay'

class transaction_status(models.Model):
    id_status = models.AutoField(primary_key=True)
    name = models.CharField(max_length=20)
    description = models.CharField(max_length=200)

    class Meta:
        db_table = 'tbl_transaction_status'

class transaction(models.Model):
    id_transaction = models.AutoField(primary_key=True)
    organization = models.ForeignKey(Organization, on_delete=models.CASCADE, db_column='id_organization')
    user = models.ForeignKey(User, on_delete=models.CASCADE, db_column='primary_compose')
    tier = models.ForeignKey(Tier, on_delete=models.CASCADE, db_column='id_tier')
    method_pay = models.ForeignKey(method_pay, on_delete=models.CASCADE, db_column='id_method_pay')
    status = models.ForeignKey(transaction_status, on_delete=models.CASCADE, db_column='id_status')
    amount = models.FloatField()
    currency = models.CharField(max_length=3)
    date_pay = models.DateTimeField()
    date_create = models.DateTimeField(auto_now_add=True)
    description = models.CharField(max_length=200)
    retrieve_code = models.CharField(max_length=100)

    class Meta:
        db_table = 'tbl_transaction'
    
    