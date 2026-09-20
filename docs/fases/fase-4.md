# Fase 4 — Redistribución del esquema por dueño de datos

- **Estado**: pendiente
- **Depende de**: F3
- **Bloquea a**: F5, F6, F7, F9, F10 (todos necesitan su propio esquema)

## Objetivo

Que cada tabla tenga **un único servicio dueño**. Hoy `Servicios/tenant-service/src/models.py` define `tenants` más **14 tablas de 7 dominios distintos**, creadas por `Servicios/tenant-service/src/application/002_saas_schema.py`. Mientras eso siga así, cualquier servicio que necesite `products` u `orders` tendría que leer tablas ajenas, lo que rompe la regla base del proyecto.

> `users` ya salió de `tenant-service` con `003_drop_users_table.py`, y `auth-service` ya tiene las suyas. El trabajo pendiente son las 14 restantes.

## Alcance

7 servicios receptores (`agent`, `conversation`, `customer`, `product`, `order`, `knowledge`, `integration`), `tenant-service` como emisor, y `docker-compose.yml` para las nuevas URL de base de datos.

## Destino de cada tabla

| Servicio dueño | Tablas que recibe | FK internas que conserva |
| --- | --- | --- |
| `agent-service` | `agents`, `agent_tools` | `agent_tools → agents` |
| `customer-service` | `customers` | — |
| `product-service` | `products`, `product_variants` | `product_variants → products` |
| `conversation-service` | `conversations`, `messages`, `calls` | `messages → conversations` |
| `order-service` | `orders`, `order_items` | `order_items → orders` |
| `knowledge-service` | `knowledge_bases`, `knowledge_documents`, `knowledge_chunks` | `knowledge_documents → knowledge_bases`, `knowledge_chunks → knowledge_documents` |
| `integration-service` | `integrations` | — |
| `tenant-service` | **solo `tenants`** | — |

Todas conservan `tenant_id → tenants.id` ([ADR-002](../adr/002-fk-tenant-entre-servicios.md)) y sus índices y constraints de aislamiento.

## Decisiones que hay que cerrar al arrancar la fase

1. **ADR-006 — referencias cruzadas entre dominios.** Al repartir las tablas desaparecen las claves foráneas compuestas que hoy unen dominios distintos dentro de `002_saas_schema`. Las afectadas son 8:
   - `conversations → customers`, `conversations → agents`
   - `calls → conversations`, `calls → customers`, `calls → agents`
   - `orders → customers`, `orders → conversations`
   - `order_items → products`

   Según ADR-002 se sustituyen por **validación en el caso de uso, orquestada desde el edge**. Eso obliga a precisar cómo se crea una orden o una conversación: qué llama el gateway primero, qué se valida y qué se pasa al servicio dueño (incluido el snapshot `product_name`/`unit_price` de `order_items`). **Sin este ADR, F6 y F7 no se pueden implementar.**

2. **Estrategia de migración de datos.** No hay evidencia de datos de negocio reales en la instancia remota — es **supuesto «por confirmar»**. Si se confirma que está vacía, basta un reparto tipo *big-bang* en una ventana local. Si hay datos, se migra tabla por tabla con copia, verificación de conteos y `switch`.

3. **`knowledge_chunks`.** `contexto.md` ya anota que le falta la FK compuesta `(tenant_id, document_id)` porque `knowledge_documents` no tiene una clave única compatible. Se resuelve al crear la migración de `knowledge-service`, no antes.

## Entregables

1. ADR-006 (referencias cruzadas) y respuesta escrita a las decisiones 2 y 3.
2. Por cada servicio receptor: `alembic.ini`, `src/settings.py`, `src/database.py`, `src/infrastructure/env.py`, `src/models.py` con **solo** sus tablas, y su migración inicial.
3. `tenant-service`: `models.py` y esquema reducidos a `tenants`; migración nueva que hace `drop` de las 14 tablas con `downgrade` real.
4. Tabla de versión de Alembic propia por servicio (patrón ya usado: `tenant_`, `user_`, `auth_alembic_version`).
5. `docker-compose.yml` con la `DATABASE_URL`/`ALEMBIC_DATABASE_URL` de los 7 servicios.
6. Documentar el nuevo orden de despliegue.

## Criterios de aceptación

| # | Criterio | Cómo se verifica |
| --- | --- | --- |
| 1 | `tenant-service` solo posee `tenants` | Su `models.py` define una única clase de tabla; su migración head hace `drop` de las 14 tablas |
| 2 | Cada servicio tiene su propio historial | `docker compose run --rm <servicio> alembic current` responde una head propia en los 7 servicios |
| 3 | Ninguna tabla se queda huérfana ni duplicada | Inventario de tablas de la base de datos == unión de las tablas declaradas por los 8 servicios, sin repetidos |
| 4 | Los constraints de aislamiento viajan con la tabla | `UNIQUE (tenant_id, id)`, índices por `tenant_id` y FK a `tenants.id` presentes en el nuevo `models.py` de cada servicio |
| 5 | Las 8 FK cruzadas ya no existen | Inspección del esquema: ninguna FK une tablas de servicios distintos salvo `tenant_id → tenants.id` |
| 6 | El `downgrade` funciona | `alembic downgrade -1` y `alembic upgrade head` en `tenant-service` sin error |
| 7 | Los tests siguen en verde | `bash scripts/verificar.sh` (de F0) termina con código 0 |
| 8 | Nada se rompió en silencio | El revisor confirma que no hay `TODO` ni tablas dejadas «por si acaso» |

## Riesgos

| Riesgo | Mitigación |
| --- | --- |
| **Pérdida de datos** al hacer `drop` de 14 tablas | Confirmar primero si la instancia remota tiene datos; respaldo (`pg_dump`) antes de cualquier migración; `downgrade` real |
| Las FK cruzadas daban integridad que ahora asume la aplicación | ADR-006 define el orden de validación en el edge y los tests de F3 cubren el aislamiento; añadir tests de referencia inexistente |
| Romper `docker-compose.yml` deja el entorno inservible | `docker compose config` como primer criterio de verificación en cada paso |
| Fase demasiado grande de una sola vez | Se ejecuta **servicio por servicio**, cada uno con su criterio 2 y 4 verificados antes de pasar al siguiente |
| Copiar y pegar `models.py` entre servicios reintroduce lógica compartida | Cada servicio define sus tablas y sus constraints; prohibido crear una librería de modelos común |

## Fuera de alcance

- Implementar la API de esos servicios (F5–F10).
- Activar RLS.
- Cifrar `integrations.credentials` (F10) — la tabla se mueve tal cual, con su deuda documentada.

## Cierre

Es la fase de mayor riesgo del plan. `revisor-codigo` audita servicio por servicio; el arquitecto no abre F5 hasta que los 8 criterios estén verificados con evidencia.
