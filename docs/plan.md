# Plan de desarrollo — AgenteDeVentas

> **Estado verificado el 2026-09-11** contra el código de `main`, no contra la documentación.
> Fuente de verdad del dominio: [`contexto.md`](../contexto.md) — con las correcciones pendientes de §7.

## 1. Estado actual (verificado en código)

| Servicio | Estado real | Evidencia |
| --- | --- | --- |
| `tenant-service` | **Implementado**: CRUD de tenants, capas `application`/`domain`/`infrastructure`, repositorio, tests | `Servicios/tenant-service/src/main.py`, `src/application/{001,002,003}` |
| `auth-service` | **Implementado**: register/login/refresh/logout + `/internal/authorize`; JWT mínimo (`sub`,`type`,`jti`,`iat`,`exp`); argon2; refresh hasheado | `Servicios/auth-service/src/main.py`, `src/security.py`, `src/models.py`, `src/test_auth.py` |
| `user-service` | **Solo esquema**: modelos + migración `001_identity_schema`; `main.py` es bootstrap | `Servicios/user-service/src/models.py`, `src/application/001_identity_schema.py` |
| `api-gateway` | **Solo bootstrap** (`/health`); sin dependencias de proxy | `Servicios/api-gateway/src/main.py`, `requirements.txt` |
| `agent-service`, `conversation-service`, `customer-service`, `product-service`, `order-service`, `knowledge-service`, `notification-service`, `integration-service` | **Solo bootstrap** (`/health`) | `Servicios/<servicio>/src/main.py` |
| `voice-service` | **Solo bootstrap**: Express + `/health`, sin WebSocket | `Servicios/voice-service/src/main.ts` |
| `docs/`, `FrontEnd/`, `Infraestructura/{docker,nginx,postgres,rabbitmq,reddis}` | **Vacíos** | — |
| Infraestructura | 13 servicios + `postgres:16` + `redis:7` + `rabbitmq:3-management`, con healthchecks | `docker-compose.yml` |

## 2. Decisiones tomadas

| ID | Decisión | ADR |
| --- | --- | --- |
| D1 | El edge es **`api-gateway` en FastAPI + `httpx`**. Nginx queda solo para TLS en despliegue. | [ADR-001](adr/001-edge-del-gateway.md) |
| D2 | **Se mantiene la FK `tenant_id → tenants.id`** entre servicios como excepción documentada. Prohibido: joins o lecturas de tablas ajenas. | [ADR-002](adr/002-fk-tenant-entre-servicios.md) |
| D3 | **Aislamiento en aplicación + tests de cruce obligatorios ahora**; RLS antes de producción. | [ADR-003](adr/003-estrategia-rls.md) |
| D4 | El **contrato de autorización interna** del edge (`GET /internal/authorization`) se congela antes de implementar F1. | [ADR-004](adr/004-contrato-autorizacion-interna.md) |
| D5 | **Prohibido construir cadenas de conexión por interpolación de credenciales.** Las partes `DB_*` viajan por separado y la URL se crea con `sqlalchemy.URL.create()`. | [ADR-005](adr/005-dsn-y-conexion-a-base-de-datos.md) |

## 3. Brechas y riesgos (priorizados)

| # | Prioridad | Brecha | Impacto |
| --- | --- | --- | --- |
| 1 | **Bloqueante** | `api-gateway` sin routing ni propagación de `X-Tenant-Id` | Nada es consumible de extremo a extremo; no existe contrato de edge |
| 2 | **Bloqueante** | `user-service` sin API: `GET /internal/authorization` no existe | El flujo de autorización de `contexto.md` no puede funcionar |
| 3 | **Bloqueante (prod)** | Los 13 servicios publican puertos al host (8000–8012) | Cualquiera puede saltarse el gateway e inyectar headers falsos |
| 4 | **Alto** | `tenant-service` posee 14 tablas de 7 dominios | Viola propiedad de datos; bloquea a los demás servicios |
| 5 | **Alto** | `contexto.md` desactualizado en 3 afirmaciones | Se planifica sobre datos falsos |
| 6 | **Alto** | Sin RLS ni tests de cruce entre tenants | Una query sin filtro filtra datos de otro negocio |
| 7 | **Alto** | Sin CI ni comando único de verificación | Las fases no se pueden validar por terceros |
| 8 | **Medio** | Redis y RabbitMQ levantados sin ningún servicio conectado | Coste sin valor; sin eventos ni caché de autorización |
| 9 | **Medio** | `integrations.credentials` en JSONB plano; sin roles PostgreSQL separados | Riesgo de seguridad y operación |
| 10 | **Medio** | `knowledge_chunks` sin FK compuesta; dimensión de embeddings sin definir | Bloquea RAG |
| 11 | **Bajo** | Sin observabilidad estructurada, backups ni FrontEnd | — |

## 4. Plan por fases

