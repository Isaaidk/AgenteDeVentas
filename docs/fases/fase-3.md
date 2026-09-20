# Fase 3 — Aislamiento verificable: tests de cruce y roles PostgreSQL

- **Estado**: pendiente
- **Depende de**: F1, F2
- **Bloquea a**: F4 (no se reparte el esquema sin una red de seguridad)

## Objetivo

Que el aislamiento multi-tenant **se pueda demostrar**, no solo afirmar: cada recurso servido por API tiene un test que intenta acceder a datos de otro tenant y falla, y la base de datos deja de usar un único superusuario para todo.

Aplica [ADR-003](../adr/003-estrategia-rls.md): aislamiento en la capa de aplicación ahora, RLS antes de producción.

## Alcance

Todos los servicios con tablas de negocio y la configuración de PostgreSQL. No se añaden funcionalidades nuevas.

## Entregables

1. **Test de cruce por recurso servido**: crear un recurso en el tenant A, autenticarse como tenant B, intentar leerlo, modificarlo y borrarlo → **404** en los tres casos (no `403`, para no revelar existencia).
2. **Helper de tests compartido por servicio** (no entre servicios) que crea dos tenants con datos propios.
3. `tenant_id` obtenido **siempre** desde una dependencia de FastAPI que lo toma del header del edge; prohibido leerlo del body.
4. **Tres roles PostgreSQL** con permisos separados:
   - runtime: `SELECT/INSERT/UPDATE/DELETE` sobre las tablas del servicio, sin DDL.
   - migraciones: dueño del esquema, solo usado por Alembic.
   - lectura: solo `SELECT`, para consultas operativas.
5. **Caché de autorización en Redis**: `auth_user_id → (tenant_id, roles, permissions)` con TTL corto e invalidación al cambiar roles. Redis ya está levantado en `docker-compose.yml` y hoy no lo usa ningún servicio.

## Tareas

1. Auditoría de consultas: eliminar cualquier `SELECT` sin filtro de tenant y cualquier acceso que no pase por el repositorio.
2. Escribir el test de cruce para cada recurso existente hoy (`tenants`, `users`, `roles`).
3. Definir los 3 roles y sus `GRANT` en la infraestructura de PostgreSQL, y usar cada uno en su contexto (`DATABASE_URL` de runtime vs `ALEMBIC_DATABASE_URL`).
4. Implementar la caché de autorización en el gateway con invalidación explícita.
5. Documentar el TTL y el comportamiento ante caída de Redis (degradar a consulta directa, nunca abrir acceso).

## Criterios de aceptación

| # | Criterio | Cómo se verifica |
| --- | --- | --- |
| 1 | Cada recurso servido tiene test de cruce | Existe un test por recurso; el conteo de tests de cruce ≥ número de recursos con API |
| 2 | El test de cruce falla si se rompe el aislamiento | Comentar temporalmente el filtro por `tenant_id` hace fallar el test (prueba de mutación manual) |
| 3 | `tenant_id` nunca viene del body | Revisión de `revisor-codigo`: `grep` de `payload.tenant_id` sin resultados en `src/` |
| 4 | El runtime no puede hacer DDL | Conectado como rol runtime, un `CREATE TABLE` falla con error de permisos |
| 5 | La lectura no puede escribir | Conectado como rol de lectura, un `INSERT` falla con error de permisos |
| 6 | Redis reduce la latencia del edge | `GET /api/v1/tenants` a través del gateway no llama a `user-service` en dos peticiones consecutivas (verificado en logs) |
| 7 | Si Redis cae, no se abre el acceso | Con Redis detenido, las rutas protegidas siguen respondiendo correctamente (degradación) o fallan cerrado, nunca abren |

## Riesgos

| Riesgo | Mitigación |
| --- | --- |
| La caché de autorización introduce ventana de privilegios obsoletos | TTL corto (decenas de segundos) e invalidación en la escritura de roles |
| Cambiar roles rompe migraciones o arranque | Probar `alembic upgrade head` con el rol de migraciones y el arranque con el de runtime |
| La prueba de mutación del criterio 2 es manual y se olvida | Incluirla en el checklist de cierre y repetirla una vez por recurso nuevo |
| Un helper de tests se copia a otro servicio | Permitido copiar; prohibido crear una librería compartida (regla de no compartir dominio) |

## Fuera de alcance

- Activar RLS (ADR-003: se hace antes de producción, con ADR propio).
- Eventos por RabbitMQ (F10).
- Cambiar el esquema o mover tablas (F4).

## Cierre

`revisor-codigo` audita evidencias, no afirmaciones: debe ver la ejecución real de los tests de cruce y de la prueba de mutación.
