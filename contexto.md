# Contexto del proyecto AgenteDeVentas

## Resumen

AgenteDeVentas es una arquitectura de microservicios para un agente de ventas con enfoque SaaS multi-tenant. El sistema separa autenticacion, tenants, usuarios, agentes, conversaciones, clientes, productos, pedidos, conocimiento, notificaciones e integraciones.

## Stack

- Python 3.12 y FastAPI para servicios Python.
- Node.js, TypeScript y Express para `voice-service`.
- PostgreSQL 16 como base de datos.
- Redis y RabbitMQ incluidos en Docker Compose.
- SQLAlchemy 2 con modelos declarativos typed (`Mapped` y `mapped_column`).
- Alembic para migraciones.
- Pydantic Settings para configuracion por variables de entorno.
- Cloud SQL Connector para Google Cloud SQL.
- Docker Compose para ejecucion local y validacion.

## Servicios

- `api-gateway`: entrada del sistema, preparada para routing, CORS, rate limiting, versionado y propagacion de `tenant_id`. Actualmente solo tiene bootstrap y `/health`.
- `auth-service`: autenticacion implementada. Expone `POST /api/v1/auth/register`, `POST /api/v1/auth/login`, `POST /api/v1/auth/refresh`, `POST /api/v1/auth/logout` y `GET /internal/authorize` (validacion de token para el edge, pensado para `auth_request`). Posee las tablas `auth_users` y `refresh_tokens`; no guarda roles ni tenants.
- `tenant-service`: administra tenants y contiene el esquema SQLAlchemy/Alembic implementado.
- `user-service`: usuarios pertenecientes a cada tenant. Actualmente solo bootstrap y `/health`.
- `agent-service`: configuracion y comportamiento de agentes. Actualmente solo bootstrap y `/health`.
- `conversation-service`: conversaciones por canales como voice, WhatsApp, web e Instagram. Actualmente solo bootstrap y `/health`.
- `customer-service`: CRM basico. Actualmente solo bootstrap y `/health`.
- `product-service`: catalogo por tenant. Actualmente solo bootstrap y `/health`.
- `order-service`: pedidos y ventas. Actualmente solo bootstrap y `/health`.
- `knowledge-service`: preparado para conocimiento/RAG. Actualmente solo bootstrap y `/health`.
- `notification-service`: preparado para email, SMS, WhatsApp y push. Actualmente solo bootstrap y `/health`.
- `integration-service`: reservado para proveedores externos. Actualmente solo bootstrap y `/health`.
- `voice-service`: Node.js/TypeScript, endpoint `/health` y estructura preparada para WebSocket; no contiene logica de voz, STT, TTS ni providers.

## Tenant Service

Ruta: `Servicios/tenant-service/`.

Componentes principales:

- `src/main.py`: API FastAPI.
- `src/settings.py`: configuracion con Pydantic Settings.
- `src/database.py`: engine y sesiones SQLAlchemy async.
- `src/models.py`: modelos de persistencia.
- `src/schemas.py`: schemas Pydantic de tenant.
- `src/application.py`: casos de uso de tenant.
- `src/infrastructure/repository.py`: repositorio SQLAlchemy.
- `src/infrastructure/env.py`: entorno de Alembic.
- `src/application/001_baseline.py`: migracion inicial.
- `src/application/002_saas_schema.py`: migracion incremental del esquema SaaS.
- `src/application/003_drop_users_table.py`: retira `users` de `tenant-service`; la identidad de negocio vive en `user-service`.
- `src/test_tenant.py`: tests async aislados con SQLite.
- `alembic.ini`: configuracion de Alembic.

Endpoints funcionales del tenant-service:

- `GET /health`
- `POST /api/v1/tenants`
- `GET /api/v1/tenants/{tenant_id}`
- `GET /api/v1/tenants`
- `PATCH /api/v1/tenants/{tenant_id}`
- `DELETE /api/v1/tenants/{tenant_id}`: soft delete, cambia `status` a `inactive`.

Casos de uso:

- Crear tenant.
- Obtener por UUID.
- Obtener por slug.
- Listar con `limit` y `offset`.
- Actualizar tenant.
- Desactivar tenant sin borrar fisicamente.

Validaciones:

- Slug en formato lowercase con guiones.
- Pais ISO alpha-2.
- Idioma ISO 639-1.
- Zona horaria IANA mediante `zoneinfo`.
- Slug duplicado: HTTP 409.
- Tenant inexistente: HTTP 404.
- Payload invalido: HTTP 422 de FastAPI.
- Error no controlado: HTTP 500 generico con log interno.

