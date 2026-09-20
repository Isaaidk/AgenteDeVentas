# ADR-002 — `tenant_id` mantiene FK a `tenants.id` entre servicios

- **Estado**: aceptado
- **Fecha**: 2026-09-11
- **Decide**: arquitectura
- **Fase**: F4

## Contexto

La redistribución del esquema (F4) mueve 14 tablas hoy alojadas en `Servicios/tenant-service/src/models.py` hacia sus servicios dueños. Todas ellas llevan `tenant_id` y hoy referencian `tenants.id` con `ON DELETE RESTRICT`.

Además, esa FK **ya cruza servicios** en el código actual: `Servicios/user-service/src/application/001_identity_schema.py` declara `sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"], name="fk_users_tenant", ondelete="RESTRICT")`, siendo `tenants` propiedad de `tenant-service`.

`contexto.md` ya reconoce esta situación y la llama «dependencia de orden de despliegue (no de runtime)», fijando el orden `tenant-service` → `user-service` → `auth-service`.

La pregunta es si, al repartir las tablas, esa FK se mantiene o se sustituye por una validación en el edge.

## Decisión

**Se mantiene la FK `tenant_id → tenants.id`** en las tablas de negocio de todos los servicios, con dos condiciones explícitas:

1. La FK es una **garantía de integridad**, no un permiso de lectura. Sigue prohibido por completo hacer `JOIN` contra `tenants` o consultar tablas de otro servicio.
2. Es la **única** referencia cruzada permitida entre servicios. Cualquier otra (por ejemplo `orders.product_id → products.id`) se sustituye por validación en el caso de uso, contra el servicio dueño, orquestada desde el edge.

Consecuencia operativa: `tenant-service` debe migrarse antes que cualquier servicio cuyas tablas referencien `tenants`.

## Alternativas consideradas

| Alternativa | Por qué se descarta |
| --- | --- |
| **Eliminar la FK** y validar el `tenant_id` solo en el edge | Pierdes integridad referencial en la base de datos; permite tenants huérfanos si algo falla en el edge; obliga a inventar un proceso de limpieza. Además contradiría el código ya escrito en `user-service`. |
| **Mantener la FK solo donde ya existe** (inconsistencia) | Genera dos criterios distintos para el mismo problema, imposibles de auditar y una fuente permanente de discusiones en cada migración nueva. |
| **Base de datos por tenant** (`tenant_id` implícito) | Multiplica migraciones y conexiones por cliente; incompatible con el `docker compose` único y con Cloud SQL tal como está configurado. |

## Consecuencias

**Positivas**

- Integridad referencial real: no puede existir un dato de negocio apuntando a un tenant inexistente.
- Coherente con el esquema ya implementado, sin migración de emergencia.
- El orden de despliegue ya está fijado en `contexto.md`, así que no añade una regla nueva.

**Negativas y costes**

- Acoplamiento de **despliegue**: `tenant-service` es requisito previo para migrar el resto. Aceptado y documentado.
- Cada servicio de negocio hereda una dependencia de esquema sobre `tenants`. Si algún día `tenants` se parte, habrá que revisar todas las FK.
- Riesgo de que la excepción se use como pretexto para leer `tenants`. Por eso la condición 1 se repite en `copilot-instructions.md` y en el checklist del revisor.

**Qué hacer si falla**

Si el acoplamiento de despliegue se vuelve insostenible (por ejemplo, muchos servicios y releases independientes), se migra a la alternativa 1: `drop constraint` en cada servicio, validación del tenant en el edge y un job de reconciliación de huérfanos. Es un cambio de esquema acotado y reversible, servicio por servicio.
