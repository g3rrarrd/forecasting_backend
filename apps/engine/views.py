from datetime import datetime

from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods
from django.db import transaction as db_transaction
import json

from apps.users.models import User
from apps.users.views import require_auth, parse_json_body, check_required_fields
from apps.data_manager.models import File
from .models import ForecastingModel, Status, ForecastRequest, ForecastResult, ForecastRow


# ─────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────

def _request_payload(req: ForecastRequest) -> dict:
    return {
        "id_request": req.id_request,
        "user": req.user_id,
        "model": {"id_model": req.model.id_model, "name": req.model.name},
        "status": {"id_status": req.status.id_status, "status": req.status.status},
        "file": req.file_id,
        "model_params": req.model_params,
        "forecast_horizon": req.forecast_horizon,
        "frequency": req.frequency,
        "date_request": req.date_request.isoformat() if req.date_request else None,
        "date_process": req.date_process.isoformat() if req.date_process else None,
        "date_success": req.date_success.isoformat() if req.date_success else None,
        "error_message": req.error_message,
    }


def _result_payload(res: ForecastResult) -> dict:
    return {
        "request": res.request_id,
        "user": res.user_id,
        "result_name": res.result_name,
        "storage_path": res.storage_path,
        "metric_mae": res.metric_mae,
        "metric_rmse": res.metric_rmse,
        "metric_mape": res.metric_mape,
        "rows_predicted": res.rows_predicted,
        "date_create": res.date_create.isoformat() if res.date_create else None,
    }


# ─────────────────────────────────────────
# Forecasting Models (catálogo)
# ─────────────────────────────────────────

@csrf_exempt
@require_http_methods(["GET"])
def list_models(request):
    """Lista los modelos de forecasting disponibles. URL: /engine/models/"""
    models = list(
        ForecastingModel.objects.values(
            "id_model", "name", "description",
            "hyperparameters_schema",
            "requires_date_col", "requires_target_col",
        )
    )
    return JsonResponse({"models": models})


@csrf_exempt
@require_http_methods(["GET"])
def get_model(request, id_model):
    """Detalle de un modelo. URL: /engine/models/<id_model>/"""
    try:
        m = ForecastingModel.objects.get(id_model=id_model)
    except ForecastingModel.DoesNotExist:
        return JsonResponse({"error": "Model not found"}, status=404)

    return JsonResponse({
        "model": {
            "id_model": m.id_model,
            "name": m.name,
            "description": m.description,
            "hyperparameters_schema": m.hyperparameters_schema,
            "requires_date_col": m.requires_date_col,
            "requires_target_col": m.requires_target_col,
        }
    })


@csrf_exempt
@require_http_methods(["POST"])
@require_auth
def register_model(request):
    """
    Registra un nuevo modelo en el catálogo.

    URL: /engine/models/register/
    Body JSON: { "name", "description"?, "hyperparameters_schema"?,
                 "requires_date_col"?, "requires_target_col"? }
    """
    data, err = parse_json_body(request)
    if err:
        return err

    field_err = check_required_fields(data, ["name"])
    if field_err:
        return field_err

    m = ForecastingModel.objects.create(
        name=data["name"],
        description=data.get("description"),
        hyperparameters_schema=data.get("hyperparameters_schema"),
        requires_date_col=data.get("requires_date_col", True),
        requires_target_col=data.get("requires_target_col", True),
    )
    return JsonResponse(
        {"message": "Model registered", "model": {"id_model": m.id_model, "name": m.name}},
        status=201,
    )


# ─────────────────────────────────────────
# Statuses (catálogo)
# ─────────────────────────────────────────

@csrf_exempt
@require_http_methods(["GET"])
def list_statuses(request):
    """Lista los estados disponibles. URL: /engine/statuses/"""
    statuses = list(Status.objects.values("id_status", "status", "description"))
    return JsonResponse({"statuses": statuses})


# ─────────────────────────────────────────
# Forecast Requests
# ─────────────────────────────────────────