## Esquema de base de datos

Tablas implementadas:

1. `tenants`
2. `users`
3. `agents`
4. `agent_tools`
5. `customers`
6. `products`
7. `product_variants`
8. `conversations`
9. `messages`
10. `calls`
11. `orders`
12. `order_items`
13. `knowledge_bases`
14. `knowledge_documents`
15. `knowledge_chunks`
16. `integrations`

Convenciones:

- Todas las PK son UUID.
- Fechas usan timestamps con zona horaria.
- Dinero usa `NUMERIC(12,2)`.
- Configuracion y metadatos usan JSONB.
- Los snapshots de `order_items` son `product_name` y `unit_price`.
- `integrations.credentials` esta en JSONB temporalmente; cifrado con Secret Manager es deuda tecnica bloqueante para produccion.

## Integridad multi-tenant

- `agents`, `customers`, `products` y `conversations` tienen `UNIQUE (tenant_id, id)`.
- `conversations` valida `(tenant_id, customer_id)` y `(tenant_id, agent_id)`.
- `calls` valida tenant contra conversation, customer y agent.
- `orders` valida tenant contra customer y conversation.
- Las tablas de recursos referencian `tenants` con `ON DELETE RESTRICT`.
- Las cascadas permitidas son agent -> agent_tools, product -> product_variants, conversation -> messages, order -> order_items, knowledge_base -> knowledge_documents y knowledge_document -> knowledge_chunks.
- `knowledge_chunks` incluye `tenant_id` desnormalizado para filtros directos junto al futuro indice vectorial.
- No se implemento todavia RLS ni contexto de tenant a nivel de sesion PostgreSQL.

## Migraciones

Versiones:

- `001_baseline`: crea `tenants` y el enum `tenant_status`.
- `002_saas_schema`: crea las otras 15 tablas, constraints e indices.
- `003_drop_users_table`: retira `users` de `tenant-service`; la identidad de negocio vive en `user-service`.

Comando:

```bash
docker compose run --rm tenant-service alembic upgrade head
```

Version esperada en `tenant-service`:

```text
003_drop_users_table (head)
```

Estado en la instancia remota: **por confirmar**. La ultima verificacion documentada fue `002_saas_schema (head)`.

## Cloud SQL

Instancia configurada:

```text
agentedeventas-508116:southamerica-west1:pg-starter-instance
```

Variables relevantes, solo en `.env` real:

```env
CLOUD_SQL_INSTANCE_CONNECTION_NAME=project:region:instance
DB_USER=postgres
DB_PASSWORD=TU_SECRETO
DB_NAME=postgres
DB_IP_TYPE=PUBLIC
```

El conector usa ADC de Google Cloud. El archivo ADC se monta en `tenant-service` en modo solo lectura:

```text
/root/.config/gcloud/application_default_credentials.json
```

Comandos de autenticacion:

```bash
gcloud auth application-default login
gcloud config set project agentedeventas-508116
gcloud auth application-default set-quota-project agentedeventas-508116
```

Migracion remota:

```bash
docker compose build tenant-service
docker compose run --rm tenant-service alembic upgrade head
docker compose up -d tenant-service
docker compose run --rm tenant-service alembic current
```

La migracion remota fue verificada con `002_saas_schema (head)` y el healthcheck devolvio `healthy`.

## Docker Compose

Compose incluye todos los microservicios, PostgreSQL, Redis y RabbitMQ. Los servicios tienen healthchecks. La validacion base es:

```bash
docker compose config
docker compose up -d
```

La validacion de servicios puede ejecutarse dentro de Docker, sin depender de la visibilidad de puertos de Codespaces:

```bash
docker compose exec -T tenant-service python -c "import urllib.request; print(urllib.request.urlopen('http://localhost:8000/health').read().decode())"
```

## Dependencias tenant-service

- FastAPI y Uvicorn.
- SQLAlchemy 2.
- Alembic.
- asyncpg y psycopg.
- Pydantic Settings.
- aiosqlite para tests aislados.
- pytest y pytest-asyncio.
- Cloud SQL Python Connector con asyncpg y pg8000.

## Pendientes

- Crear repositories y casos de uso para los demas agregados.
- Agregar RLS y pruebas que intenten cruces entre tenants.
- Corregir `knowledge_chunks` con FK compuesta `(tenant_id, document_id)` cuando exista una clave unica compatible en `knowledge_documents` y `knowledge_bases`.
- Definir la dimension de embeddings y activar pgvector en fase RAG.
- Cifrar `integrations.credentials` mediante Secret Manager.
- Separar roles PostgreSQL para runtime, migraciones y solo lectura.
- Nunca guardar contrasenas reales en `.env.example`, Git, README ni documentacion.

