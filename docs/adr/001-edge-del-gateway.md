# ADR-001 — El edge del sistema es `api-gateway` en FastAPI

- **Estado**: aceptado
- **Fecha**: 2026-09-11
- **Decide**: arquitectura
- **Fase**: F2

## Contexto

`Servicios/api-gateway/src/main.py` hoy solo expone `/health`, y `Servicios/api-gateway/requirements.txt` solo declara `fastapi` y `uvicorn`: no hay capacidad de proxy.

Sin embargo, el proyecto ya asume un edge concreto:

- `Servicios/auth-service/src/main.py` expone `GET /internal/authorize` con este docstring: «Pensado para el `auth_request` de Nginx: responde 200 e inyecta `X-User-Id` cuando el token es valido».
- `contexto.md` describe el flujo: el gateway valida el token contra `auth-service`, resuelve tenant y roles contra `user-service`, e inyecta `X-Tenant-Id`, `X-Roles` y `X-Permissions` antes de hacer proxy.
- La regla del proyecto dice que «la orquestación vive solo en `api-gateway`».
- `Infraestructura/nginx/` está vacío.

Es decir: el diseño documentado apunta a Nginx como edge, pero la regla de orquestación y el estado real del repo apuntan a un gateway en Python. Hay que decidir quién hace de edge antes de escribir cualquier ruta.

## Decisión

El **`api-gateway` en FastAPI** es el único edge y el único punto de orquestación. Concretamente:

1. Valida el token llamando a `GET /internal/authorize` de `auth-service`.
2. Resuelve tenant, roles y permisos llamando a `GET /internal/authorization` de `user-service` (ver [fase-1](../fases/fase-1.md)).
3. Inyecta `X-Tenant-Id`, `X-Roles` y `X-Permissions` y hace proxy con `httpx` al servicio de negocio.
4. Aplica CORS (`CORSMiddleware`), versionado `/api/v1`, rate limiting y respuestas homogéneas de error (401, 403, 503, 504).
5. Es el **único** servicio con puertos publicados al host.

Nginx queda reservado, si hace falta, para terminación TLS delante del gateway en despliegue; nunca para enrutar a servicios de negocio.

## Alternativas consideradas

| Alternativa | Por qué se descarta |
| --- | --- |
| **Nginx con `auth_request`** como edge principal | Duplica el enrutado en dos capas (configuración Nginx + gateway Python), no es testeable con `pytest` y choca con la regla de orquestación única. Requiere además un mecanismo aparte para inyectar roles y permisos resueltos. |
| **Traefik o Kong** | Potencia (service discovery, plugins) que el proyecto no necesita hoy; añade una pieza con lenguaje y modelo de configuración propios. |
| **Gateway en Node/TypeScript** | Duplicaría el stack Python del resto de servicios de negocio sin aportar nada; `voice-service` ya justifica sobradamente ser la excepción. |

## Consecuencias

**Positivas**

- Una sola pieza de orquestación, coherente con la regla del proyecto y testeable con la misma herramienta que el resto (pytest + httpx).
- `auth-service` no cambia: su `/internal/authorize` se consume igual desde Python.
- El contrato de headers queda explícito y verificable en un único lugar.

**Negativas y costes**

- Hay que implementar rate limiting y CORS en Python (`slowapi` + `CORSMiddleware`) en lugar de heredarlos de Nginx.
- El gateway se convierte en punto único de fallo: requiere healthcheck propio y timeouts explícitos hacia `auth-service` y `user-service`.
- Añade una llamada de red más por request (autorización) mientras no exista caché; se mitiga en F3 con Redis.

**Qué hacer si falla**

Si el gateway se vuelve cuello de botella medible, se escala horizontalmente (es stateless) y solo entonces se evalúa poner Nginx delante para TLS y limitación de tasa en la capa de red. No se traslada el enrutado a Nginx.
