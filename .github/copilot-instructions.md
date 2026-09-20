# AgenteDeVentas — guía para agentes

Plataforma SaaS multi-tenant de agentes de ventas (voz, WhatsApp, web, Instagram) sobre microservicios.

## Fuente de verdad

- `contexto.md` — estado real, esquema, migraciones, deuda técnica y reglas. Léelo antes de cualquier cambio de esquema o de dominio.
- `README.md` — visión de producto y responsabilidad de cada servicio.
- `docs/` — planes, fases y ADR generados por el agente arquitecto.

## Arquitectura (no negociable)

- Microservicios independientes en `Servicios/<nombre>-service/`: un servicio no lee ni escribe tablas de otro.
- La orquestación vive solo en `api-gateway`; los servicios de negocio no se llaman entre sí.
- Cada tabla de negocio tiene `tenant_id`, índices y constraints que impiden mezclar datos de tenants.
- Capas por servicio: `src/application` (casos de uso), `src/domain`, `src/infrastructure`.
- `voice-service` es el único en Node.js/TypeScript; el resto es Python 3.12 + FastAPI.

## Comandos

- Levantar todo: `docker compose up -d`
- Validar composición: `docker compose config`
- Migrar un servicio: `docker compose run --rm <servicio> alembic upgrade head`
- Ver versión de migración: `docker compose run --rm <servicio> alembic current`
- Tests de un servicio: `docker compose run --rm <servicio> pytest`
- Health sin exponer puertos: `docker compose exec -T <servicio> python -c "import urllib.request; print(urllib.request.urlopen('http://localhost:8000/health').read().decode())"`

## Convenciones

- SQLAlchemy 2 declarativo tipado (`Mapped`, `mapped_column`); migraciones con Alembic y tabla de versión propia por servicio.
- Configuración con Pydantic Settings leída de variables de entorno.
- PK UUID; timestamps con zona horaria; dinero `NUMERIC(12,2)`; configuración y metadatos en JSONB.
- Tests async aislados con SQLite (ver `Servicios/tenant-service/src/test_tenant.py`).
- Orden de despliegue de migraciones: `tenant-service` → `user-service` → `auth-service`.

## Prohibido

- Credenciales reales en el repo, README, documentación o `.env.example`.
- Compartir lógica de dominio entre microservicios.
- Tablas de negocio sin `tenant_id` o sin constraints de aislamiento.
- Adivinar el estado del sistema: verifica en el código o dilo como supuesto.