## Regla para futuros cambios

Mantener los servicios independientes. No compartir logica de dominio entre microservicios. Toda tabla nueva de negocio debe incluir `tenant_id`, indices apropiados y constraints que impidan mezclar datos de tenants.

## Propiedad de datos por servicio

Cada tabla tiene un unico servicio dueno. Ningun servicio lee ni escribe tablas de otro servicio.

| Servicio | Tablas que posee |
| --- | --- |
| `tenant-service` | `tenants` |
| `auth-service` | `auth_users`, `refresh_tokens` |
| `user-service` | `users`, `roles`, `permissions`, `role_permissions`, `user_roles` |

Reglas de separacion:

- `auth-service` solo hace autenticacion: credenciales, JWT, refresh tokens y validacion. No guarda roles ni tenants.
- `user-service` solo hace identidad de negocio, roles y multi-tenant. No guarda contrasenas.
- El enlace entre ambos es `users.auth_user_id`, un UUID plano con `UNIQUE` global, sin clave foranea entre servicios.

## Modelo de identidad (1 negocio : N usuarios)

- Un negocio (tenant) puede tener muchos usuarios.
- Un usuario pertenece a un solo negocio.
- El constraint `UNIQUE (auth_user_id)` en `users` impone en base de datos que un mismo usuario no pueda pertenecer a dos negocios.
- Los roles son por negocio: `roles` usa `UNIQUE (tenant_id, name)`, de modo que cada tenant define sus propios `Admin`, `Manager` y `Employee`.
- `user_roles` relaciona un usuario tenant-scoped con un rol tenant-scoped. Al llevar ambos `tenant_id`, los constraints impiden mezclar datos de tenants.

## Flujo de autenticacion y autorizacion (en el edge)

Los servicios no se llaman entre si. La orquestacion ocurre unicamente en el `api-gateway`.

1. El cliente llama al gateway con `Authorization: Bearer <access token>`.
2. El gateway valida el token contra `auth-service` (`GET /internal/authorize`).
3. El gateway resuelve tenant y roles contra `user-service` (`GET /internal/authorization`).
4. El gateway inyecta `X-Tenant-Id`, `X-Roles` y `X-Permissions` y hace proxy al servicio de negocio.
5. Los servicios de negocio confian en esos headers porque solo el gateway debe estar expuesto; viven en la red interna.

Estado actual y pendiente: hoy `docker-compose.yml` publica los puertos 8000-8012, de modo que los servicios de negocio son alcanzables directamente desde el host y cualquiera podria inyectar esos headers. Cerrar esos puertos y dejar `api-gateway` como unico edge es criterio de cierre de `docs/fases/fase-2.md`.

El JWT se mantiene minimo: `sub`, `type`, `jti`, `iat` y `exp`. No incluye tenant ni roles, que se resuelven frescos en el edge. Aislamiento de fallos: si `user-service` cae, la autenticacion y los demas servicios siguen funcionando, pero las rutas que requieren autorizacion responden 503.

Pendiente de endurecimiento: cachear en el edge la resolucion de `auth_user_id -> (tenant, roles)` y/o sincronizar por eventos (RabbitMQ) para reducir la dependencia de `user-service` en cada peticion.

## Orden de migraciones

Existe una dependencia de orden de despliegue (no de runtime) porque `user-service` referencia `tenants.id` para garantizar el aislamiento multi-tenant a nivel de base de datos:

1. `tenant-service` (crea `tenants`).
2. `user-service` (crea identidad, roles y permisos).
3. `auth-service` (independiente; solo `auth_users` y `refresh_tokens`).

Cada servicio usa su propia tabla de version de Alembic (`tenant_`, `user_` y `auth_alembic_version`).

## Deuda tecnica de esquema

La migracion `tenant-service/002_saas_schema` todavia posee tablas de otros dominios (`agents`, `agent_tools`, `customers`, `products`, `product_variants`, `conversations`, `messages`, `calls`, `orders`, `order_items`, `knowledge_bases`, `knowledge_documents`, `knowledge_chunks`, `integrations`). Su redistribucion hacia los servicios duenos es un milestone propio posterior (ver `docs/fases/fase-4.md`). `users` ya se retiro de `tenant-service` en la migracion `003_drop_users_table`; su aplicacion en la instancia remota esta por confirmar.
