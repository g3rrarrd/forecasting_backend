import hashlib
import secrets
from datetime import datetime, timedelta
from functools import wraps

from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods
from django.core.validators import validate_email
from django.core.exceptions import ValidationError
from django.db import transaction as db_transaction
from django.db.models import Prefetch
import json

from .models import User, Organization, Tier, UserXTier, OrganizationXTier, method_pay, transaction, transaction_status
from .utils.jwt import generate_access_token, generate_refresh_token, verify_token


# ─────────────────────────────────────────
# Helpers / Decorators
# ─────────────────────────────────────────

def require_auth(view_func):
    """Decorator: rechaza peticiones sin token Bearer válido."""
    @wraps(view_func)  # preserva nombre y docstring de la vista original
    def wrapper(request, *args, **kwargs):
        if not getattr(request, "authenticated", False) or not request.user:
            return JsonResponse(
                {"error": "Unauthorized: Invalid or missing token"}, status=401
            )
        return view_func(request, *args, **kwargs)
    return wrapper


def parse_json_body(request):
    """
    Parsea el body JSON de la request.
    Retorna (data, None) en éxito o (None, JsonResponse_error) en fallo.
    Centraliza el manejo repetido de json.JSONDecodeError.
    """
    try:
        return json.loads(request.body), None
    except json.JSONDecodeError:
        return None, JsonResponse({"error": "Invalid JSON"}, status=400)


def check_required_fields(data: dict, fields: list):
    """
    Verifica que todos los campos requeridos estén presentes en data.
    Retorna None si todo está bien, o un JsonResponse de error.
    """
    for field in fields:
        if field not in data:
            return JsonResponse(
                {"error": f"Missing required field: {field}"}, status=400
            )
    return None


def hash_password(raw: str) -> str:
    """SHA-256 del password en texto plano."""
    return hashlib.sha256(raw.encode()).hexdigest()


def generate_compose_key(nickname: str, email: str, create_date: str, secret_key: str) -> str:
    base = f"{nickname}{email}{create_date}{secret_key}"
    return hashlib.sha256(base.encode()).hexdigest()


def generate_primary_compose(nickname: str, email: str, create_date: str) -> str:
    base = f"{nickname}{email}{create_date}"
    return hashlib.md5(base.encode()).hexdigest()[:100]


# ─────────────────────────────────────────
# Users
# ─────────────────────────────────────────

@csrf_exempt
@require_http_methods(["POST"])
def register(request):
    """
    Registra un nuevo usuario.

    Body JSON:
    {
        "name": "John",
        "last_name": "Doe",
        "nickname": "johndoe",
        "email": "john@example.com",
        "password": "securepassword123",
        "id_organization": 1          # opcional
    }
    """
    data, err = parse_json_body(request)
    if err:
        return err

    field_err = check_required_fields(
        data, ["name", "last_name", "nickname", "email", "password"]
    )
    if field_err:
        return field_err

    # Validación de email
    try:
        validate_email(data["email"])
    except ValidationError:
        return JsonResponse({"error": "Invalid email format"}, status=400)

    if User.objects.filter(nickname=data["nickname"]).only("nickname").exists():
        return JsonResponse({"error": "Nickname already exists"}, status=409)
    if User.objects.filter(email=data["email"]).only("email").exists():
        return JsonResponse({"error": "Email already exists"}, status=409)

    organization = None
    if data.get("id_organization"):
        # select_related innecesario aquí; solo necesitamos la instancia
        try:
            organization = Organization.objects.only("id_organization").get(
                id_organization=data["id_organization"]
            )
        except Organization.DoesNotExist:
            return JsonResponse({"error": "Organization not found"}, status=404)

    create_date = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    secret_key = secrets.token_hex(16)

    try:
        # Envuelve la creación en una transacción atómica para garantizar
        # consistencia entre User y UserXTier
        with db_transaction.atomic():
            user = User.objects.create(
                primary_compose=generate_primary_compose(
                    data["nickname"], data["email"], create_date
                ),
                compose_key=generate_compose_key(
                    data["nickname"], data["email"], create_date, secret_key
                ),
                organization=organization,
                name=data["name"],
                last_name=data["last_name"],
                nickname=data["nickname"],
                email=data["email"],
                password=hash_password(data["password"]),
                create_date=create_date,
                receive_notification=data.get("receive_notification", True),
            )

            # Asigna tier Free solo si no pertenece a una organización
            if not organization:
                try:
                    free_tier = Tier.objects.only("id_tier").get(name="Free")
                    UserXTier.objects.create(
                        user=user,
                        tier=free_tier,
                        date_purchase=datetime.now(),
                    )
                except Tier.DoesNotExist:
                    pass  # No hay tier Free disponible

        return JsonResponse(
            {
                "message": "User registered successfully",
                "user": {
                    "primary_compose": user.primary_compose,
                    "nickname": user.nickname,
                    "email": user.email,
                },
            },
            status=201,
        )

    except Exception as e:
        return JsonResponse({"error": str(e)}, status=500)


