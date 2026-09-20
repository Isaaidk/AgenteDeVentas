# ADR-003 — Aislamiento multi-tenant en aplicación ahora, RLS antes de producción

- **Estado**: aceptado
- **Fecha**: 2026-09-11
- **Decide**: arquitectura
- **Fase**: F3

## Contexto

`contexto.md` lista como pendiente «Agregar RLS y pruebas que intenten cruces entre tenants». Hoy:

- No hay RLS ni contexto de tenant a nivel de sesión PostgreSQL.
- El aislamiento depende por completo de que cada consulta incluya el filtro por `tenant_id`.
- Las capas ya existen (`application`/`domain`/`infrastructure`), pero solo `tenant-service` tiene repositorio implementado.
- El edge (F2) garantizará `X-Tenant-Id`, pero un servicio mal escrito puede ignorarlo.

RLS con `SET LOCAL app.tenant_id` exige abrir una transacción explícita por request y fijar la variable antes de cada consulta; eso condiciona la gestión de sesiones y el pooling, y complica los tests aislados con SQLite (que ya se usan en `tenant-service` y `auth-service`).

## Decisión

**Fase F3 (ahora): aislamiento en la capa de aplicación, verificado con tests que intentan el cruce entre tenants.**

- Todo repositorio recibe el `tenant_id` y **toda** consulta lo filtra de forma no opcional.
- El `tenant_id` nunca proviene del cuerpo de la petición: viene del header inyectado por el edge y se resuelve en una dependencia de FastAPI.
- Cada servicio con tablas de negocio incluye al menos un test que intenta leer y modificar un recurso de otro tenant y espera 404 (no 403, para no filtrar existencia).

**Antes de producción: RLS activado como segunda barrera**, definitiva en un ADR propio cuando se aborde, con `SET LOCAL app.tenant_id` por transacción y una prueba equivalente a los tests de cruce.

## Alternativas consideradas

| Alternativa | Por qué no ahora |
| --- | --- |
| **RLS inmediato con `SET LOCAL`** | Obliga a rediseñar la gestión de sesiones (transacción explícita por request) y a resolver la incompatibilidad con los tests sobre SQLite antes de tener una sola tabla servida por API. Añade riesgo a F1–F2, que son el camino crítico. |
| **RLS con `SET ROLE` por tenant** | Implica un rol PostgreSQL por tenant: inviable de operar con cientos de negocios y con migraciones centralizadas. |
| **Delegar todo a la aplicación, sin RLS nunca** | Deja el aislamiento a merced de un único `WHERE` olvidado. Inaceptable en un SaaS multi-tenant. |
| **Base de datos o esquema por tenant** | Mismo problema que en ADR-002: multiplica operación y migraciones. |

## Consecuencias

**Positivas**

- F1–F2 avanzan sin bloqueos, con un mecanismo de aislamiento ya exigible y testeable.
- Los tests de cruce quedan como red de seguridad permanente: sobreviven a la llegada de RLS y la complementan.
- El código escrito en F3 estará preparado para RLS, porque el `tenant_id` ya llega por dependencia explícita y no por el payload.

**Negativas y costes**

- **Durante F3–F4 no hay red de seguridad en la base de datos.** Un `WHERE` olvidado filtra datos. Mitigación obligatoria: tests de cruce por cada recurso y revisión del agente `revisor-codigo` como criterio de cierre de cada fase.
- Habrá que volver a tocar la capa de sesión cuando se active RLS.
- Se asume deuda técnica explícita: queda registrada aquí y en `docs/plan.md` §8, no en silencio.

**Qué hacer si falla**

Si aparece un incidente real o un requisito de cliente que exija aislamiento en la base de datos antes de producción, se adelanta la activación de RLS limitándola a los servicios con tablas de negocio ya servidas por API, empezando por `user-service`. El diseño de F3 (tenant por dependencia explícita) hace que el cambio sea incremental, servicio por servicio.
