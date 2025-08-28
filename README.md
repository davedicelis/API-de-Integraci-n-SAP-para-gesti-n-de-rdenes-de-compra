# SAP Integration API - Sistema de Órdenes de Compra

**API REST empresarial para integración con SAP** que implementa patrones de resiliencia para la gestión de órdenes de compra con proveedores. Simula un entorno real de integración SAP con circuit breakers, reintentos, cache y logging estructurado.

## 📁 Estructura del Proyecto

```
prueba_tecnica_api/
├── 🏢 sap_integration_api/         # Proyecto Django principal
│   ├── settings.py                 # Configuración completa (JWT, CORS, SAP)
│   ├── urls.py                     # Enrutamiento de la API
│   ├── wsgi.py & asgi.py          # Configuración de servidor , la "conexión" entre el servidor web y la aplicación Django
│   └── __init__.py
│
├── 📦 orders/                      # Gestión de órdenes de compra
│   ├── models.py                   # Order & OrderItem models
│   ├── serializers.py              # Validación y serialización API
│   ├── views.py                    # Endpoints REST con validación SAP
│   ├── urls.py                     # Rutas específicas de órdenes
│   ├── admin.py                    # Interface de administración
│   └── migrations/                 # Esquema de base de datos
│
├── 🔌 sap_service/                 # Integración SAP
│   ├── services.py                 # SAPIntegrationService (core)
│   ├── views.py                    # Endpoints de proveedores
│   ├── urls.py                     # Rutas SAP
│   └── mock_data/
│       └── providers.json          # Datos de prueba
│
├── 📊 logs/                        # Sistema de logging
│   └── sap_integration.log         # Logs estructurados
│
├── 📄 manage.py                    # Django CLI
├── 📄 requirements.txt             # Dependencias Python
└── 📄 db.sqlite3                  # Base de datos
```

## ⚙️ Tecnologías y Dependencias

### Core Framework

- **Django 4.2.7** - Framework web principal
- **Django REST Framework 3.14.0** - API REST toolkit
- **SQLite** - Base de datos para desarrollo

### Autenticación y Seguridad

- **djangorestframework-simplejwt 5.3.0** - Autenticación JWT
- **django-cors-headers 4.3.1** - Configuración CORS

### Integración y Resiliencia

- **pybreaker 0.8.0** - Circuit Breaker Pattern
- **requests 2.31.0** - HTTP client para integraciones
- **python-decouple 3.8** - Gestión de configuración

### Documentación

- **drf-spectacular 0.26.5** - OpenAPI/Swagger automático

## 🚀 Instalación y Configuración

### Requisitos Previos

- Python 3.12+
- pip (gestor de paquetes)
- virtualenv (recomendado)

### Instalación Rápida

```bash
# 1. Navegar al directorio del proyecto
cd prueba_tecnica_api

# 2. Crear y activar entorno virtual
python -m venv venv
source venv/bin/activate  # Linux/Mac
# venv\Scripts\activate   # Windows

# 3. Instalar dependencias
pip install -r requirements.txt

# 4. Ejecutar migraciones de base de datos
python manage.py migrate

# 5. Crear superusuario (admin/admin123)
python manage.py createsuperuser

# 6. Iniciar servidor de desarrollo
python manage.py runserver
```

### Variables de Entorno (Opcional)

Crear archivo `.env` en la raíz:

```env
SECRET_KEY=tu_clave_secreta_django
DEBUG=True
SAP_FAILURE_RATE=0.1  # 10% de fallos SAP simulados
```

## 🔧 Configuración SAP

El sistema incluye configuración para simular integración SAP real:

```python
# En settings.py
SAP_INTEGRATION = {
    'MOCK_SAP_FAILURE_RATE': 0.1,           # 10% tasa de fallos
    'CIRCUIT_BREAKER_FAILURE_THRESHOLD': 5,  # 5 fallos para abrir CB
    'CIRCUIT_BREAKER_RECOVERY_TIMEOUT': 30,  # 30s recuperación
    'MAX_RETRY_ATTEMPTS': 3,                 # 3 reintentos máximo
    'RETRY_DELAY': 2,                        # 2s delay base
}
```

## API Endpoints

### Autenticación JWT

#### Obtener Token

```http
POST /api/auth/token/
Content-Type: application/json

{
  "username": "admin",
  "password": "admin123"
}
```

**Respuesta:**