@csrf_exempt
@require_http_methods(["POST"])
def refresh_token(request):
    """
    Renueva el access token usando un refresh token válido.

    Body JSON:  { "refresh_token": "<jwt>" }
    """
    data, err = parse_json_body(request)
    if err:
        return err

    if "refresh_token" not in data:
        return JsonResponse({"error": "Missing refresh_token"}, status=400)

    payload = verify_token(data["refresh_token"], token_type="refresh")
    if not payload:
        return JsonResponse({"error": "Invalid or expired refresh token"}, status=401)

    try:
        # only() evita cargar columnas pesadas innecesariamente
        user = User.objects.only(
            "primary_compose", "nickname", "email", "disable", "last_connection"
        ).get(primary_compose=payload["user_id"])

        if user.disable:
            return JsonResponse({"error": "User account is disabled"}, status=403)

        # update() evita un SELECT + UPDATE separados
        User.objects.filter(primary_compose=user.primary_compose).update(
            last_connection=datetime.now()
        )

        return JsonResponse(
            {
                "message": "Token refreshed successfully",
                "access_token": generate_access_token(user),
                "user": {
                    "primary_compose": user.primary_compose,
                    "nickname": user.nickname,
                    "email": user.email,
                },
            }
        )

    except User.DoesNotExist:
        return JsonResponse({"error": "User not found"}, status=404)


@csrf_exempt
@require_http_methods(["POST"])
def login(request):
    """
    Autentica al usuario con email + password.

    Body JSON:
    {
        "email": "john@example.com",
        "password": "securepassword123"
    }
    """
    data, err = parse_json_body(request)
    if err:
        return err

    if "email" not in data or "password" not in data:
        return JsonResponse({"error": "Missing email or password"}, status=400)

    try:
        user = User.objects.only(
            "primary_compose", "nickname", "email", "name", "last_name",
            "disable", "last_connection", "password"
        ).get(email=data["email"], password=hash_password(data["password"]))

        if user.disable:
            return JsonResponse({"error": "User account is disabled"}, status=403)

        # update() en lugar de save() para no escribir columnas innecesarias
        User.objects.filter(primary_compose=user.primary_compose).update(
            last_connection=datetime.now()
        )

        access_token = generate_access_token(user)
        refresh = generate_refresh_token(user)

        return JsonResponse(
            {
                "message": "Login successful",
                "user": {
                    "primary_compose": user.primary_compose,
                    "nickname": user.nickname,
                    "email": user.email,
                    "name": user.name,
                    "last_name": user.last_name,
                },
                "access_token": access_token,
                "refresh_token": refresh,
                "token": access_token,  # backwards compatibility
            }
        )

    except User.DoesNotExist:
        return JsonResponse({"error": "Invalid email or password"}, status=401)


@csrf_exempt
@require_http_methods(["GET"])
def get_user(request, primary_compose):
    """Retorna la información de un usuario por primary_compose."""
    try:
        # select_related en 'organization' evita una query adicional
        user = (
            User.objects
            .select_related("organization")
            .only(
                "primary_compose", "name", "last_name", "nickname", "email",
                "create_date", "last_connection", "receive_notification",
                "disable", "organization__id_organization", "organization__name",
            )
            .get(primary_compose=primary_compose)
        )
    except User.DoesNotExist:
        return JsonResponse({"error": "User not found"}, status=404)

    if user.disable:
        return JsonResponse({"error": "User account is disabled"}, status=403)

    user_data = {
        "primary_compose": user.primary_compose,
        "name": user.name,
        "last_name": user.last_name,
        "nickname": user.nickname,
        "email": user.email,
        "create_date": user.create_date,
        "last_connection": user.last_connection,
        "receive_notification": user.receive_notification,
        "disable": user.disable,
    }

    if user.organization_id:
        user_data["organization"] = {
            "id_organization": user.organization.id_organization,
            "name": user.organization.name,
        }

    return JsonResponse({"user": user_data})


