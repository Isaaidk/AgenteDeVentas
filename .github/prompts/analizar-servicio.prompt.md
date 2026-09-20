---
description: "Analiza un microservicio de AgenteDeVentas y reporta su estado real, brechas y riesgos antes de planificar cambios. Úsalo para auditar un servicio concreto (tenant-service, auth-service, voice-service, etc.)."
agent: "arquitecto-software"
argument-hint: "Servicio a analizar, ej.: tenant-service"
tools: [read, search]
---

Analiza el microservicio indicado en el argumento y entrega un diagnóstico verificado, sin escribir código.

Si el usuario no indica servicio, pregúntale cuál antes de continuar.

## Pasos

1. Localiza el servicio en `Servicios/<servicio>/` y lee `src/**`, `Dockerfile`, `requirements.txt`, `alembic.ini` y tests.
2. Cruza lo encontrado con `contexto.md` (esquema, propiedad de datos, deuda técnica) y con la sección correspondiente de `README.md`.
3. Distingue explícitamente entre **implementado**, **solo bootstrap** y **ausente**. Cita rutas reales de archivo.
4. Detecta riesgos de aislamiento multi-tenant, acoplamiento con otros servicios, huecos de seguridad y deuda técnica.

## Formato de salida

- **Servicio y ruta** — ruta real analizada.
- **Estado real** — endpoints, modelos, migraciones y tests que existen hoy (tabla).
- **Brecha vs objetivo** — qué le falta según `contexto.md` y `README.md`.
- **Riesgos** — priorizados (bloqueante / alto / medio / bajo) con impacto concreto.
- **Deuda técnica** — heredada de `contexto.md` y la nueva que hayas encontrado.
- **Próximos pasos propuestos** — 3 a 5 acciones ordenadas, listas para convertir en fases.
