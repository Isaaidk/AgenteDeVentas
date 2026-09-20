# Fase 1 — Identidad de negocio: API de usuarios y roles

- **Estado**: implementada; **criterio 5 pendiente** del cierre de F0.1
- **Depende de**: F0; F0.1 (criterio 5); `tenant-service` (tabla `tenants`); `auth-service` (`auth_users`)
- **Bloquea a**: F2 (el edge no puede resolver autorización sin esto)
- **Dependencia aprobada**: `email-validator==2.2.0` en `requirements.txt` (mismo pin que `auth-service`, ya presente en el proyecto)

## Objetivo

Convertir `user-service` de «solo esquema» en un servicio con API real: gestionar usuarios, roles, permisos y asignaciones dentro de un tenant, y exponer el endpoint interno que el edge necesita para resolver tenant, roles y permisos.

Hoy `Servicios/user-service/src/main.py` es un bootstrap de 11 líneas que solo tiene `/health`, aunque el esquema ya está migrado con constraints de aislamiento en `Servicios/user-service/src/application/001_identity_schema.py`.

## Alcance

`user-service` únicamente. No se toca `auth-service` ni `tenant-service`.

## Entregables

1. Capas nuevas siguiendo el patrón de `tenant-service`: `domain/`, `application/`, `infrastructure/repository.py`, `schemas.py`.
2. API pública (versionada, consumida a través del edge):
   - `POST /api/v1/users`
   - `GET /api/v1/users/{user_id}`
   - `GET /api/v1/users` (paginado con `limit`/`offset`)
   - `PATCH /api/v1/users/{user_id}`
   - `DELETE /api/v1/users/{user_id}` (soft delete: `status = inactive`)
   - `POST /api/v1/roles`, `GET /api/v1/roles`, `PATCH /api/v1/roles/{role_id}`
   - `POST /api/v1/users/{user_id}/roles`, `DELETE /api/v1/users/{user_id}/roles/{role_id}`
3. Endpoint interno: `GET /internal/authorization`.
4. Tests async con SQLite, incluido el test de cruce entre tenants.

### Contrato de `GET /internal/authorization` — congelado

Congelado en **[ADR-004](../adr/004-contrato-autorizacion-interna.md)**. No renegociar la forma durante la implementación.

- Entrada: header `X-Auth-User-Id` (el `auth_user_id` que `auth-service` devolvió en `X-User-Id`).
- `200`: `user_id`, `tenant_id`, `roles` y `permissions` (listas de cadenas, ordenadas y sin duplicados).
- `403` si el usuario existe pero su `status` no es `active`.
- `404` si no existe usuario de negocio para ese `auth_user_id`.
- El edge traduce `403` y `404` a `403` para el cliente, sin revelar cuál fue.
- Sin datos personales y sin catálogo de permisos de negocio (puede venir vacío).

## Tareas

1. ✅ **Contrato de `/internal/authorization` congelado** en [ADR-004](../adr/004-contrato-autorizacion-interna.md). No renegociar la forma durante la implementación.
2. Modelos/schemas Pydantic y casos de uso con `tenant_id` obligatorio y explícito.
3. Repositorio SQLAlchemy: toda consulta filtra por `tenant_id`; `LIMIT`/`OFFSET` en el listado.
4. Reglas de negocio y errores: `auth_user_id` repetido en otro tenant → **409**; `UNIQUE (tenant_id, email)` violado → **409**; recurso inexistente o de otro tenant → **404**; usuario no `active` → **403** en el endpoint interno.
5. Endpoint interno leyendo `X-Auth-User-Id`. El cierre del puerto 8003 es de **F2**, no de F1 (ver riesgo aceptado).
6. Tests: camino feliz, bordes, cruce entre tenants, soft delete, y `404`/`403`/`422` del endpoint interno.

## Criterios de aceptación

| # | Criterio | Cómo se verifica |
| --- | --- | --- |
| 1 | Los endpoints de usuarios y roles funcionan | `docker compose run --rm user-service pytest` en verde |
| 2 | Un mismo `auth_user_id` no puede pertenecer a dos tenants | Test dedicado espera **409** al reintentar con otro `tenant_id` |
| 3 | Un usuario no ve datos de otro tenant | Test que pide el recurso de otro tenant espera **404** |
| 4 | `/internal/authorization` resuelve tenant, roles y permisos | Test: 200 con el JSON del contrato para un `auth_user_id` válido; 404 para uno inexistente |
| 5 | La migración está aplicada y es la head | `docker compose run --rm user-service alembic current` → `001_identity_schema (head)` |
| 6 | El aislamiento está en los constraints, no solo en el código | `UNIQUE (tenant_id, id)`, `UNIQUE (auth_user_id)` y FK compuestas presentes en `src/models.py` |
| 7 | Sin lógica de negocio en el router | Revisión de `revisor-codigo`: los routers solo orquestan casos de uso |

## Riesgos

| Riesgo | Mitigación |
| --- | --- |
| **`/internal/authorization` es alcanzable desde el host** hasta que F2 cierre los puertos: el puerto 8003 sigue publicado y cualquiera que conozca un `auth_user_id` podría leer su tenant y sus roles | Riesgo **aceptado y acotado a F1** (entorno local, sin datos reales, y F2 es la fase siguiente). Prohibido añadir a la respuesta cualquier dato personal o secreto (ADR-004, regla 3) |
| Sin RLS (ADR-003), un `WHERE tenant_id` olvidado filtra datos | Test de cruce por cada recurso, obligatorio para cerrar la fase |
| Falla al aplicar la migración porque `tenants` no existe | Orden de despliegue: `tenant-service` primero. Verificar con `alembic current` en ambos |
| El contrato interno se vuelve un punto de acoplamiento rígido con el gateway | Mantenerlo mínimo (`user_id`, `tenant_id`, `roles`, `permissions`) y sin datos personales |
| `pytest` no descubre los tests | Mantener el patrón `src/test_*.py` que ya funciona en `tenant-service` |

## Fuera de alcance

- Contraseñas, JWT o refresh tokens: son de `auth-service`. Nota deliberada: `user-service` no guarda credenciales, solo el vínculo `auth_user_id`.
- RLS (F3) y caché de autorización en Redis (F3).
- Cualquier cambio en `api-gateway`.

## Cierre

`revisor-codigo` audita el diff contra ADR-002, ADR-003 y ADR-004. Sin veredicto `aprobado`, no se abre F2. La revisión debe cubrir además los dos pendientes mecánicos de F0 que siguen abiertos.