@csrf_exempt
@require_http_methods(["PUT", "PATCH"])
def update_user(request, primary_compose):
    """
    Actualiza campos permitidos del usuario:
    name, last_name, email, receive_notification, password (con current_password).
    """
    try:
        user = User.objects.only(
            "primary_compose", "nickname", "email", "name",
            "last_name", "receive_notification", "password"
        ).get(primary_compose=primary_compose)
    except User.DoesNotExist:
        return JsonResponse({"error": "User not found"}, status=404)

    data, err = parse_json_body(request)
    if err:
        return err

    if "email" in data and data["email"] != user.email:
        if (
            User.objects.filter(email=data["email"])
            .exclude(primary_compose=primary_compose)
            .only("email")
            .exists()
        ):
            return JsonResponse({"error": "Email already exists"}, status=409)
        try:
            validate_email(data["email"])
        except ValidationError:
            return JsonResponse({"error": "Invalid email format"}, status=400)
        user.email = data["email"]

    for field in ("name", "last_name", "receive_notification"):
        if field in data:
            setattr(user, field, data[field])

    if "password" in data:
        if "current_password" not in data:
            return JsonResponse({"error": "Current password required"}, status=400)
        if hash_password(data["current_password"]) != user.password:
            return JsonResponse({"error": "Current password is incorrect"}, status=401)
        user.password = hash_password(data["password"])

    # update_fields limita el UPDATE solo a las columnas modificadas
    user.save(update_fields=["email", "name", "last_name", "receive_notification", "password"])

    return JsonResponse(
        {
            "message": "User updated successfully",
            "user": {
                "primary_compose": user.primary_compose,
                "nickname": user.nickname,
                "email": user.email,
            },
        }
    )


@csrf_exempt
@require_http_methods(["DELETE"])
def delete_user(request, primary_compose):
    """Soft-delete: marca disable=True en lugar de borrar el registro."""
    # update() elimina el SELECT previo; retorna filas afectadas
    updated = User.objects.filter(primary_compose=primary_compose).update(disable=True)
    if not updated:
        return JsonResponse({"error": "User not found"}, status=404)
    return JsonResponse({"message": "User deleted successfully"})


@csrf_exempt
@require_http_methods(["GET"])
def list_users(request):
    """Lista todos los usuarios activos con sus organizaciones en una sola query."""
    users = (
        User.objects
        .filter(disable=False)
        .select_related("organization")
        .only(
            "primary_compose", "name", "last_name", "nickname",
            "email", "create_date",
            "organization__id_organization", "organization__name",
        )
    )

    users_data = []
    for user in users:
        user_data = {
            "primary_compose": user.primary_compose,
            "name": user.name,
            "last_name": user.last_name,
            "nickname": user.nickname,
            "email": user.email,
            "create_date": user.create_date,
        }
        if user.organization_id:
            user_data["organization"] = {
                "id_organization": user.organization.id_organization,
                "name": user.organization.name,
            }
        users_data.append(user_data)

    return JsonResponse({"users": users_data})


@csrf_exempt
@require_http_methods(["GET"])
@require_auth
def get_user_tier(request, primary_compose):
    """Retorna el tier activo del usuario (organización > individual)."""
    try:
        user = (
            User.objects
            .select_related("organization")
            .only("primary_compose", "organization")
            .get(primary_compose=primary_compose)
        )
    except User.DoesNotExist:
        return JsonResponse({"error": "User not found"}, status=404)

    def _tier_payload(xt):
        t = xt.tier
        return {
            "id_tier": t.id_tier,
            "name": t.name,
            "price": t.price,
            "duration_days": t.duration_days,
            "max_requests_month": t.max_requests_month,
            "max_file_size_mb": t.max_file_size_mb,
            "max_files_stored": t.max_files_stored,
            "allow_api_access": t.allow_api_access,
            "date_purchase": xt.date_purchase,
            "date_limit": xt.date_limit,
            "requests_used": xt.requests_used,
        }

    if user.organization_id:
        org_tier = (
            OrganizationXTier.objects
            .select_related("tier")
            .filter(organization=user.organization)
            .order_by("-date_purchase")
            .first()
        )
        if org_tier:
            return JsonResponse({"tier": _tier_payload(org_tier)})

    user_tier = (
        UserXTier.objects
        .select_related("tier")
        .filter(user=user)
        .order_by("-date_purchase")
        .first()
    )

    return JsonResponse({"tier": _tier_payload(user_tier) if user_tier else None})


