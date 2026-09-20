# Fase 2 — Edge: routing, autorización y cierre de puertos

- **Estado**: pendiente
- **Depende de**: F1 (`GET /internal/authorization`), `auth-service` ya implementado
- **Bloquea a**: F3 (y a cualquier consumo real del sistema)

## Objetivo

Convertir `api-gateway` en el único punto de entrada: enrutar a los servicios de negocio, validar el token, resolver tenant/roles/permisos, inyectar los headers de contexto y **dejar de exponer los servicios de negocio al host**.

Hoy `Servicios/api-gateway/src/main.py` solo tiene `/health` y `Servicios/api-gateway/requirements.txt` solo declara `fastapi` y `uvicorn`. Además, `docker-compose.yml` publica los puertos 8000–8012, así que cualquiera puede llamar directamente a un servicio de negocio e inyectar `X-Tenant-Id` falsos. Ver [ADR-001](../adr/001-edge-del-gateway.md).

## Alcance

`api-gateway` y `docker-compose.yml`. No se modifica la lógica de los servicios de negocio.

## Entregables

1. `httpx` añadido a `Servicios/api-gateway/requirements.txt`.
2. Middleware/dependencias del gateway:
   - Validación del token contra `GET /internal/authorize` de `auth-service`.
   - Resolución de contexto contra `GET /internal/authorization` de `user-service`.
   - Inyección de `X-Tenant-Id`, `X-Roles` y `X-Permissions`.
   - `CORSMiddleware`, versionado `/api/v1` y rate limiting (`slowapi`).
3. Enrutado por dominio, empezando por el único servicio con API pública hoy: `/api/v1/tenants` → `tenant-service`. El resto de reglas se añaden cuando cada servicio las tenga.
4. Manejo homogéneo de errores: `401` sin token o token inválido, `403` sin usuario de negocio asociado, `503` si `user-service` cae, `504` por timeout.
5. Timeouts y healthcheck del gateway.
6. `docker-compose.yml` sin `ports` en los servicios de negocio.

## Tareas

1. Cliente `httpx` con timeouts explícitos y sin reintentos infinitos.
2. Dependencia `tenant_context` que devuelve el contexto resuelto o lanza la excepción correspondiente.
3. Proxy de `/api/v1/<dominio>/*` preservando método, query y cuerpo, y reescribiendo solo los headers de contexto.
4. Quitar `ports` de los 12 servicios de negocio (mantener los de `postgres`, `redis`, `rabbitmq` para desarrollo, y el del gateway).
5. Documentar el contrato de headers en el propio gateway.
6. Tests del gateway: 401, 403, 503, propagación de tenant y rutas no permitidas.

## Criterios de aceptación

| # | Criterio | Cómo se verifica |
| --- | --- | --- |
| 1 | El gateway enruta correctamente | `GET /api/v1/tenants` contra el gateway devuelve lo mismo que devolvía `tenant-service` directo |
| 2 | Sin token no se pasa | Petición sin `Authorization` → **401** |
| 3 | Token inválido no se pasa | Token caducado o con `type` distinto de `access` → **401** |
| 4 | Usuario sin negocio asociado | Token válido sin fila en `user-service` → **403** |
| 5 | Aislamiento de fallos | Con `user-service` detenido: rutas protegidas → **503**, y `GET /health` del gateway → **200** |
| 6 | Ningún puerto de negocio publicado | `docker compose config` no muestra `ports` para los 12 servicios de negocio |
| 7 | El contexto llega al servicio | `tenant-service` recibe `X-Tenant-Id` y no lo lee del cuerpo de la petición |
| 8 | El gateway no orquesta lógica de dominio | No hay reglas de negocio en el gateway: solo autenticación, contexto y proxy |

## Riesgos

| Riesgo | Mitigación |
| --- | --- |
| Cerrar puertos rompe la validación manual del equipo | Documentar el comando de health vía `docker compose exec -T` (ya usado en `contexto.md`) y el acceso a través del gateway |
| Una llamada extra por request degrada la latencia | Medir en F11; en F3 se añade caché de autorización con Redis |
| `503` filtrado como `500` enmascara el fallo | Test explícito del criterio 5 |
| El gateway se convierte en cuello de botella | Es stateless: escalado horizontal cuando se mida; ver «Qué hacer si falla» de ADR-001 |
| Confusión entre `X-User-Id` (auth) y `X-Tenant-Id` (contexto) | Documentar ambos en el gateway y no reenviar `X-User-Id` a los servicios de negocio salvo que se necesite |

## Fuera de alcance

- Implementar APIs en los servicios que hoy son bootstrap.
- TLS, dominios y despliegue (F11).
- Caché de autorización (F3).

## Cierre

`revisor-codigo` audita el diff de `api-gateway` y `docker-compose.yml`. Especial atención al criterio 6: es el cierre del agujero de seguridad descrito en el plan §3.