```json
{
  "access": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
  "refresh": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9..."
}
```

#### Renovar Token

```http
POST /api/auth/token/refresh/
Content-Type: application/json

{
  "refresh": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9..."
}
```

### 🏭 Proveedores SAP

#### Obtener Lista de Proveedores

```http
GET /api/sap/providers/
Authorization: Bearer <access_token>
```

**Respuesta exitosa (200):**

```json
{
  "success": true,
  "data": [
    {
      "provider_id": "SAP-001",
      "name": "Tecnica Innovations SAS.",
      "country": "Colombia",
      "contact_email": "contact@tecnicainnovations.com",
      "phone": "+573002886281",
      "address": "Calle 140 # 12 -50 Bogota",
      "status": "active"
    }
  ],
  "count": 7,
  "circuit_breaker_status": "closed"
}
```

**Respuesta con fallo SAP (503):**

```json
{
  "success": false,
  "error": "SAP system temporarily unavailable - simulated failure",
  "error_type": "service_unavailable",
  "retry_after": 30,
  "circuit_breaker_status": "open"
}
```

#### Estado del Circuit Breaker

```http
GET /api/sap/circuit-breaker/status/
Authorization: Bearer <access_token>
```

### 📋 Órdenes de Compra

#### Listar Órdenes

```http
GET /api/orders/
Authorization: Bearer <access_token>
```

#### Crear Nueva Orden

```http
POST /api/orders/
Authorization: Bearer <access_token>
Content-Type: application/json

{
  "provider_id": "SAP-001",
  "items": [
    {
      "product_name": "Laptop Dell XPS 13",
      "quantity": 2,
      "price": "999.99"
    },
    {
      "product_name": "Mouse Inalámbrico",
      "quantity": 5,
      "price": "25.50"
    }
  ]
}
```

**Respuesta (201):**

```json
{
  "success": true,
  "message": "Order created successfully",
  "data": {
    "id": 1,
    "provider_id": "SAP-001",
    "order_date": "2025-08-28T10:30:00Z",
    "status": "pending",
    "total_amount": "2127.48",
    "items": [
      {
        "id": 1,
        "product_name": "Laptop Dell XPS 13",
        "quantity": 2,
        "price": "999.99",
        "subtotal": "1999.98"
      },
      {
        "id": 2,
        "product_name": "Mouse Inalámbrico",
        "quantity": 5,
        "price": "25.50",
        "subtotal": "127.50"
      }
    ]
  }
}
```

#### Detalles de Orden

```http
GET /api/orders/{id}/
Authorization: Bearer <access_token>
```

#### Estadísticas de Órdenes

```http
GET /api/orders/statistics/
Authorization: Bearer <access_token>
```

## 🔄 ¿Cómo Funciona?

### 1. **Flujo de Autenticación**

1. Cliente solicita token con credenciales
2. Sistema valida y genera JWT (60min access + 24h refresh)
3. Cliente incluye token en header `Authorization: Bearer <token>`
4. Middleware valida token en cada request

### 2. **Integración SAP con Resiliencia**

#### Circuit Breaker Pattern

- **CLOSED**: Operación normal, requests pasan a SAP
- **OPEN**: Fallos detectados, rechaza requests por 30s
- **HALF_OPEN**: Testing si SAP se recuperó

#### Sistema de Reintentos

```python
# Backoff exponencial con jitter
Intento 1: 2s + random(0,1)
Intento 2: 4s + random(0,1)
Intento 3: 8s + random(0,1)
```

#### Cache Inteligente

1. **Cache fresco** (5 minutos) - Respuesta inmediata
2. **Cache expirado** - Fallback durante fallos SAP
3. **Sin cache** - Error controlado

### 3. **Creación de Órdenes**

1. Validar datos de entrada (serializer)
2. **Verificar proveedor existe en SAP** (con circuit breaker)
3. Crear orden en **transacción atómica**
4. **Auto-cálculo** de subtotales y total
5. **Logging estructurado** de evento

### 4. **Monitoreo y Observabilidad**

- **Logs estructurados** con contexto rich
- **Métricas de circuit breaker** en tiempo real
- **Estadísticas de órdenes** por estado/proveedor
- **Health checks** para infraestructura

## 📚 Documentación Interactiva

Una vez iniciado el servidor (`python manage.py runserver`):