@csrf_exempt
@require_http_methods(["POST"])
def purchase_tier(request, primary_compose):
    """
    Compra un tier para el usuario (o su organización).

    Body JSON:  { "id_tier": 1 }
    """
    try:
        user = (
            User.objects
            .select_related("organization")
            .only("primary_compose", "organization")
            .get(primary_compose=primary_compose)
        )
    except User.DoesNotExist:
        return JsonResponse({"error": "User not found"}, status=404)

    data, err = parse_json_body(request)
    if err:
        return err

    if "id_tier" not in data:
        return JsonResponse({"error": "Missing id_tier"}, status=400)

    try:
        tier = Tier.objects.only(
            "id_tier", "name", "duration_days"
        ).get(id_tier=data["id_tier"])
    except Tier.DoesNotExist:
        return JsonResponse({"error": "Tier not found"}, status=404)

    purchase_date = datetime.now()
    date_limit = purchase_date + timedelta(days=tier.duration_days)

    if user.organization_id:
        OrganizationXTier.objects.create(
            organization=user.organization,
            tier=tier,
            date_purchase=purchase_date,
            date_limit=date_limit,
        )
    else:
        UserXTier.objects.create(
            user=user,
            tier=tier,
            date_purchase=purchase_date,
            date_limit=date_limit,
        )

    return JsonResponse(
        {
            "message": "Tier purchased successfully",
            "tier": {
                "id_tier": tier.id_tier,
                "name": tier.name,
                "date_limit": date_limit,
            },
        },
        status=201,
    )


# ─────────────────────────────────────────
# Tiers
# ─────────────────────────────────────────

_TIER_FIELDS = [
    "name", "price", "duration_days",
    "max_requests_month", "max_file_size_mb",
    "max_files_stored", "allow_api_access",
]


@csrf_exempt
@require_http_methods(["POST"])
@require_auth
def register_tier(request):
    """
    Registra un nuevo tier.

    Body JSON: { "name", "price", "duration_days", "max_requests_month",
                 "max_file_size_mb", "max_files_stored", "allow_api_access" }
    """
    data, err = parse_json_body(request)
    if err:
        return err

    field_err = check_required_fields(data, _TIER_FIELDS)
    if field_err:
        return field_err

    try:
        tier = Tier.objects.create(**{f: data[f] for f in _TIER_FIELDS})
        return JsonResponse(
            {"message": "Tier registered successfully",
             "tier": {"id_tier": tier.id_tier, "name": tier.name}},
            status=201,
        )
    except Exception as e:
        return JsonResponse({"error": str(e)}, status=500)


@csrf_exempt
@require_http_methods(["GET"])
def list_tiers(request):
    """Lista todos los tiers disponibles."""
    tiers = list(
        Tier.objects.values(
            "id_tier", "name", "price", "duration_days",
            "max_requests_month", "max_file_size_mb",
            "max_files_stored", "allow_api_access",
        )
    )
    return JsonResponse({"tiers": tiers})


@csrf_exempt
@require_http_methods(["PUT"])
@require_auth
def update_tier(request, id_tier):
    """
    Actualiza un tier existente.

    URL: /tier/<id_tier>/update/
    Body JSON: { ...campos a actualizar... }
    """
    data, err = parse_json_body(request)
    if err:
        return err

    try:
        tier = Tier.objects.get(id_tier=id_tier)
    except Tier.DoesNotExist:
        return JsonResponse({"error": "Tier not found"}, status=404)

    updated_fields = []
    for field in _TIER_FIELDS:
        if field in data:
            setattr(tier, field, data[field])
            updated_fields.append(field)

    if updated_fields:
        tier.save(update_fields=updated_fields)

    return JsonResponse(
        {"message": "Tier updated successfully",
         "tier": {"id_tier": tier.id_tier, "name": tier.name}}
    )


@csrf_exempt
@require_http_methods(["DELETE"])
@require_auth
def delete_tier(request, id_tier):
    """Elimina un tier por su id. URL: /tier/<id_tier>/delete/"""
    deleted, _ = Tier.objects.filter(id_tier=id_tier).delete()
    if not deleted:
        return JsonResponse({"error": "Tier not found"}, status=404)
    return JsonResponse({"message": "Tier deleted successfully"})


# ─────────────────────────────────────────
# Organizations
# ─────────────────────────────────────────

# Campos escalares de Organization (excluye owner que es FK y requiere manejo especial)
_ORG_FIELDS = ["name", "size", "industry", "contact_email"]


@csrf_exempt
@require_http_methods(["POST"])
def register_organization(request):
    """
    Registra una nueva organización.

    Body JSON: { "name", "size", "industry", "contact_email", "owner_id" }
    - owner_id: primary_compose del usuario propietario (opcional)
    """
    data, err = parse_json_body(request)
    if err:
        return err

    field_err = check_required_fields(data, ["name"])
    if field_err:
        return field_err

    # Resolver owner si se proporciona
    owner = None
    if data.get("owner_id"):
        try:
            owner = User.objects.only("primary_compose", "name", "nickname").get(
                primary_compose=data["owner_id"]
            )
        except User.DoesNotExist:
            return JsonResponse({"error": "Owner user not found"}, status=404)

    try:
        org = Organization.objects.create(
            **{f: data[f] for f in _ORG_FIELDS if f in data},
            owner=owner,
        )
        return JsonResponse(
            {
                "message": "Organization registered successfully",
                "organization": {
                    "id_organization": org.id_organization,
                    "name": org.name,
                    "owner": {
                        "primary_compose": owner.primary_compose,
                        "name": owner.name,
                        "nickname": owner.nickname,
                    } if owner else None,
                },
            },
            status=201,
        )
    except Exception as e:
        return JsonResponse({"error": str(e)}, status=500)