| Fase | Objetivo | Servicios | Depende de | Detalle |
| --- | --- | --- | --- | --- |
| **F0** | Verdad del repo y baseline verificable | `docs/`, `scripts/`, `contexto.md` | — | [fase-0](fases/fase-0.md) |
| **F0.1** | DSN y conectividad local a PostgreSQL | `docker-compose.yml`, user-service, auth-service | F0 | [fase-0.1](fases/fase-0.1.md) |
| **F1** | Identidad de negocio: API de usuarios y roles + `/internal/authorization` | `user-service` | tenant, auth | [fase-1](fases/fase-1.md) |
| **F2** | Edge: routing, autorización y cierre de puertos | `api-gateway`, compose | F1 | [fase-2](fases/fase-2.md) |
| **F3** | Aislamiento verificable: tests de cruce y roles PostgreSQL | todos | F1, F2 | [fase-3](fases/fase-3.md) |
| **F4** | Redistribución del esquema por dueño de datos | 7 servicios | F3 | [fase-4](fases/fase-4.md) |
| **F5** | Catálogo y clientes | product, customer | F4 | Horizonte |
| **F6** | Ventas: pedidos con snapshot de precio | order | F5 | Horizonte |
| **F7** | Agente y conversaciones multicanal | agent, conversation | F4 | Horizonte |
| **F8** | Voz: WebSocket, STT → agente → TTS | voice | F7 | Horizonte |
| **F9** | Conocimiento y RAG (pgvector) | knowledge | F4 | Horizonte |
| **F10** | Notificaciones e integraciones (RabbitMQ, Secret Manager) | notification, integration | F2, F4 | Horizonte |
| **F11** | Observabilidad, CI/CD y despliegue | infra | F2 | Horizonte |
| **F12** | FrontEnd multi-tenant | `FrontEnd/` | F2, F5, F7 | Horizonte |

**Camino crítico hasta algo demostrable:** F0 → F0.1 → F1 → F2 → F3 → F4 → F5 → F6 → F7 → F8.

**Estado de ejecución (2026-09-11):**

- **F0**: implementada. Los dos pendientes mecánicos de `contexto.md` **ya están aplicados**. Solo falta el veredicto de `revisor-codigo`.
- **F0.1**: **activa**. Desbloquea el criterio 5 de F1 (migración aplicada). Decisión en [ADR-005](adr/005-dsn-y-conexion-a-base-de-datos.md).
- **F1**: implementada y verificada con 14 tests. **Criterio 5 no cumplido** por el defecto de DSN que resuelve F0.1.
- **Excepción registrada (no silenciosa)**: F1 se abrió antes de cerrar F0 por decisión del propietario. **Condición de cierre**: la revisión de `revisor-codigo` cubre F0, F0.1 y F1 juntos, y las fases previas deben cerrarse antes de abrir F2.

Las fases F5–F12 **no se detallan todavía a propósito**: F4 cambia la propiedad del esquema y redefiniría su contenido. Se detallan al cerrar F4.

## 5. Reglas que ninguna fase puede romper

- Un servicio no lee ni escribe tablas de otro. Cada tabla tiene un único dueño.
- Los servicios de negocio no se llaman entre sí; la orquestación vive solo en `api-gateway`.
- Toda tabla de negocio lleva `tenant_id`, índices y constraints que impidan mezclar tenants.
- Orden de despliegue de migraciones: `tenant-service` → `user-service` → `auth-service`.
- Nunca credenciales reales en Git, README, documentación ni `.env.example`.
- La deuda técnica se documenta y prioriza; nunca se resuelve en silencio.
- **Propiedad de los documentos**: `contexto.md` contiene **hechos** verificables del estado real del repo. `docs/plan.md`, `docs/fases/**` y `docs/adr/**` contienen **decisiones**. Cualquier agente puede corregir un hecho falso con evidencia; cambiar una **regla** de `contexto.md` (aislamiento, propiedad de datos, orden de migraciones) o una decisión de diseño es exclusivo del arquitecto.

## 6. Verificación

Cada fase cierra con criterios comprobables por comando, test o query. Los comandos base son:

```bash
docker compose config
docker compose run --rm <servicio> pytest
docker compose run --rm <servicio> alembic upgrade head
docker compose run --rm <servicio> alembic current
```

Ninguna fase se cierra sin pasar por el agente `revisor-codigo`.

## 7. Correcciones pendientes en `contexto.md`

Tres afirmaciones no coinciden con el código. **Pendiente de aplicar en F0**, porque el agente arquitecto solo escribe en `docs/`.

| Sección | Dice (incorrecto) | Realidad verificada | Corrección propuesta |
| --- | --- | --- | --- |
| `## Servicios` | `auth-service`: «Actualmente solo bootstrap y `/health`» | Implementado: register, login, refresh, logout, `/internal/authorize` | Describir los 5 endpoints y sus tablas `auth_users` y `refresh_tokens` |
| `## Pendientes` / `## Deuda técnica de esquema` | `003_drop_users_table` como milestone futuro | `Servicios/tenant-service/src/application/003_drop_users_table.py` ya existe y `models.py` ya no define `UserModel` | Mover a «Migraciones» y marcar el estado de aplicación remota como **por confirmar** |
| `## Flujo de autenticación y autorización (en el edge)` | «solo el gateway está expuesto; los servicios viven en la red interna» | `docker-compose.yml` publica 8000–8012 | Aclarar que hoy todos los puertos están publicados y que el cierre es parte de F2 |

## 8. Deuda técnica aceptada (no bloquea el camino crítico)

- `integrations.credentials` en JSONB plano → se resuelve en F10 con Secret Manager.
- `knowledge_chunks` sin FK compuesta y sin dimensión de embeddings → se resuelve en F9.
- Redis y RabbitMQ sin uso → se resuelven en F10 (eventos) y F3 (caché de autorización en el edge).
- Sin FrontEnd ni observabilidad → F12 y F11.
- `PytestDeprecationWarning: asyncio_default_fixture_loop_scope is unset` en `tenant-service` y `auth-service` → cambiará el comportamiento por defecto en versiones futuras de `pytest-asyncio`; se fija el scope explícitamente al tocar cada servicio.
