# Fase 0 — Verdad del repo y baseline verificable

- **Estado**: implementada, pendiente de revisión del `revisor-codigo`
- **Depende de**: nada
- **Bloquea a**: F1 (y todas las demás)

## Objetivo

Dejar una base documental y de verificación fiable: el plan persistido, las decisiones registradas, la fuente de verdad corregida y **un comando único** que cualquiera pueda ejecutar para saber si el repo está sano.

Sin esto, cada fase se valida «a ojo» y `contexto.md` sigue afirmando cosas que el código contradice.

## Alcance

Ninguna lógica de negocio. Solo documentación, corrección de la fuente de verdad y un script de verificación.

## Entregables

| # | Entregable | Autor | Archivo |
| --- | --- | --- | --- |
| 1 | Plan maestro y ADR-001/002/003 | arquitecto | `docs/plan.md`, `docs/adr/*.md` |
| 2 | Script único de verificación | desarrollador senior | `scripts/verificar.sh` |
| 3 | Corrección de las 3 afirmaciones falsas | desarrollador senior | `contexto.md` §7 del plan |
| 4 | Corrección del listado de componentes de `tenant-service` (omite `003_drop_users_table.py`) | desarrollador senior | `contexto.md`, sección `## Tenant Service` |

### Detalle del entregable 3 — correcciones exactas

| Sección de `contexto.md` | Corrección |
| --- | --- |
| `## Servicios` | `auth-service` **no** es «solo bootstrap»: documentar los 5 endpoints (register, login, refresh, logout, `/internal/authorize`) y las tablas `auth_users` y `refresh_tokens` |
| `## Pendientes` y `## Deuda técnica de esquema` | `003_drop_users_table` ya existe como archivo; dejar de listarlo como milestone futuro. Marcar el **estado de aplicación remota como «por confirmar»** (lo verificado es `002_saas_schema (head)`) |
| `## Flujo de autenticación y autorización (en el edge)` | Hoy los 13 servicios publican puertos (8000–8012), así que «solo el gateway está expuesto» es falso en el estado actual. Aclarar que el cierre de puertos es parte de F2 |

**No duplicar** el contenido de `contexto.md` en `docs/`: enlazarlo.

### Detalle del entregable 2 — `scripts/verificar.sh`

Debe, en un solo comando:

1. Ejecutar `docker compose config` y fallar si la composición es inválida.
2. Detectar cada servicio que tenga `src/test_*.py` y ejecutar `docker compose run --rm <servicio> pytest`.
3. Reportar un resumen con código de salida distinto de cero si algo falla.

## Criterios de aceptación

| # | Criterio | Cómo se verifica |
| --- | --- | --- |
| 1 | El plan y los ADR existen y son coherentes entre sí | `docs/plan.md`, `docs/fases/fase-0..4.md`, `docs/adr/001..003` existen; los enlaces relativos del plan resuelven |
| 2 | `contexto.md` no contiene las 3 afirmaciones falsas | Buscar «solo bootstrap y `/health`» junto a `auth-service`; buscar `003_drop_users_table` en pendientes → sin resultados |
| 3 | Existe un comando único de verificación | `bash scripts/verificar.sh` termina con código 0 |
| 4 | El script detecta tests reales | `grep -c pytest scripts/verificar.sh` ≥ 1 y el resumen nombra `tenant-service` y `auth-service` |
| 5 | La composición sigue siendo válida | `docker compose config` sin errores |

## Riesgos

| Riesgo | Mitigación |
| --- | --- |
| El script se vuelve específico de dos servicios y hay que reescribirlo en F1 | Detectar tests por glob (`src/test_*.py`) en lugar de listar servicios a mano |
| Corregir `contexto.md` introduce afirmaciones nuevas no verificadas | Solo se editan las 3 filas de la tabla; el resto se deja intacto |

## Fuera de alcance

- Tocar cualquier `src/**` de los servicios.
- Cerrar puertos en `docker-compose.yml` (es F2).
- Elegir las fases F5–F12 en detalle.

## Decisiones de arquitectura (tomadas al reportar la fase)

El desarrollador senior escaló un conflicto entre sus propias reglas y este documento, y tres inconsistencias extra en `contexto.md`.

| ID | Decisión | Razón |
| --- | --- | --- |
| D-A | **`contexto.md` es documento de hechos; `docs/**` es documento de decisiones.** Cualquier agente corrige hechos falsos con evidencia; cambiar una regla de `contexto.md` es del arquitecto | Elimina el conflicto de raíz: la ambigüedad era tratar `contexto.md` como si fuera diseño. Ya registrada en `docs/plan.md` §5 |
| D-B | **La corrección ya aplicada se mantiene**, no se revierte | Fue factual, con evidencia y limitada a 3 hechos verificados |
| D-C | **Se amplía F0**: se corrige el listado de componentes de `tenant-service`, que omite `003_drop_users_table.py` | Es un hecho falso y F0 existe precisamente para dejar la fuente de verdad fiable |
| D-D | **Se retira el pendiente «No implementar autenticacion/JWT hasta la fase correspondiente»** de `contexto.md` | Ya no es una instrucción válida: `auth-service` está implementado. Declararlo obsoleto es una decisión de secuencia → la ejecuta el arquitecto |
| D-E | **El aviso `asyncio_default_fixture_loop_scope is unset` queda fuera de F0** | F0 es verdad del repo y baseline, no saneamiento de configuración de tests. Se registra como deuda menor en `docs/plan.md` §8 |
| D-F | **F0 no se cierra** hasta el veredicto de `revisor-codigo` | Los criterios objetivos están verificados, pero falta auditoría independiente |

### Corrección de un error del arquitecto

Al reportar la fase, el arquitecto afirmó que la lista de «Tablas implementadas» de `contexto.md` era inconsistente por incluir `users`. **Era falso**: esa lista cuelga de `## Esquema de base de datos` y es el inventario global del proyecto, mientras que `## Propiedad de datos por servicio` asigna `users` a `user-service`. `users` sigue existiendo; lo que cambió es su dueño. **No se toca esa sección.**

## Cierre

El agente `revisor-codigo` audita el diff de `scripts/verificar.sh` y `contexto.md`, incluida la corrección de D-C. Sin veredicto `aprobado`, la fase no se cierra y el arquitecto no abre F1.