@csrf_exempt
@require_http_methods(["GET"])
def list_organizations(request):
    """Lista todas las organizaciones con información del owner."""
    orgs_qs = (
        Organization.objects
        .select_related("owner")
        .only(
            "id_organization", "name", "size", "industry", "contact_email",
            "owner__primary_compose", "owner__name", "owner__nickname",
        )
    )

    orgs = []
    for org in orgs_qs:
        orgs.append({
            "id_organization": org.id_organization,
            "name": org.name,
            "size": org.size,
            "industry": org.industry,
            "contact_email": org.contact_email,
            "owner": {
                "primary_compose": org.owner.primary_compose,
                "name": org.owner.name,
                "nickname": org.owner.nickname,
            } if org.owner_id else None,
        })

    return JsonResponse({"organizations": orgs})


@csrf_exempt
@require_http_methods(["PUT"])
@require_auth
def update_organization(request, id_organization):
    """
    Actualiza una organización existente.

    URL: /organization/<id_organization>/update/
    Body JSON: { ...campos..., "owner_id": "<primary_compose>" }
    - owner_id: primary_compose del nuevo propietario (null para quitar el owner)
    """
    data, err = parse_json_body(request)
    if err:
        return err

    try:
        org = Organization.objects.select_related("owner").get(
            id_organization=id_organization
        )
    except Organization.DoesNotExist:
        return JsonResponse({"error": "Organization not found"}, status=404)

    updated_fields = []

    # Actualizar campos escalares
    for field in _ORG_FIELDS:
        if field in data:
            setattr(org, field, data[field])
            updated_fields.append(field)

    # Actualizar owner (FK)
    if "owner_id" in data:
        if data["owner_id"] is None:
            org.owner = None
            updated_fields.append("owner")
        else:
            try:
                new_owner = User.objects.only(
                    "primary_compose", "name", "nickname"
                ).get(primary_compose=data["owner_id"])
                org.owner = new_owner
                updated_fields.append("owner")
            except User.DoesNotExist:
                return JsonResponse({"error": "Owner user not found"}, status=404)

    if updated_fields:
        org.save(update_fields=updated_fields)

    owner_data = None
    if org.owner_id:
        owner_data = {
            "primary_compose": org.owner.primary_compose,
            "name": org.owner.name,
            "nickname": org.owner.nickname,
        }

    return JsonResponse(
        {
            "message": "Organization updated successfully",
            "organization": {
                "id_organization": org.id_organization,
                "name": org.name,
                "owner": owner_data,
            },
        }
    )


@csrf_exempt
@require_http_methods(["DELETE"])
@require_auth
def delete_organization(request, id_organization):
    """Elimina una organización por su id. URL: /organization/<id_organization>/delete/"""
    deleted, _ = Organization.objects.filter(id_organization=id_organization).delete()
    if not deleted:
        return JsonResponse({"error": "Organization not found"}, status=404)
    return JsonResponse({"message": "Organization deleted successfully"})


@csrf_exempt
@require_http_methods(["GET"])
def get_organization(request, id_organization):
    """Retorna los datos de una organización por id, incluyendo el owner."""
    try:
        org = (
            Organization.objects
            .select_related("owner")
            .only(
                "id_organization", "name", "size", "industry", "contact_email",
                "owner__primary_compose", "owner__name", "owner__last_name",
                "owner__nickname", "owner__email",
            )
            .get(id_organization=id_organization)
        )
    except Organization.DoesNotExist:
        return JsonResponse({"error": "Organization not found"}, status=404)

    org_data = {
        "id_organization": org.id_organization,
        "name": org.name,
        "size": org.size,
        "industry": org.industry,
        "contact_email": org.contact_email,
        "owner": {
            "primary_compose": org.owner.primary_compose,
            "name": org.owner.name,
            "last_name": org.owner.last_name,
            "nickname": org.owner.nickname,
            "email": org.owner.email,
        } if org.owner_id else None,
    }

    return JsonResponse({"organization": org_data})


