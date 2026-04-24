# Forecasting WebApp — Documentación

## Índice

- [API Endpoints — Users](#api-endpoints--users)
  - [Autenticación](#autenticación)
  - [Usuarios](#usuarios)
  - [Tiers (Planes)](#tiers-planes)
  - [Organizaciones](#organizaciones)
  - [Métodos de Pago](#métodos-de-pago)
  - [Transacciones](#transacciones)
- [Base de Datos](#base-de-datos)
  - [tbl\_user](#tbl_user)
  - [tbl\_tier](#tbl_tier)
  - [user\_x\_tier](#user_x_tier)
  - [tbl\_organization](#tbl_organization)
  - [organization\_x\_tier](#organization_x_tier)
  - [tbl\_file](#tbl_file)
  - [tbl\_model](#tbl_model)
  - [tbl\_status](#tbl_status)
  - [tbl\_requests](#tbl_requests)
  - [tbl\_results](#tbl_results)
  - [tbl\_forecast\_rows](#tbl_forecast_rows)
  - [tbl\_audit\_log](#tbl_audit_log)

---

## API Endpoints — Users

Base URL: `/api/users/`

> **Autenticación**: Los endpoints marcados con 🔒 requieren el header `Authorization: Bearer <access_token>`.

---

### Autenticación

#### `POST /api/users/register/`
Registra un nuevo usuario. Asigna automáticamente el tier **Free** si el usuario no pertenece a una organización.

**Body JSON:**
```json
{
  "name": "John",
  "last_name": "Doe",
  "nickname": "johndoe",
  "email": "john@example.com",
  "password": "securepassword123",
  "id_organization": 1
}
```
> `id_organization` es opcional.

**Respuesta `201`:**
```json
{
  "message": "User registered successfully",
  "user": {
    "primary_compose": "<hash>",
    "nickname": "johndoe",
    "email": "john@example.com"
  }
}
```

---

#### `POST /api/users/login/`
Autentica al usuario con email y contraseña. Retorna un `access_token` (corta duración) y un `refresh_token`.

**Body JSON:**
```json
{
  "email": "john@example.com",
  "password": "securepassword123"
}
```

**Respuesta `200`:**
```json
{
  "message": "Login successful",
  "user": { "primary_compose": "...", "nickname": "...", "email": "...", "name": "...", "last_name": "..." },
  "access_token": "<jwt>",
  "refresh_token": "<jwt>"
}
```

---

#### `POST /api/users/refresh-token/`
Renueva el `access_token` usando un `refresh_token` válido.

**Body JSON:**
```json
{ "refresh_token": "<jwt>" }
```

**Respuesta `200`:**
```json
{
  "message": "Token refreshed successfully",
  "access_token": "<nuevo_jwt>",
  "user": { "primary_compose": "...", "nickname": "...", "email": "..." }
}
```

---

### Usuarios

#### `GET /api/users/list/`
Lista todos los usuarios activos (con sus organizaciones si aplica).

**Respuesta `200`:**
```json
{
  "users": [
    {
      "primary_compose": "...",
      "name": "...",
      "last_name": "...",
      "nickname": "...",
      "email": "...",
      "create_date": "...",
      "organization": { "id_organization": 1, "name": "Acme Corp" }
    }
  ]
}
```

---

#### `GET /api/users/<primary_compose>/`
Retorna la información completa de un usuario específico.

**Respuesta `200`:**
```json
{
  "user": {
    "primary_compose": "...",
    "name": "...", "last_name": "...", "nickname": "...", "email": "...",
    "create_date": "...", "last_connection": "...",
    "receive_notification": true, "disable": false,
    "organization": { "id_organization": 1, "name": "Acme Corp" }
  }
}
```

---

#### `PUT /PATCH /api/users/<primary_compose>/update/`
Actualiza campos permitidos del usuario. Para cambiar la contraseña se requiere `current_password`.

**Body JSON (campos opcionales):**
```json
{
  "name": "Jane",
  "last_name": "Doe",
  "email": "newemail@example.com",
  "receive_notification": false,
  "current_password": "oldpass",
  "password": "newpass"
}
```

**Respuesta `200`:**
```json
{ "message": "User updated successfully", "user": { "primary_compose": "...", "nickname": "...", "email": "..." } }
```

---

#### `DELETE /api/users/<primary_compose>/delete/`
Soft-delete: marca al usuario como deshabilitado (`disable=True`) sin eliminar el registro.

**Respuesta `200`:**
```json
{ "message": "User deleted successfully" }
```

---

#### `GET /api/users/<primary_compose>/tier/` 🔒
Retorna el tier activo del usuario. Si pertenece a una organización, devuelve el tier de la organización.

**Respuesta `200`:**
```json
{
  "tier": {
    "id_tier": 1, "name": "Pro", "price": 29.99,
    "duration_days": 30, "max_requests_month": 100,
    "max_file_size_mb": 50, "max_files_stored": 20,
    "allow_api_access": true,
    "date_purchase": "...", "date_limit": "...", "requests_used": 5
  }
}
```

---

#### `POST /api/users/<primary_compose>/tier/purchase/`
Compra un tier para el usuario (o para su organización si pertenece a una).

**Body JSON:**
```json
{ "id_tier": 2 }
```

**Respuesta `201`:**
```json
{
  "message": "Tier purchased successfully",
  "tier": { "id_tier": 2, "name": "Enterprise", "date_limit": "..." }
}
```

---

### Tiers (Planes)

#### `GET /api/users/tier/list/`
Lista todos los tiers disponibles.

**Respuesta `200`:**
```json
{
  "tiers": [
    { "id_tier": 1, "name": "Free", "price": 0.0, "duration_days": 30,
      "max_requests_month": 10, "max_file_size_mb": 5,
      "max_files_stored": 3, "allow_api_access": false }
  ]
}
```

---

#### `POST /api/users/tier/register/` 🔒
Crea un nuevo tier.

**Body JSON:**
```json
{
  "name": "Pro",
  "price": 29.99,
  "duration_days": 30,
  "max_requests_month": 100,
  "max_file_size_mb": 50,
  "max_files_stored": 20,
  "allow_api_access": true
}
```

**Respuesta `201`:**
```json
{ "message": "Tier registered successfully", "tier": { "id_tier": 2, "name": "Pro" } }
```

---

#### `PUT /api/users/tier/<id_tier>/update/` 🔒
Actualiza un tier existente (solo los campos enviados).

**Body JSON (campos opcionales):**
```json
{ "price": 19.99, "max_requests_month": 200 }
```

**Respuesta `200`:**
```json
{ "message": "Tier updated successfully", "tier": { "id_tier": 2, "name": "Pro" } }
```

---

#### `DELETE /api/users/tier/<id_tier>/delete/` 🔒
Elimina un tier por su id.

**Respuesta `200`:**
```json
{ "message": "Tier deleted successfully" }
```

---

### Organizaciones

#### `GET /api/users/organization/list/`
Lista todas las organizaciones registradas, incluyendo información del owner.

**Respuesta `200`:**
```json
{
  "organizations": [
    {
      "id_organization": 1, "name": "Acme Corp",
      "size": 50, "industry": "Tech", "contact_email": "contact@acme.com",
      "owner": { "primary_compose": "...", "name": "John", "nickname": "johndoe" }
    }
  ]
}
```

---

#### `POST /api/users/organization/register/`
Registra una nueva organización.

**Body JSON:**
```json
{
  "name": "Acme Corp",
  "size": 50,
  "industry": "Technology",
  "contact_email": "contact@acme.com",
  "owner_id": "<primary_compose>"  
}
```
> `owner_id`, `size`, `industry` y `contact_email` son opcionales.

**Respuesta `201`:**
```json
{
  "message": "Organization registered successfully",
  "organization": {
    "id_organization": 1, "name": "Acme Corp",
    "owner": { "primary_compose": "...", "name": "...", "nickname": "..." }
  }
}
```

---

#### `GET /api/users/organization/<id_organization>/`
Retorna los datos de una organización, incluyendo el owner.

**Respuesta `200`:**
```json
{
  "organization": {
    "id_organization": 1, "name": "Acme Corp",
    "size": 50, "industry": "Tech", "contact_email": "...",
    "owner": { "primary_compose": "...", "name": "...", "last_name": "...", "nickname": "...", "email": "..." }
  }
}
```

---

#### `PUT /api/users/organization/<id_organization>/update/` 🔒
Actualiza los campos de una organización. Para cambiar el owner envía `owner_id`; usa `null` para removerlo.

**Body JSON (campos opcionales):**
```json
{
  "name": "New Name",
  "size": 200,
  "industry": "Finance",
  "contact_email": "new@corp.com",
  "owner_id": "<primary_compose>"
}
```

**Respuesta `200`:**
```json
{ "message": "Organization updated successfully", "organization": { "id_organization": 1, "name": "...", "owner": {...} } }
```

---

#### `DELETE /api/users/organization/<id_organization>/delete/` 🔒
Elimina una organización permanentemente.

**Respuesta `200`:**
```json
{ "message": "Organization deleted successfully" }
```

---

#### `GET /api/users/organization/<id_organization>/tier/`
Retorna el tier activo más reciente de la organización.

**Respuesta `200`:**
```json
{
  "tier": {
    "id_tier": 2, "name": "Enterprise", "price": 99.99,
    "duration_days": 365, "max_requests_month": 5000,
    "max_file_size_mb": 500, "max_files_stored": 200,
    "allow_api_access": true,
    "date_purchase": "...", "date_limit": "...", "requests_used": 120
  }
}
```

---

#### `POST /api/users/organization/<id_organization>/tier/purchase/`
Asigna un nuevo tier a una organización.

**Body JSON:**
```json
{ "id_tier": 2 }
```

**Respuesta `201`:**
```json
{
  "message": "Tier purchased/updated successfully",
  "organization_tier": {
    "organization": 1, "tier": 2,
    "date_purchase": "...", "date_limit": "...", "requests_used": 0
  }
}
```

---

#### `PUT /api/users/organization/<id_organization>/tier/update/`
Reemplaza el tier activo de la organización (crea un nuevo registro de tier).

**Body JSON:**
```json
{ "id_tier": 3 }
```

**Respuesta `200`:** Igual que `tier/purchase/`.

---

#### `DELETE /api/users/organization/<id_organization>/tier/delete/`
Elimina el registro de tier más reciente de la organización.

**Respuesta `200`:**
```json
{ "message": "Organization tier deleted successfully" }
```

---

### Métodos de Pago

#### `GET /api/users/<primary_compose>/payment-methods/` 🔒
Lista los métodos de pago registrados para un usuario.

**Respuesta `200`:**
```json
{
  "payment_methods": [
    { "id_method_pay": 1, "type": "credit_card", "num_card": "**** 1234",
      "expiration_date": "2027-12", "owner": "John Doe",
      "is_default": true, "is_active": true }
  ]
}
```

---

#### `POST /api/users/<primary_compose>/payment-methods/register/` 🔒
Registra un nuevo método de pago.

**Body JSON:**
```json
{
  "type": "credit_card",
  "num_card": "4111111111111234",
  "cvv": "123",
  "expiration_date": "2027-12",
  "owner": "John Doe",
  "id_organization": 1,
  "is_default": true
}
```

**Respuesta `201`:**
```json
{
  "message": "Payment method registered successfully",
  "payment_method": { "id_method_pay": 1, "type": "credit_card", "num_card": "...", "is_default": true }
}
```

---

#### `PUT /PATCH /api/users/<primary_compose>/payment-methods/<id_method_pay>/update/` 🔒
Actualiza un método de pago existente.

**Body JSON (campos opcionales):**
```json
{
  "type": "debit_card",
  "expiration_date": "2028-06",
  "is_default": false,
  "is_active": true
}
```

**Respuesta `200`:**
```json
{ "message": "Payment method updated successfully", "payment_method": { "id_method_pay": 1, "type": "...", "is_default": false, "is_active": true } }
```

---

#### `DELETE /api/users/<primary_compose>/payment-methods/<id_method_pay>/delete/` 🔒
Desactiva un método de pago (soft-delete: `is_active=False`).

**Respuesta `200`:**
```json
{ "message": "Payment method deactivated successfully" }
```

---

### Transacciones

#### `GET /api/users/<primary_compose>/transactions/` 🔒
Lista todas las transacciones de un usuario.

**Respuesta `200`:**
```json
{
  "transactions": [
    {
      "id_transaction": 1,
      "organization_id": 1,
      "tier__name": "Pro",
      "method_pay__type": "credit_card",
      "status__name": "completed",
      "amount": 29.99,
      "currency": "USD",
      "date_pay": "...",
      "date_create": "...",
      "description": "Monthly subscription",
      "retrieve_code": "TXN-001"
    }
  ]
}
```

---

#### `POST /api/users/transactions/register/` 🔒
Registra una nueva transacción.

**Body JSON:**
```json
{
  "id_organization": 1,
  "primary_compose": "<primary_compose>",
  "id_tier": 2,
  "id_method_pay": 1,
  "id_status": 1,
  "amount": 29.99,
  "currency": "USD",
  "date_pay": "2026-04-24T12:00:00",
  "description": "Monthly Pro subscription",
  "retrieve_code": "TXN-001"
}
```

**Respuesta `201`:**
```json
{
  "message": "Transaction registered successfully",
  "transaction": { "id_transaction": 1, "amount": 29.99, "currency": "USD", "retrieve_code": "TXN-001" }
}
```

---

#### `GET /api/users/transactions/<id_transaction>/` 🔒
Retorna el detalle completo de una transacción.

**Respuesta `200`:**
```json
{
  "transaction": {
    "id_transaction": 1,
    "organization": 1,
    "user": "<primary_compose>",
    "tier": { "id_tier": 2, "name": "Pro" },
    "method_pay": { "id_method_pay": 1, "type": "credit_card" },
    "status": { "id_status": 1, "name": "completed" },
    "amount": 29.99,
    "currency": "USD",
    "date_pay": "...",
    "date_create": "...",
    "description": "Monthly Pro subscription",
    "retrieve_code": "TXN-001"
  }
}
```

---

#### `PUT /api/users/transactions/<id_transaction>/update/` 🔒
Actualiza los campos de una transacción existente.

**Body JSON (campos opcionales):**
```json
{
  "amount": 35.00,
  "description": "Updated subscription package",
  "id_status": 2
}
```

**Respuesta `200`:**
```json
{ "message": "Transaction updated successfully" }
```

---

#### `DELETE /api/users/transactions/<id_transaction>/delete/` 🔒
Elimina físicamente el registro de la transacción.

**Respuesta `200`:**
```json
{ "message": "Transaction deleted successfully" }
```

---

## Base de Datos

### tbl_user

Tabla principal de usuarios de la aplicación.

| Campo | Tipo | Restricción | Descripción |
|---|---|---|---|
| `primary_compose` | `VARCHAR(100)` | `PK` | Identificador compuesto generado a partir de *nickname*, *email* y *create_date* |
| `compose_key` | `VARCHAR(300)` | | Llave compuesta para JWT, generada con *nickname*, *email*, *create_date* y la llave secreta |
| `id_organization` | `INT` | `FK`, opcional | Identificador de la organización a la que pertenece el usuario |
| `name` | `VARCHAR(100)` | `NOT NULL` | Nombres del usuario |
| `last_name` | `VARCHAR(100)` | `NOT NULL` | Apellidos del usuario |
| `nickname` | `VARCHAR(50)` | `UNIQUE`, `NOT NULL` | Nombre de pila único dentro de la aplicación |
| `email` | `VARCHAR(100)` | `UNIQUE`, `NOT NULL` | Correo electrónico del usuario |
| `password` | `VARCHAR(200)` | `NOT NULL` | Contraseña encriptada con hash SHA-256 |
| `create_date` | `TIMESTAMP` | `NOT NULL` | Fecha de creación del usuario |
| `last_connection` | `TIMESTAMP` | | Última conexión del usuario a la aplicación |
| `disable` | `BOOLEAN` | `DEFAULT FALSE` | Indica si el usuario está deshabilitado por la empresa o por actividad sospechosa |
| `receive_notification` | `BOOLEAN` | `DEFAULT TRUE` | Indica si el usuario desea recibir notificaciones de la aplicación |

---

### tbl_tier

Planes de suscripción disponibles en la plataforma.

| Campo | Tipo | Restricción | Descripción |
|---|---|---|---|
| `id_tier` | `INT` | `PK` | Identificador único del plan |
| `name` | `VARCHAR(100)` | `NOT NULL` | Nombre del plan (ej. Free, Pro, Enterprise) |
| `price` | `FLOAT(2)` | `NOT NULL` | Precio del plan |
| `duration_days` | `INT` | `NOT NULL` | Duración del plan en días |
| `max_requests_month` | `INT` | `NOT NULL` | Límite de solicitudes de forecasting por mes |
| `max_file_size_mb` | `INT` | `NOT NULL` | Tamaño máximo permitido por archivo en MB |
| `max_files_stored` | `INT` | `NOT NULL` | Número máximo de archivos almacenados simultáneamente |
| `allow_api_access` | `BOOLEAN` | `DEFAULT FALSE` | Indica si el plan permite acceso vía API |

---

### user_x_tier

Relación entre usuarios individuales y su plan activo. Aplica únicamente a usuarios que no pertenecen a una organización con plan enterprise.

| Campo | Tipo | Restricción | Descripción |
|---|---|---|---|
| `primary_compose` | `VARCHAR(100)` | `PK`, `FK → tbl_user` | Identificador compuesto del usuario |
| `id_tier` | `INT` | `PK`, `FK → tbl_tier` | Identificador del plan adquirido |
| `date_purchase` | `TIMESTAMP` | `PK` | Fecha en que se adquirió el plan |
| `date_limit` | `TIMESTAMP` | | Fecha de expiración del plan |
| `requests_used` | `INT` | `DEFAULT 0` | Contador de solicitudes realizadas en el período actual |

---

### tbl_organization

Organizaciones empresariales registradas en la plataforma.

| Campo | Tipo | Restricción | Descripción |
|---|---|---|---|
| `id_organization` | `INT` | `PK` | Identificador único de la organización |
| `name` | `VARCHAR(100)` | `NOT NULL` | Nombre de la organización |
| `size` | `INT` | | Cantidad de empleados, usado para calcular el precio según el tamaño de la empresa |
| `industry` | `VARCHAR(200)` | | Industria o sector al que pertenece la organización |
| `contact_email` | `VARCHAR(100)` | | Correo de contacto principal de la organización |

---

### organization_x_tier

Relación entre organizaciones y su plan activo.

| Campo | Tipo | Restricción | Descripción |
|---|---|---|---|
| `id_organization` | `INT` | `PK`, `FK → tbl_organization` | Identificador de la organización |
| `id_tier` | `INT` | `PK`, `FK → tbl_tier` | Identificador del plan adquirido |
| `date_purchase` | `TIMESTAMP` | `PK` | Fecha en que se adquirió el plan |
| `date_limit` | `TIMESTAMP` | | Fecha de expiración del plan |
| `requests_used` | `INT` | `DEFAULT 0` | Contador de solicitudes realizadas por la organización en el período actual |

---

### tbl_file

Archivos de datos subidos por los usuarios para realizar forecasting.

| Campo | Tipo | Restricción | Descripción |
|---|---|---|---|
| `compose_key` | `VARCHAR(200)` | `PK` | Identificador compuesto generado a partir de *name* y *primary_compose* |
| `primary_compose` | `VARCHAR(100)` | `FK → tbl_user` | Identificador del usuario propietario del archivo |
| `name` | `VARCHAR(100)` | `NOT NULL` | Nombre original del archivo |
| `file_type` | `VARCHAR(50)` | `NOT NULL` | Tipo de archivo (ej. `csv`, `xlsx`, `json`) |
| `size_kb` | `INT` | | Tamaño del archivo en kilobytes |
| `storage_path` | `VARCHAR(200)` | `NOT NULL` | Ruta de almacenamiento interno del archivo |
| `row_count` | `INT` | | Número de filas detectadas en el archivo |
| `column_names` | `VARCHAR(500)` | | Lista de nombres de columnas separados por coma |
| `date_column` | `VARCHAR(50)` | | Nombre de la columna que contiene las fechas de la serie de tiempo |
| `target_column` | `VARCHAR(50)` | | Nombre de la columna que contiene los valores a predecir |
| `date_add` | `TIMESTAMP` | `NOT NULL` | Fecha en que se subió el archivo |

---

### tbl_model

Modelos de forecasting disponibles en la plataforma.

| Campo | Tipo | Restricción | Descripción |
|---|---|---|---|
| `id_model` | `INT` | `PK` | Identificador único del modelo |
| `name` | `VARCHAR(50)` | `NOT NULL` | Nombre del modelo (ej. ARIMA, Prophet, LSTM) |
| `description` | `VARCHAR(200)` | | Descripción breve del modelo y sus casos de uso recomendados |
| `hyperparameters_schema` | `VARCHAR(500)` | | JSON Schema con los hiperparámetros aceptados y sus valores válidos |
| `requires_date_col` | `BOOLEAN` | `DEFAULT TRUE` | Indica si el modelo requiere una columna de fecha |
| `requires_target_col` | `BOOLEAN` | `DEFAULT TRUE` | Indica si el modelo requiere una columna objetivo definida |

---

### tbl_status

Catálogo de estados posibles para una solicitud de forecasting.

| Campo | Tipo | Restricción | Descripción |
|---|---|---|---|
| `id_status` | `INT` | `PK` | Identificador único del estado |
| `status` | `VARCHAR(50)` | `NOT NULL` | Nombre del estado (ej. `pending`, `processing`, `success`, `failed`) |
| `description` | `VARCHAR(100)` | | Descripción del estado para mostrar en la interfaz |

---

### tbl_requests

Solicitudes de forecasting realizadas por los usuarios.

| Campo | Tipo | Restricción | Descripción |
|---|---|---|---|
| `id_request` | `BIGINT` | `PK` | Identificador único de la solicitud |
| `primary_compose` | `VARCHAR(100)` | `FK → tbl_user` | Identificador del usuario que realizó la solicitud |
| `id_model` | `INT` | `FK → tbl_model` | Modelo de forecasting utilizado |
| `id_status` | `INT` | `FK → tbl_status` | Estado actual de la solicitud |
| `compose_key_file` | `VARCHAR(200)` | `FK → tbl_file` | Identificador del archivo de datos utilizado |
| `model_params` | `VARCHAR(500)` | | JSON con los hiperparámetros configurados para la ejecución del modelo |
| `forecast_horizon` | `INT` | `NOT NULL` | Número de pasos hacia adelante a predecir |
| `frequency` | `VARCHAR(50)` | `NOT NULL` | Frecuencia de la serie de tiempo (ej. `daily`, `weekly`, `monthly`) |
| `date_request` | `TIMESTAMP` | `NOT NULL` | Fecha en que se realizó la solicitud |
| `date_process` | `TIMESTAMP` | | Fecha en que inició el procesamiento |
| `date_success` | `TIMESTAMP` | | Fecha en que finalizó el proceso (exitoso o con error) |
| `error_message` | `VARCHAR(500)` | | Mensaje de error en caso de fallo, para mostrar al usuario |

---

### tbl_results

Resultado general de una solicitud de forecasting completada.

| Campo | Tipo | Restricción | Descripción |
|---|---|---|---|
| `id_request` | `BIGINT` | `PK`, `FK → tbl_requests` | Identificador de la solicitud asociada |
| `primary_compose` | `VARCHAR(100)` | `PK`, `FK → tbl_user` | Identificador del usuario propietario |
| `result_name` | `VARCHAR(100)` | `NOT NULL` | Nombre con el que se guardó el archivo de resultados |
| `storage_path` | `VARCHAR(200)` | | Ruta de almacenamiento del archivo de resultados exportable |
| `metric_mae` | `FLOAT` | | Error absoluto medio (MAE) del modelo en datos de validación |
| `metric_rmse` | `FLOAT` | | Raíz del error cuadrático medio (RMSE) del modelo |
| `metric_mape` | `FLOAT` | | Error porcentual absoluto medio (MAPE) del modelo |
| `rows_predicted` | `INT` | | Número de filas de predicción generadas |
| `date_create` | `TIMESTAMP` | `NOT NULL` | Fecha en que se generó el resultado |

---

### tbl_forecast_rows

Filas individuales de predicción generadas por una solicitud. Permite graficar y consultar directamente desde la base de datos sin necesidad de parsear archivos externos.

| Campo | Tipo | Restricción | Descripción |
|---|---|---|---|
| `id_forecast` | `BIGINT` | `PK` | Identificador único de la fila de predicción |
| `id_request` | `BIGINT` | `FK → tbl_requests` | Solicitud que generó esta predicción |
| `forecast_date` | `TIMESTAMP` | `NOT NULL` | Fecha correspondiente al valor predicho |
| `predicted_value` | `FLOAT` | `NOT NULL` | Valor predicho por el modelo |
| `lower_bound` | `FLOAT` | | Límite inferior del intervalo de confianza |
| `upper_bound` | `FLOAT` | | Límite superior del intervalo de confianza |

---

### tbl_audit_log

Registro de auditoría de acciones importantes realizadas por los usuarios. Útil para detectar actividad sospechosa y cumplimiento en cuentas enterprise.

| Campo | Tipo | Restricción | Descripción |
|---|---|---|---|
| `id_log` | `BIGINT` | `PK` | Identificador único del registro de auditoría |
| `primary_compose` | `VARCHAR(100)` | `FK → tbl_user` | Usuario que realizó la acción |
| `id_request` | `BIGINT` | `FK → tbl_requests`, opcional | Solicitud asociada a la acción, si aplica |
| `action` | `VARCHAR(50)` | `NOT NULL` | Tipo de acción registrada (ej. `login`, `file_upload`, `request_created`, `result_download`) |
| `detail` | `VARCHAR(500)` | | Detalle adicional de la acción en formato JSON |
| `ip_address` | `VARCHAR(50)` | | Dirección IP desde donde se realizó la acción |
| `created_at` | `TIMESTAMP` | `NOT NULL` | Fecha y hora en que ocurrió la acción |