@csrf_exempt
@require_http_methods(["POST"])
@require_auth
def create_forecast_request(request, primary_compose):
    """
    Crea una solicitud de forecast para un usuario.

    URL: /engine/<primary_compose>/requests/
    Body JSON: { "id_model", "compose_key_file", "forecast_horizon",
                 "frequency", "model_params"? }
    """
    data, err = parse_json_body(request)
    if err:
        return err

    field_err = check_required_fields(data, ["id_model", "compose_key_file", "forecast_horizon", "frequency"])
    if field_err:
        return field_err

    try:
        user = User.objects.only("primary_compose").get(primary_compose=primary_compose)
    except User.DoesNotExist:
        return JsonResponse({"error": "User not found"}, status=404)

    try:
        model = ForecastingModel.objects.only("id_model", "name").get(id_model=data["id_model"])
    except ForecastingModel.DoesNotExist:
        return JsonResponse({"error": "Forecasting model not found"}, status=404)

    try:
        file = File.objects.only("compose_key").get(
            compose_key=data["compose_key_file"],
            user=user,
        )
    except File.DoesNotExist:
        return JsonResponse({"error": "File not found for this user"}, status=404)

    # Estado inicial: primer status (ej. "pending") — id_status=1 por convención
    try:
        initial_status = Status.objects.only("id_status", "status").get(id_status=1)
    except Status.DoesNotExist:
        return JsonResponse({"error": "No initial status defined (id_status=1 missing)"}, status=500)

    try:
        req = ForecastRequest.objects.create(
            user=user,
            model=model,
            status=initial_status,
            file=file,
            model_params=json.dumps(data.get("model_params")) if data.get("model_params") else None,
            forecast_horizon=data["forecast_horizon"],
            frequency=data["frequency"],
        )
        return JsonResponse(
            {"message": "Forecast request created", "request": _request_payload(req)},
            status=201,
        )
    except Exception as e:
        return JsonResponse({"error": str(e)}, status=500)


@csrf_exempt
@require_http_methods(["GET"])
@require_auth
def list_forecast_requests(request, primary_compose):
    """
    Lista las solicitudes de forecast de un usuario.

    URL: /engine/<primary_compose>/requests/list/
    """
    try:
        user = User.objects.only("primary_compose").get(primary_compose=primary_compose)
    except User.DoesNotExist:
        return JsonResponse({"error": "User not found"}, status=404)

    requests_qs = (
        ForecastRequest.objects
        .select_related("model", "status")
        .filter(user=user)
        .order_by("-date_request")
    )
    return JsonResponse({"requests": [_request_payload(r) for r in requests_qs]})


@csrf_exempt
@require_http_methods(["GET"])
@require_auth
def get_forecast_request(request, id_request):
    """
    Detalle de una solicitud de forecast.

    URL: /engine/requests/<id_request>/
    """
    try:
        req = (
            ForecastRequest.objects
            .select_related("model", "status")
            .get(id_request=id_request)
        )
    except ForecastRequest.DoesNotExist:
        return JsonResponse({"error": "Forecast request not found"}, status=404)

    return JsonResponse({"request": _request_payload(req)})


@csrf_exempt
@require_http_methods(["PATCH"])
@require_auth
def update_forecast_request_status(request, id_request):
    """
    Actualiza el estado y fechas de una solicitud.

    URL: /engine/requests/<id_request>/status/
    Body JSON: { "id_status", "error_message"?, "date_process"?, "date_success"? }
    """
    data, err = parse_json_body(request)
    if err:
        return err

    field_err = check_required_fields(data, ["id_status"])
    if field_err:
        return field_err

    try:
        req = ForecastRequest.objects.select_related("model", "status").get(id_request=id_request)
    except ForecastRequest.DoesNotExist:
        return JsonResponse({"error": "Forecast request not found"}, status=404)

    try:
        new_status = Status.objects.only("id_status", "status").get(id_status=data["id_status"])
    except Status.DoesNotExist:
        return JsonResponse({"error": "Status not found"}, status=404)

    req.status = new_status
    updated_fields = ["status"]

    if "error_message" in data:
        req.error_message = data["error_message"]
        updated_fields.append("error_message")
    if "date_process" in data:
        req.date_process = data["date_process"]
        updated_fields.append("date_process")
    if "date_success" in data:
        req.date_success = data["date_success"]
        updated_fields.append("date_success")

    req.save(update_fields=updated_fields)
    return JsonResponse({"message": "Request status updated", "request": _request_payload(req)})


@csrf_exempt
@require_http_methods(["DELETE"])
@require_auth
def delete_forecast_request(request, id_request):
    """
    Elimina una solicitud de forecast y sus resultados en cascada.

    URL: /engine/requests/<id_request>/delete/
    """
    deleted, _ = ForecastRequest.objects.filter(id_request=id_request).delete()
    if not deleted:
        return JsonResponse({"error": "Forecast request not found"}, status=404)
    return JsonResponse({"message": "Forecast request deleted"})


# ─────────────────────────────────────────
# Forecast Results
# ─────────────────────────────────────────

