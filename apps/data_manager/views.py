import hashlib
import os
from datetime import datetime

from django.http import JsonResponse, FileResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods
from django.core.exceptions import ValidationError
import json

from apps.users.models import User
from apps.users.views import require_auth, parse_json_body, check_required_fields
from .models import File


# ─────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────

ALLOWED_EXTENSIONS = {".csv", ".xlsx", ".xls", ".json", ".parquet"}


def generate_file_compose_key(user_primary: str, filename: str, upload_time: str) -> str:
    base = f"{user_primary}{filename}{upload_time}"
    return hashlib.sha256(base.encode()).hexdigest()[:200]


def _file_payload(f: File) -> dict:
    return {
        "compose_key": f.compose_key,
        "name": f.name,
        "file_type": f.file_type,
        "size_kb": f.size_kb,
        "storage_path": f.storage_path,
        "row_count": f.row_count,
        "column_names": f.column_names,
        "date_column": f.date_column,
        "target_column": f.target_column,
        "date_add": f.date_add.isoformat() if f.date_add else None,
        "user": f.user_id,
    }


# ─────────────────────────────────────────
# Files
# ─────────────────────────────────────────

@csrf_exempt
@require_http_methods(["POST"])
@require_auth
def upload_file(request, primary_compose):
    """
    Sube y registra un archivo para un usuario.

    URL: /data/<primary_compose>/upload/
    Usa multipart/form-data:
        - file: archivo binario
        - date_column (opcional)
        - target_column (opcional)
    """
    try:
        user = User.objects.only("primary_compose").get(primary_compose=primary_compose)
    except User.DoesNotExist:
        return JsonResponse({"error": "User not found"}, status=404)

    if "file" not in request.FILES:
        return JsonResponse({"error": "No file provided"}, status=400)

    uploaded = request.FILES["file"]
    filename = uploaded.name
    ext = os.path.splitext(filename)[1].lower()

    if ext not in ALLOWED_EXTENSIONS:
        return JsonResponse(
            {"error": f"File type '{ext}' not allowed. Allowed: {', '.join(ALLOWED_EXTENSIONS)}"},
            status=400,
        )

    upload_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    compose_key = generate_file_compose_key(primary_compose, filename, upload_time)

    # Directorio de almacenamiento por usuario
    storage_dir = os.path.join("media", "uploads", primary_compose)
    os.makedirs(storage_dir, exist_ok=True)
    storage_path = os.path.join(storage_dir, f"{compose_key}{ext}")

    with open(storage_path, "wb+") as dest:
        for chunk in uploaded.chunks():
            dest.write(chunk)

    size_kb = round(uploaded.size / 1024, 2)

    file_obj = File.objects.create(
        compose_key=compose_key,
        user=user,
        name=filename,
        file_type=ext.lstrip("."),
        size_kb=size_kb,
        storage_path=storage_path,
        date_column=request.POST.get("date_column"),
        target_column=request.POST.get("target_column"),
    )

    return JsonResponse(
        {
            "message": "File uploaded successfully",
            "file": _file_payload(file_obj),
        },
        status=201,
    )


@csrf_exempt
@require_http_methods(["GET"])
@require_auth
def list_files(request, primary_compose):
    """
    Lista todos los archivos de un usuario.

    URL: /data/<primary_compose>/files/
    """
    try:
        user = User.objects.only("primary_compose").get(primary_compose=primary_compose)
    except User.DoesNotExist:
        return JsonResponse({"error": "User not found"}, status=404)

    files = File.objects.filter(user=user).order_by("-date_add")
    return JsonResponse({"files": [_file_payload(f) for f in files]})


@csrf_exempt
@require_http_methods(["GET"])
@require_auth
def get_file(request, primary_compose, compose_key):
    """
    Retorna los metadatos de un archivo.

    URL: /data/<primary_compose>/files/<compose_key>/
    """
    try:
        file_obj = File.objects.get(compose_key=compose_key, user__primary_compose=primary_compose)
    except File.DoesNotExist:
        return JsonResponse({"error": "File not found"}, status=404)

    return JsonResponse({"file": _file_payload(file_obj)})


@csrf_exempt
@require_http_methods(["PATCH", "PUT"])
@require_auth
def update_file_metadata(request, primary_compose, compose_key):
    """
    Actualiza metadatos de un archivo (date_column, target_column, column_names, row_count).

    URL: /data/<primary_compose>/files/<compose_key>/update/
    Body JSON: { "date_column", "target_column", "column_names", "row_count" }
    """
    try:
        file_obj = File.objects.get(compose_key=compose_key, user__primary_compose=primary_compose)
    except File.DoesNotExist:
        return JsonResponse({"error": "File not found"}, status=404)

    data, err = parse_json_body(request)
    if err:
        return err

    updatable = ["date_column", "target_column", "column_names", "row_count"]
    updated_fields = []
    for field in updatable:
        if field in data:
            setattr(file_obj, field, data[field])
            updated_fields.append(field)

    if updated_fields:
        file_obj.save(update_fields=updated_fields)

    return JsonResponse(
        {"message": "File metadata updated", "file": _file_payload(file_obj)}
    )


@csrf_exempt
@require_http_methods(["DELETE"])
@require_auth
def delete_file(request, primary_compose, compose_key):
    """
    Elimina un archivo (registro + archivo físico si existe).

    URL: /data/<primary_compose>/files/<compose_key>/delete/
    """
    try:
        file_obj = File.objects.get(compose_key=compose_key, user__primary_compose=primary_compose)
    except File.DoesNotExist:
        return JsonResponse({"error": "File not found"}, status=404)

    # Intentar borrar el archivo físico
    if file_obj.storage_path and os.path.exists(file_obj.storage_path):
        try:
            os.remove(file_obj.storage_path)
        except OSError:
            pass  # No bloquear si no se puede borrar el físico

    file_obj.delete()
    return JsonResponse({"message": "File deleted successfully"})