@csrf_exempt
@require_http_methods(["GET"])
def get_organization_tier(request, id_organization):
    """Retorna el tier activo de una organización."""
    try:
        org = Organization.objects.only("id_organization").get(
            id_organization=id_organization
        )
    except Organization.DoesNotExist:
        return JsonResponse({"error": "Organization not found"}, status=404)

    org_tier = (
        OrganizationXTier.objects
        .select_related("tier")
        .filter(organization=org)
        .order_by("-date_purchase")
        .first()
    )

    if not org_tier:
        return JsonResponse({"tier": None})

    t = org_tier.tier
    return JsonResponse({
        "tier": {
            "id_tier": t.id_tier,
            "name": t.name,
            "price": t.price,
            "duration_days": t.duration_days,
            "max_requests_month": t.max_requests_month,
            "max_file_size_mb": t.max_file_size_mb,
            "max_files_stored": t.max_files_stored,
            "allow_api_access": t.allow_api_access,
            "date_purchase": org_tier.date_purchase,
            "date_limit": org_tier.date_limit,
            "requests_used": org_tier.requests_used,
        }
    })


def _create_org_tier(organization, tier):
    """Helper interno: crea un OrganizationXTier con fechas calculadas."""
    now = datetime.now()
    return OrganizationXTier.objects.create(
        organization=organization,
        tier=tier,
        date_purchase=now,
        date_limit=now + timedelta(days=tier.duration_days),
        requests_used=0,
    )


def _org_tier_response(org_tier, status=201):
    """OrganizationXTier usa UniqueConstraint (no AutoField), devolvemos campos compuestos."""
    return JsonResponse(
        {
            "message": "Tier purchased/updated successfully",
            "organization_tier": {
                "organization": org_tier.organization_id,
                "tier": org_tier.tier_id,
                "date_purchase": org_tier.date_purchase.isoformat(),
                "date_limit": org_tier.date_limit.isoformat() if org_tier.date_limit else None,
                "requests_used": org_tier.requests_used,
            },
        },
        status=status,
    )


@csrf_exempt
@require_http_methods(["POST"])
def purchase_organization_tier(request, id_organization):
    """
    Asigna un tier a una organización.

    URL: /organization/<id_organization>/tier/purchase/
    Body JSON: { "id_tier": 2 }
    """
    data, err = parse_json_body(request)
    if err:
        return err

    field_err = check_required_fields(data, ["id_tier"])
    if field_err:
        return field_err

    try:
        org = Organization.objects.only("id_organization").get(
            id_organization=id_organization
        )
    except Organization.DoesNotExist:
        return JsonResponse({"error": "Organization not found"}, status=404)

    try:
        tier = Tier.objects.only(
            "id_tier", "duration_days"
        ).get(id_tier=data["id_tier"])
    except Tier.DoesNotExist:
        return JsonResponse({"error": "Tier not found"}, status=404)

    try:
        return _org_tier_response(_create_org_tier(org, tier))
    except Exception as e:
        return JsonResponse({"error": str(e)}, status=500)


@csrf_exempt
@require_http_methods(["PUT"])
def update_organization_tier(request, id_organization):
    """
    Reemplaza el tier activo de una organización (crea un nuevo registro).

    URL: /organization/<id_organization>/tier/update/
    Body JSON: { "id_tier": 2 }
    """
    data, err = parse_json_body(request)
    if err:
        return err

    field_err = check_required_fields(data, ["id_tier"])
    if field_err:
        return field_err

    try:
        org = Organization.objects.only("id_organization").get(
            id_organization=id_organization
        )
    except Organization.DoesNotExist:
        return JsonResponse({"error": "Organization not found"}, status=404)

    try:
        tier = Tier.objects.only(
            "id_tier", "duration_days"
        ).get(id_tier=data["id_tier"])
    except Tier.DoesNotExist:
        return JsonResponse({"error": "Tier not found"}, status=404)

    try:
        return _org_tier_response(_create_org_tier(org, tier), status=200)
    except Exception as e:
        return JsonResponse({"error": str(e)}, status=500)


@csrf_exempt
@require_http_methods(["DELETE"])
def delete_organization_tier(request, id_organization):
    """
    Elimina el tier más reciente de una organización.

    URL: /organization/<id_organization>/tier/delete/
    """
    # OrganizationXTier no tiene PK autogenerada; borramos el registro más reciente
    org_tier = (
        OrganizationXTier.objects
        .filter(organization_id=id_organization)
        .order_by("-date_purchase")
        .first()
    )
    if not org_tier:
        return JsonResponse({"error": "Organization tier not found"}, status=404)
    org_tier.delete()
    return JsonResponse({"message": "Organization tier deleted successfully"})


# ─────────────────────────────────────────
# Payment Methods
# ─────────────────────────────────────────

_PAYMENT_FIELDS = ["type", "num_card", "cvv", "expiration_date", "owner", "is_default", "is_active"]


