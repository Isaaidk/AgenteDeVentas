# ADR-004 — Contrato de autorización interna entre el edge y `user-service`

- **Estado**: aceptado
- **Fecha**: 2026-09-11
- **Decide**: arquitectura
- **Fase**: F1 (lo implementa `user-service`) / F2 (lo consume `api-gateway`)

## Contexto

`contexto.md` fija el flujo del edge: el gateway valida el token contra `auth-service` y después «resuelve tenant y roles contra `user-service` (`GET /internal/authorization`)».

Ese endpoint **no existe**: `Servicios/user-service/src/main.py` es un bootstrap de 11 líneas con solo `/health`. `auth-service` ya devuelve `X-User-Id` desde `GET /internal/authorize` (`Servicios/auth-service/src/main.py`), pero nada traduce ese `auth_user_id` a un tenant, unos roles y unos permisos.

El contrato lo consumen dos servicios distintos y define el **modelo de confianza** del sistema, así que debe congelarse antes de escribir código, no descubrirse durante la implementación.

## Decisión

**Endpoint**: `GET /internal/authorization`, implementado en `user-service`.

**Entrada**: header `X-Auth-User-Id: <uuid>` — el `sub` del JWT que `auth-service` ya devuelve en `X-User-Id`.

**Respuestas**:

| Código | Cuándo | Cuerpo |
| --- | --- | --- |
| `200` | El `auth_user_id` tiene usuario de negocio con `status = active` | Ver JSON abajo |
| `403` | Existe el usuario pero `status != active` | `{"detail": "user is not active"}` |
| `404` | No existe usuario de negocio para ese `auth_user_id` | `{"detail": "no business user"}` |
| `422` | Falta el header o no es un UUID válido | Error estándar de FastAPI |

```json
{
  "user_id": "3f1c...",
  "tenant_id": "9ab2...",
  "roles": ["admin", "manager"],
  "permissions": ["orders:write", "products:read"]
}
```

**Reglas del contrato**

1. `roles` y `permissions` son listas de **cadenas**, ordenadas alfabéticamente y sin duplicados. Nunca ids.
2. El endpoint es autoridad **solo** sobre el vínculo `auth_user_id → (tenant, roles, permissions)`. No valida tokens ni consulta otros servicios.
3. **No devuelve datos personales**: ni nombre, ni email, ni estado del tenant. Solo lo que el edge necesita inyectar.
4. El gateway traduce `404` y `403` a **403** para el cliente, sin revelar cuál de los dos fue.
5. El gateway une las listas con comas en `X-Roles` y `X-Permissions`, y pone `X-Tenant-Id` con el UUID.
6. F1 **no define el catálogo de permisos de negocio**: `permissions` puede venir vacía. El catálogo canónico se decide cuando existan recursos que proteger (F5 en adelante). Inventarlo ahora sería fijar una taxonomía sin consumidores.

## Alternativas consideradas

| Alternativa | Por qué se descarta |
| --- | --- |
| Buscar por `tenant_id` en lugar de `auth_user_id` | El edge solo conoce el `sub` del token, no el tenant. Sería el edge quien tendría que adivinarlo |
| Devolver `200` con `"active": false` y que el gateway decida | Reparte la semántica de «usuario inactivo» entre dos servicios. El dueño del dato debe tomar esa decisión |
| Incluir tenant y roles **dentro del JWT** | Contradice `contexto.md`: el JWT del proyecto es mínimo (`sub`, `type`, `jti`, `iat`, `exp`) y los roles se resuelven frescos para que un cambio de rol no espere al refresh del token |
| Validar el token también en este endpoint | Duplicaría la lógica de `auth-service` y crearía dos fuentes de verdad sobre la identidad |
| Un endpoint en `auth-service` que devuelva todo | Obligaría a `auth-service` a conocer roles y tenants, violando la regla de que solo hace autenticación y no guarda roles ni tenants |

## Consecuencias

**Positivas**

- Contrato mínimo, sin datos personales, consumible por el gateway con `httpx`.
- Los códigos de estado concentran la decisión en el servicio dueño del dato.
- `auth_user_id` es clave natural de caché, así que F3 lo puede cachear en Redis **sin cambiar el contrato**.
- Cierra el hueco que hoy hace imposible el flujo de autorización descrito en `contexto.md`.

**Negativas y costes**

- Una llamada de red por request desde el gateway mientras no exista caché; se mitiga en F3.
- Acopla el gateway a esta forma: cualquier cambio es un cambio coordinado entre dos servicios.
- Mientras F2 no cierre los puertos publicados, el endpoint es alcanzable desde el host sobre el puerto 8003. **Riesgo aceptado y acotado a F1** (entorno local, sin datos reales), documentado en `docs/fases/fase-1.md`.

**Qué hacer si falla**

- Si la latencia por request resulta inaceptable, se activa la caché de F3 con TTL corto e invalidación al escribir roles. El contrato no cambia.
- Si el edge necesita más contexto (por ejemplo, estado o plan del tenant), se añade un campo **opcional** al mismo JSON antes que crear un endpoint nuevo.
- Si se necesita revocar el acceso de un usuario de inmediato, se cambia su `status` a `inactive` (criterio `403`) y se invalida la caché; no se espera a que expire el JWT.
