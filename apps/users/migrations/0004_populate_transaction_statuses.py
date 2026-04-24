from django.db import migrations

def create_default_transaction_statuses(apps, schema_editor):
    # Obtenemos el modelo del registro de aplicaciones de la migración
    TransactionStatus = apps.get_model('users', 'transaction_status')
    
    statuses = [
        {'name': 'Pendiente', 'description': 'La transacción ha sido iniciada pero no procesada.'},
        {'name': 'Procesado', 'description': 'La transacción está en curso de validación.'},
        {'name': 'Aceptado',  'description': 'La transacción se completó y el pago fue confirmado.'},
        {'name': 'Rechazado', 'description': 'La transacción fue declinada por el banco o cancelada.'},
    ]

    for status in statuses:
        # Usamos get_or_create para evitar duplicados si se corre en entornos existentes
        TransactionStatus.objects.get_or_create(
            name=status['name'],
            defaults={'description': status['description']}
        )

def remove_default_transaction_statuses(apps, schema_editor):
    # Función para revertir la migración si fuera necesario
    TransactionStatus = apps.get_model('users', 'transaction_status')
    names = ['Pendiente', 'Procesado', 'Aceptado', 'Rechazado']
    TransactionStatus.objects.filter(name__in=names).delete()

class Migration(migrations.Migration):

    dependencies = [
        ('users', '0003_transaction_status_method_pay_transaction'),
    ]

    operations = [
        migrations.RunPython(create_default_transaction_statuses, reverse_code=remove_default_transaction_statuses),
    ]
