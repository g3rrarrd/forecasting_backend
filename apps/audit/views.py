from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods

from apps.users.models import User
from apps.users.views import require_auth, parse_json_body, check_required_fields
from .models import AuditLog


# ─────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────

def _log_payload(log: AuditLog) -> dict:
    return {
        "id_log": log.id_log,
        "user": log.user_id,
        "request": log.request_id,
        "action": log.action,
        "detail": log.detail,
        "ip_address": log.ip_address,
        "created_at": log.created_at.isoformat() if log.created_at else None,
    }


def get_client_ip(request) -> str:
    """Extrae la IP real del cliente considerando proxies."""
    x_forwarded_for = request.META.get("HTTP_X_FORWARDED_FOR")
    if x_forwarded_for:
        return x_forwarded_for.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR", "")


# ─────────────────────────────────────────
# Audit Log
# ─────────────────────────────────────────

@csrf_exempt
@require_http_methods(["POST"])
@require_auth
def create_log(request):
    """
    Registra una entrada de auditoría.

    URL: /audit/log/
    Body JSON: { "primary_compose", "action", "detail"?, "id_request"? }
    """
    data, err = parse_json_body(request)
    if err:
        return err

    field_err = check_required_fields(data, ["primary_compose", "action"])
    if field_err:
        return field_err

    try:
        user = User.objects.only("primary_compose").get(primary_compose=data["primary_compose"])
    except User.DoesNotExist:
        return JsonResponse({"error": "User not found"}, status=404)

    # Resolve ForecastRequest FK si se proporciona
    forecast_request = None
    if data.get("id_request"):
        from apps.engine.models import ForecastRequest
        try:
            forecast_request = ForecastRequest.objects.only("id_request").get(
                id_request=data["id_request"]
            )
        except ForecastRequest.DoesNotExist:
            return JsonResponse({"error": "Forecast request not found"}, status=404)

    log = AuditLog.objects.create(
        user=user,
        request=forecast_request,
        action=data["action"],
        detail=data.get("detail"),
        ip_address=data.get("ip_address") or get_client_ip(request),
    )

    return JsonResponse(
        {"message": "Log created", "log": _log_payload(log)},
        status=201,
    )


@csrf_exempt
@require_http_methods(["GET"])
@require_auth
def list_logs(request, primary_compose):
    """
    Lista los logs de auditoría de un usuario.

    URL: /audit/<primary_compose>/logs/
    Query params:
        - action: filtrar por tipo de acción
        - limit: máximo de registros (default 100)
    """
    try:
        user = User.objects.only("primary_compose").get(primary_compose=primary_compose)
    except User.DoesNotExist:
        return JsonResponse({"error": "User not found"}, status=404)

    qs = AuditLog.objects.filter(user=user).order_by("-created_at")

    action_filter = request.GET.get("action")
    if action_filter:
        qs = qs.filter(action=action_filter)

    limit = int(request.GET.get("limit", 100))
    logs = [_log_payload(log) for log in qs[:limit]]

    return JsonResponse({"logs": logs, "count": len(logs)})


@csrf_exempt
@require_http_methods(["GET"])
@require_auth
def get_log(request, id_log):
    """
    Detalle de un log por ID.

    URL: /audit/logs/<id_log>/
    """
    try:
        log = AuditLog.objects.get(id_log=id_log)
    except AuditLog.DoesNotExist:
        return JsonResponse({"error": "Log not found"}, status=404)

    return JsonResponse({"log": _log_payload(log)})


@csrf_exempt
@require_http_methods(["GET"])
@require_auth
def list_logs_by_request(request, id_request):
    """
    Lista los logs asociados a una solicitud de forecast.

    URL: /audit/request/<id_request>/logs/
    """
    logs = AuditLog.objects.filter(request_id=id_request).order_by("-created_at")
    return JsonResponse({"logs": [_log_payload(log) for log in logs]})


@csrf_exempt
@require_http_methods(["DELETE"])
@require_auth
def delete_log(request, id_log):
    """
    Elimina un log de auditoría por ID.

    URL: /audit/logs/<id_log>/delete/
    """
    deleted, _ = AuditLog.objects.filter(id_log=id_log).delete()
    if not deleted:
        return JsonResponse({"error": "Log not found"}, status=404)
    return JsonResponse({"message": "Log deleted"})