@csrf_exempt
@require_http_methods(["POST"])
@require_auth
def create_forecast_result(request, id_request):
    """
    Registra el resultado de una solicitud de forecast.

    URL: /engine/requests/<id_request>/result/
    Body JSON: { "result_name", "storage_path"?, "metric_mae"?,
                 "metric_rmse"?, "metric_mape"?, "rows_predicted"?, "primary_compose" }
    """
    data, err = parse_json_body(request)
    if err:
        return err

    field_err = check_required_fields(data, ["result_name", "primary_compose"])
    if field_err:
        return field_err

    try:
        req = ForecastRequest.objects.only("id_request").get(id_request=id_request)
    except ForecastRequest.DoesNotExist:
        return JsonResponse({"error": "Forecast request not found"}, status=404)

    try:
        user = User.objects.only("primary_compose").get(primary_compose=data["primary_compose"])
    except User.DoesNotExist:
        return JsonResponse({"error": "User not found"}, status=404)

    try:
        result = ForecastResult.objects.create(
            request=req,
            user=user,
            result_name=data["result_name"],
            storage_path=data.get("storage_path"),
            metric_mae=data.get("metric_mae"),
            metric_rmse=data.get("metric_rmse"),
            metric_mape=data.get("metric_mape"),
            rows_predicted=data.get("rows_predicted"),
        )
        return JsonResponse(
            {"message": "Result created", "result": _result_payload(result)},
            status=201,
        )
    except Exception as e:
        return JsonResponse({"error": str(e)}, status=500)


@csrf_exempt
@require_http_methods(["GET"])
@require_auth
def get_forecast_result(request, id_request):
    """
    Obtiene el resultado de una solicitud.

    URL: /engine/requests/<id_request>/result/
    """
    try:
        result = ForecastResult.objects.get(request_id=id_request)
    except ForecastResult.DoesNotExist:
        return JsonResponse({"error": "Result not found"}, status=404)

    return JsonResponse({"result": _result_payload(result)})


@csrf_exempt
@require_http_methods(["GET"])
@require_auth
def list_user_results(request, primary_compose):
    """
    Lista todos los resultados de un usuario.

    URL: /engine/<primary_compose>/results/
    """
    try:
        user = User.objects.only("primary_compose").get(primary_compose=primary_compose)
    except User.DoesNotExist:
        return JsonResponse({"error": "User not found"}, status=404)

    results = ForecastResult.objects.filter(user=user).order_by("-date_create")
    return JsonResponse({"results": [_result_payload(r) for r in results]})


# ─────────────────────────────────────────
# Forecast Rows (datos predichos)
# ─────────────────────────────────────────

@csrf_exempt
@require_http_methods(["POST"])
@require_auth
def save_forecast_rows(request, id_request):
    """
    Guarda en bulk las filas predichas de una solicitud.

    URL: /engine/requests/<id_request>/rows/
    Body JSON: { "rows": [ { "forecast_date", "predicted_value",
                              "lower_bound"?, "upper_bound"? }, ... ] }
    """
    data, err = parse_json_body(request)
    if err:
        return err

    field_err = check_required_fields(data, ["rows"])
    if field_err:
        return field_err

    try:
        req = ForecastRequest.objects.only("id_request").get(id_request=id_request)
    except ForecastRequest.DoesNotExist:
        return JsonResponse({"error": "Forecast request not found"}, status=404)

    rows_data = data["rows"]
    if not isinstance(rows_data, list) or not rows_data:
        return JsonResponse({"error": "rows must be a non-empty list"}, status=400)

    rows_to_create = [
        ForecastRow(
            request=req,
            forecast_date=row["forecast_date"],
            predicted_value=row["predicted_value"],
            lower_bound=row.get("lower_bound"),
            upper_bound=row.get("upper_bound"),
        )
        for row in rows_data
        if "forecast_date" in row and "predicted_value" in row
    ]

    try:
        ForecastRow.objects.bulk_create(rows_to_create)
        return JsonResponse(
            {"message": f"{len(rows_to_create)} forecast rows saved"},
            status=201,
        )
    except Exception as e:
        return JsonResponse({"error": str(e)}, status=500)


@csrf_exempt
@require_http_methods(["GET"])
@require_auth
def get_forecast_rows(request, id_request):
    """
    Obtiene las filas predichas de una solicitud.

    URL: /engine/requests/<id_request>/rows/
    """
    try:
        ForecastRequest.objects.only("id_request").get(id_request=id_request)
    except ForecastRequest.DoesNotExist:
        return JsonResponse({"error": "Forecast request not found"}, status=404)

    rows = list(
        ForecastRow.objects
        .filter(request_id=id_request)
        .order_by("forecast_date")
        .values("id_forecast", "forecast_date", "predicted_value", "lower_bound", "upper_bound")
    )
    return JsonResponse({"rows": rows})


@csrf_exempt
@require_http_methods(["DELETE"])
@require_auth
def delete_forecast_rows(request, id_request):
    """
    Elimina todas las filas predichas de una solicitud.

    URL: /engine/requests/<id_request>/rows/delete/
    """
    deleted, _ = ForecastRow.objects.filter(request_id=id_request).delete()
    return JsonResponse({"message": f"{deleted} forecast rows deleted"})