- **🎯 Swagger UI**: http://localhost:8000/api/docs/
- **📖 ReDoc**: http://localhost:8000/api/redoc/
- **🔧 Admin Panel**: http://localhost:8000/admin/
- **📊 Schema OpenAPI**: http://localhost:8000/api/schema/

## 🧪 Pruebas y Testing

### Escenarios de Prueba

1. **Autenticación Básica**

```bash
curl -X POST http://localhost:8000/api/auth/token/ \
  -H "Content-Type: application/json" \
  -d '{"username": "admin", "password": "admin123"}'
```

2. **Obtener Proveedores SAP**

```bash
curl -X GET http://localhost:8000/api/sap/providers/ \
  -H "Authorization: Bearer <tu_token>"
```

3. **Crear Orden de Prueba**

```bash
curl -X POST http://localhost:8000/api/orders/ \
  -H "Authorization: Bearer <tu_token>" \
  -H "Content-Type: application/json" \
  -d '{
    "provider_id": "SAP-001",
    "items": [
      {
        "product_name": "Producto Test",
        "quantity": 1,
        "price": "100.00"
      }
    ]
  }'
```

### Probar Circuit Breaker

El sistema simula fallos SAP al 10%. Para probar:

1. Realizar múltiples llamadas a `/api/sap/providers/`
2. Observar respuestas **503** ocasionales
3. Después de 5 fallos consecutivos, el circuit breaker se abre
4. Verificar en `/api/sap/circuit-breaker/status/`

## 📊 Logging y Monitoreo

### Archivos de Log

- **Archivo**: `logs/sap_integration.log`
- **Consola**: Output de desarrollo

### Eventos Registrados

- `sap_providers_request` - Solicitudes de proveedores
- `sap_providers_fetch_success` - Éxito obteniendo proveedores
- `sap_providers_fetch_failure` - Fallos en obtención
- `circuit_breaker_open` - Circuit breaker activado
- `order_create_request` - Solicitud de nueva orden
- `order_create_success` - Orden creada exitosamente
- `provider_validation` - Validación de proveedores

### Ejemplo de Log Estructurado

```json
{
  "level": "INFO",
  "timestamp": "2025-08-28T10:30:00Z",
  "event_type": "sap_providers_request",
  "user": "admin",
  "ip_address": "127.0.0.1",
  "providers_count": 7,
  "circuit_breaker_status": "closed"
}
```

## ⚠️ Troubleshooting

### Errores Comunes

#### "SAP system temporarily unavailable"

- ✅ **Normal** - Simulación de fallo SAP (10% rate)
- 🔄 Reintentar después de 30-60 segundos
- 📊 Verificar logs para detalles

#### "Circuit breaker is open"

- 🔴 SAP ha fallado 5+ veces consecutivas
- ⏱️ Esperar 30 segundos para auto-recuperación
- 📈 Verificar estado en `/api/sap/circuit-breaker/status/`

#### "Authentication credentials were not provided"

- 🔐 Incluir header: `Authorization: Bearer <token>`
- 🔄 Token puede haber expirado (60 min lifetime)
- 🆕 Usar refresh token para obtener nuevo access token

#### "Provider not found in SAP system"

- 📝 Verificar `provider_id` existe en `mock_data/providers.json`
- ✅ Usar solo proveedores con `status: "active"`

## 🔒 Configuración de Seguridad

### JWT Configuration

- **Access Token**: 60 minutos de vida
- **Refresh Token**: 24 horas de vida
- **Algoritmo**: HS256
- **Auto-rotation**: Habilitado

### CORS Configuration

```python
CORS_ALLOWED_ORIGINS = [
    "http://localhost:3000",  # React dev server
    "http://127.0.0.1:3000",
    "http://localhost:8080",  # Vue dev server
    "http://127.0.0.1:8080"
]
```

### Database Security

- SQLite para desarrollo (no producción)
- Migraciones automáticas incluidas
- Indexes optimizados para queries frecuentes

## 🛠️ Desarrollo y Extensión

### Estructura de Desarrollo

```bash
# Ejecutar en modo desarrollo
python manage.py runserver --settings=sap_integration_api.settings

# Crear nuevas migraciones
python manage.py makemigrations

# Shell interactivo de Django
python manage.py shell


```

---

**Este proyecto demuestra implementación enterprise de integración SAP con patrones de resiliencia, observabilidad completa y arquitectura escalable.**