@csrf_exempt
@require_http_methods(["GET"])
@require_auth
def list_payment_methods(request, primary_compose):
    """Lista los métodos de pago de un usuario."""
    try:
        user = User.objects.only("primary_compose").get(primary_compose=primary_compose)
    except User.DoesNotExist:
        return JsonResponse({"error": "User not found"}, status=404)

    methods = list(
        method_pay.objects
        .filter(user=user)
        .values(
            "id_method_pay", "type", "num_card", "expiration_date",
            "owner", "is_default", "is_active",
        )
    )
    return JsonResponse({"payment_methods": methods})


@csrf_exempt
@require_http_methods(["POST"])
@require_auth
def register_payment_method(request, primary_compose):
    """
    Registra un método de pago.

    Body JSON: { "type", "num_card", "cvv", "expiration_date", "owner",
                 "id_organization", "is_default" (opcional) }
    """
    data, err = parse_json_body(request)
    if err:
        return err

    required = ["type", "num_card", "cvv", "expiration_date", "owner", "id_organization"]
    field_err = check_required_fields(data, required)
    if field_err:
        return field_err

    try:
        user = User.objects.only("primary_compose").get(primary_compose=primary_compose)
    except User.DoesNotExist:
        return JsonResponse({"error": "User not found"}, status=404)

    try:
        org = Organization.objects.only("id_organization").get(
            id_organization=data["id_organization"]
        )
    except Organization.DoesNotExist:
        return JsonResponse({"error": "Organization not found"}, status=404)

    try:
        mp = method_pay.objects.create(
            user=user,
            organization=org,
            type=data["type"],
            num_card=data["num_card"],
            cvv=data["cvv"],
            expiration_date=data["expiration_date"],
            owner=data["owner"],
            is_default=data.get("is_default", False),
            is_active=True,
        )
        return JsonResponse(
            {
                "message": "Payment method registered successfully",
                "payment_method": {
                    "id_method_pay": mp.id_method_pay,
                    "type": mp.type,
                    "num_card": mp.num_card,
                    "is_default": mp.is_default,
                },
            },
            status=201,
        )
    except Exception as e:
        return JsonResponse({"error": str(e)}, status=500)


@csrf_exempt
@require_http_methods(["PUT", "PATCH"])
@require_auth
def update_payment_method(request, primary_compose, id_method_pay):
    """
    Actualiza un método de pago.

    URL: /<primary_compose>/payment-methods/<id_method_pay>/update/
    """
    try:
        mp = method_pay.objects.get(
            id_method_pay=id_method_pay, user__primary_compose=primary_compose
        )
    except method_pay.DoesNotExist:
        return JsonResponse({"error": "Payment method not found"}, status=404)

    data, err = parse_json_body(request)
    if err:
        return err

    updatable = ["type", "num_card", "cvv", "expiration_date", "owner", "is_default", "is_active"]
    updated_fields = []
    for field in updatable:
        if field in data:
            setattr(mp, field, data[field])
            updated_fields.append(field)

    if updated_fields:
        mp.save(update_fields=updated_fields)

    return JsonResponse(
        {
            "message": "Payment method updated successfully",
            "payment_method": {
                "id_method_pay": mp.id_method_pay,
                "type": mp.type,
                "is_default": mp.is_default,
                "is_active": mp.is_active,
            },
        }
    )


@csrf_exempt
@require_http_methods(["DELETE"])
@require_auth
def delete_payment_method(request, primary_compose, id_method_pay):
    """Elimina (desactiva) un método de pago."""
    updated = method_pay.objects.filter(
        id_method_pay=id_method_pay, user__primary_compose=primary_compose
    ).update(is_active=False)
    if not updated:
        return JsonResponse({"error": "Payment method not found"}, status=404)
    return JsonResponse({"message": "Payment method deactivated successfully"})


# ─────────────────────────────────────────
# Transactions
# ─────────────────────────────────────────


@csrf_exempt
@require_http_methods(["GET"])
@require_auth
def list_transactions(request, primary_compose):
    """Lista las transacciones de un usuario."""
    try:
        user = User.objects.only("primary_compose").get(primary_compose=primary_compose)
    except User.DoesNotExist:
        return JsonResponse({"error": "User not found"}, status=404)

    txs = list(
        transaction.objects
        .filter(user=user)
        .select_related("tier", "status", "method_pay")
        .values(
            "id_transaction",
            "organization_id",
            "tier__name",
            "method_pay__type",
            "status__name",
            "amount",
            "currency",
            "date_pay",
            "date_create",
            "description",
            "retrieve_code",
        )
    )
    return JsonResponse({"transactions": txs})


