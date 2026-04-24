import os
from django.core.wsgi import get_wsgi_application

# Apunta al archivo de settings correcto
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'core.settings')

# Configuración específica para entornos en la nube (ej. Azure App Service)
# Garantiza que el almacenamiento persista si utilizas el file system local para tbl_file o tbl_results
if os.environ.get('WEBSITES_ENABLE_APP_SERVICE_STORAGE') == 'true':
    print("Azure App Service Storage is enabled and persistent.")

application = get_wsgi_application()