# Fase 0.1 — DSN y conectividad local a PostgreSQL

- **Estado**: activa (abierta 2026-09-11)
- **Depende de**: F0
- **Bloquea a**: el cierre de F1 (criterio 5) y F2

## Objetivo

Que los servicios Python puedan **conectarse de verdad** a PostgreSQL. Hoy no pueden: la cadena de conexión que construye `docker-compose.yml` está rota por una contraseña con un `@` sin codificar, y la base local está vacía porque ningún servicio llegó a conectar nunca.

No es una fase de negocio. Es un defecto de infraestructura preexistente que F1 destapó al intentar aplicar su migración.

## Contexto verificado (no supuesto)

| Evidencia | Resultado |
| --- | --- |
| URL de Alembic parseada dentro del contenedor | `host= '0305@postgres'`, contraseña truncada a 12 caracteres |
| Resolución DNS de `postgres` desde `user-service` | `172.18.0.15` — **el DNS no es el problema** |
| `alembic current` en `user-service` | `psycopg.OperationalError: Name or service not known` |
| Tablas en la base local (`psql`) | **0 filas** — ninguna migración aplicada |
| `alembic heads` en `user-service` | `001_identity_schema (head)` — la revisión existe, no está aplicada |
| `.env` en git | ignorado (`.gitignore:4`) — sin exposición de credenciales |

## Alcance y autorización

El arquitecto **autoriza expresamente** a tocar estos archivos, como excepción a la regla de no modificar servicios distintos del afectado, porque el defecto es de infraestructura compartida:

- `docker-compose.yml`
- `Servicios/user-service/src/settings.py`, `src/database.py`, `src/infrastructure/env.py`
- `Servicios/auth-service/src/settings.py`, `src/database.py`, `src/infrastructure/env.py`

**Fuera de alcance**: `Servicios/tenant-service/**`. Usa el conector de Cloud SQL y su ruta está verificada; no se toca ([ADR-005](../adr/005-dsn-y-conexion-a-base-de-datos.md)).

## Entregables

1. `docker-compose.yml`: `user-service` y `auth-service` reciben `DB_HOST`, `DB_PORT`, `DB_USER`, `DB_PASSWORD` y `DB_NAME` en lugar de un DSN interpolado.
2. `settings.py` de ambos servicios: se elimina el default `sqlite+aiosqlite:///:memory:` de `database_url` (pasa a `None`) y se exponen las partes `DB_*`.
3. `database.py` y `infrastructure/env.py` de ambos servicios: engine construido con `sqlalchemy.URL.create(...)`, con precedencia **Cloud SQL → `DATABASE_URL` explícita → partes**.
4. Migración de `user-service` aplicada y verificada.

## Criterios de aceptación

| # | Criterio | Cómo se verifica |
| --- | --- | --- |
| 1 | `user-service` conecta con la contraseña real (la que lleva `@`) | `docker compose run --rm user-service alembic current` responde **sin** error de conexión |
| 2 | La migración queda aplicada | `docker compose run --rm user-service alembic current` → `001_identity_schema (head)` |
| 3 | Las tablas existen en la base | `psql` lista `users`, `roles`, `permissions`, `role_permissions`, `user_roles` y `user_alembic_version` |
| 4 | `auth-service` también conecta | `docker compose run --rm auth-service alembic current` responde la head de su historial sin error de conexión |
| 5 | Ningún DSN interpolado en compose | `grep -c 'POSTGRES_PASSWORD}@' docker-compose.yml` → **0** |
| 6 | `tenant-service` intacto | `git diff --stat Servicios/tenant-service` → vacío |
| 7 | Los 3 servicios siguen verdes | `bash scripts/verificar.sh` → `Resultado: OK` |
| 8 | El criterio 5 de F1 queda cerrado | Se anota la evidencia en `docs/fases/fase-1.md` |

## Riesgos

| Riesgo | Mitigación |
| --- | --- |
| Quitar el default SQLite rompe algún test | Los tests sobrescriben `get_session`; si alguno falla, se fija en el test con `monkeypatch.setenv`, nunca en producción |
| Romper la ruta de Cloud SQL de `tenant-service` | Está fuera de alcance; el criterio 6 lo verifica con `git diff` vacío |
| La precedencia deja ganar a un valor inesperado | El orden es explícito y el criterio 1 lo prueba con la contraseña real, que es justo el caso que fallaba |
| Aplicar la migración sobre una base vacía deja el esquema huérfano de `tenants` | Orden de despliegue: `tenant-service` → `user-service` → `auth-service`. La FK `users.tenant_id → tenants.id` exige que `tenants` exista antes (ADR-002) |

## Fuera de alcance

- RLS y roles PostgreSQL (F3).
- Cerrar los puertos publicados del edge (F2).
- Unificar el estilo de `tenant-service` con las partes `DB_*` (F11).

## Cierre

`revisor-codigo` audita el diff. **F1 no se cierra antes que esta fase**, porque su criterio 5 depende de ella.