@csrf_exempt
@require_http_methods(["POST"])
@require_auth
def register_transaction(request):
    """
    Registra una transacción.

    Body JSON: { "id_organization", "primary_compose", "id_tier",
                 "id_method_pay", "id_status", "amount", "currency",
                 "date_pay", "description", "retrieve_code" }
    """
    data, err = parse_json_body(request)
    if err:
        return err

    required = [
        "id_organization", "primary_compose", "id_tier",
        "id_method_pay", "id_status", "amount", "currency",
        "date_pay", "description", "retrieve_code",
    ]
    field_err = check_required_fields(data, required)
    if field_err:
        return field_err

    try:
        with db_transaction.atomic():
            org = Organization.objects.only("id_organization").get(
                id_organization=data["id_organization"]
            )
            user = User.objects.only("primary_compose").get(
                primary_compose=data["primary_compose"]
            )
            tier = Tier.objects.only("id_tier").get(id_tier=data["id_tier"])
            mp = method_pay.objects.only("id_method_pay").get(
                id_method_pay=data["id_method_pay"]
            )
            status_obj = transaction_status.objects.only("id_status").get(
                id_status=data["id_status"]
            )

            tx = transaction.objects.create(
                organization=org,
                user=user,
                tier=tier,
                method_pay=mp,
                status=status_obj,
                amount=data["amount"],
                currency=data["currency"],
                date_pay=data["date_pay"],
                description=data["description"],
                retrieve_code=data["retrieve_code"],
            )

        return JsonResponse(
            {
                "message": "Transaction registered successfully",
                "transaction": {
                    "id_transaction": tx.id_transaction,
                    "amount": tx.amount,
                    "currency": tx.currency,
                    "retrieve_code": tx.retrieve_code,
                },
            },
            status=201,
        )
    except Organization.DoesNotExist:
        return JsonResponse({"error": "Organization not found"}, status=404)
    except User.DoesNotExist:
        return JsonResponse({"error": "User not found"}, status=404)
    except Tier.DoesNotExist:
        return JsonResponse({"error": "Tier not found"}, status=404)
    except method_pay.DoesNotExist:
        return JsonResponse({"error": "Payment method not found"}, status=404)
    except transaction_status.DoesNotExist:
        return JsonResponse({"error": "Transaction status not found"}, status=404)
    except Exception as e:
        return JsonResponse({"error": str(e)}, status=500)


@csrf_exempt
@require_http_methods(["GET"])
@require_auth
def get_transaction(request, id_transaction):
    """Retorna el detalle de una transacción por ID."""
    try:
        tx = (
            transaction.objects
            .select_related("organization", "user", "tier", "method_pay", "status")
            .get(id_transaction=id_transaction)
        )
    except transaction.DoesNotExist:
        return JsonResponse({"error": "Transaction not found"}, status=404)

    return JsonResponse({
        "transaction": {
            "id_transaction": tx.id_transaction,
            "organization": tx.organization_id,
            "user": tx.user_id,
            "tier": {"id_tier": tx.tier.id_tier, "name": tx.tier.name},
            "method_pay": {"id_method_pay": tx.method_pay.id_method_pay, "type": tx.method_pay.type},
            "status": {"id_status": tx.status.id_status, "name": tx.status.name},
            "amount": tx.amount,
            "currency": tx.currency,
            "date_pay": tx.date_pay,
            "date_create": tx.date_create,
            "description": tx.description,
            "retrieve_code": tx.retrieve_code,
        }
    })

@csrf_exempt
@require_http_methods(["PUT"])
@require_auth
def update_transaction(request, id_transaction):
    """Actualiza una transacción."""
    try:
        tx = transaction.objects.get(id_transaction=id_transaction)
    except transaction.DoesNotExist:
        return JsonResponse({"error": "Transaction not found"}, status=404)

    data, err = parse_json_body(request)
    if err:
        return err

    # Mapeo de campos recibidos en JSON a campos del modelo
    field_mapping = {
        "id_organization": "organization_id",
        "primary_compose": "user_id",
        "id_tier": "tier_id",
        "id_method_pay": "method_pay_id",
        "id_status": "status_id",
        "amount": "amount",
        "currency": "currency",
        "date_pay": "date_pay",
        "description": "description",
        "retrieve_code": "retrieve_code"
    }

    updated_fields = []
    for json_field, model_field in field_mapping.items():
        if json_field in data:
            setattr(tx, model_field, data[json_field])
            updated_fields.append(model_field)

    if updated_fields:
        tx.save(update_fields=updated_fields)

    return JsonResponse({"message": "Transaction updated successfully"})

@csrf_exempt
@require_http_methods(["DELETE"])
@require_auth
def delete_transaction(request, id_transaction):
    """Elimina (desactiva) una transacción."""
    try:
        tx = transaction.objects.get(id_transaction=id_transaction)
    except transaction.DoesNotExist:
        return JsonResponse({"error": "Transaction not found"}, status=404)

    tx.delete()
    return JsonResponse({"message": "Transaction deleted successfully"})