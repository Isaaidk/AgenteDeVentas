# ADR-005 — Construcción de la URL de conexión a la base de datos

- **Estado**: aceptado
- **Fecha**: 2026-09-11
- **Decide**: arquitectura
- **Fase**: [F0.1](../fases/fase-0.1.md)

## Contexto

El desarrollador senior reportó que el criterio 5 de F1 (migración aplicada) no se podía verificar, y aportó la causa raíz medida, no supuesta:

```
host= '0305@postgres'  port= 5432  user= postgres  db= postgres  pass_len= 12
```

`docker-compose.yml` construye `DATABASE_URL` y `ALEMBIC_DATABASE_URL` interpolando `${POSTGRES_PASSWORD}` dentro de una cadena de conexión. La contraseña real contiene un `@` **sin codificar**, así que el parser corta en el primer carácter reservado: la contraseña queda truncada y el host pasa a ser `0305@postgres`, que no resuelve → `Name or service not known`.

Alcance verificado:

- `user-service` y `auth-service` reciben solo el DSN (compose **no** les pasa `CLOUD_SQL_INSTANCE_CONNECTION_NAME`), así que **no pueden conectarse a ninguna base**.
- `tenant-service` **no está afectado**: usa el conector de Cloud SQL, ruta ya verificada contra la instancia remota.
- La base local está **vacía (0 tablas)**: ninguna migración se aplicó nunca, porque ningún servicio Python llegó a conectar.
- El defecto era invisible: `docker compose config` no valida DSNs (solo interpola) y los `healthcheck` no tocan la base.
- `.env` sí está ignorado por git (`.gitignore:4`), así que no hubo exposición de credenciales en el repo.

## Decisión

1. **Prohibido construir cadenas de conexión por interpolación de credenciales**, en `docker-compose.yml` o en código. Cualquier carácter reservado (`@ : / ? # [ ]`) rompe la URL en silencio.
2. `docker-compose.yml` pasa **partes separadas** (`DB_HOST`, `DB_PORT`, `DB_USER`, `DB_PASSWORD`, `DB_NAME`) a los servicios que usan base de datos local.
3. El código construye el engine con `sqlalchemy.URL.create(...)`. El engine recibe un **objeto `URL`**, no un string: no hay parseo y ningún carácter se reinterpreta.
4. Precedencia explícita y en este orden: **Cloud SQL** → `DATABASE_URL` explícita (tests y entornos puntuales) → **partes `DB_*`**.
5. Se elimina el valor por defecto `sqlite+aiosqlite:///:memory:` de `database_url` en los servicios afectados, para que **no gane en silencio** sobre las partes. Los tests ya sobrescriben `get_session`, así que no dependen de ese default.
6. **Alcance acotado a `user-service` y `auth-service`.** `tenant-service` **no se toca**: su ruta de Cloud SQL funciona y no hay razón para arriesgarla por un defecto de desarrollo local.
7. La misma regla se aplica cuando lleguen Redis (F3) y RabbitMQ (F10): las credenciales van como parámetros, nunca dentro de una URL.

## Alternativas consideradas

| Alternativa | Por qué se descarta |
| --- | --- |
| **A. Codificar el `@` con una variable duplicada en `.env`** (`%40`) y usarla solo en las URLs de compose | Obliga a mantener **dos copias del mismo secreto** sincronizadas a mano, y deja la trampa intacta para el próximo carácter reservado. Es un parche, no una causa raíz |
| **C. Cambiar la contraseña** por una sin caracteres reservados | Requiere recrear el volumen de PostgreSQL y no elimina el problema: la próxima contraseña puede volver a tenerlos |
| **Tocar solo `.env` sin cambiar compose** | Imposible: el DSN se interpola dentro de `docker-compose.yml` |
| **Unificar también `tenant-service` ahora** | Aumenta el riesgo sin necesidad: su ruta de Cloud SQL está verificada y funciona. Se registra como deuda para F11 |

## Consecuencias

**Positivas**

- Ataca la causa raíz, no el síntoma: cualquier contraseña, con cualquier carácter, funciona.
- Los secretos dejan de viajar embebidos dentro de una URL en la configuración de compose.
- Crea una convención reutilizable para Redis y RabbitMQ antes de que se usen.

**Negativas y costes**

- Toca 2 servicios y `docker-compose.yml` en una fase que no era de negocio. Se asume como F0.1 precisamente para que no contamine el alcance de F1.
- `tenant-service` queda con un estilo distinto (DSN propio de Cloud SQL) hasta que se unifique en F11. **Deuda registrada, no silenciosa.**
- Hay que verificar que quitar el default SQLite no rompe ningún test que dependiera de él.

**Qué hacer si falla**

- Si un servicio no arranca tras el cambio, la precedencia permite volver a un `DATABASE_URL` explícito **sin revertir el código**: se añade la variable y gana sobre las partes.
- Si algún test dependía del default `sqlite+aiosqlite:///:memory:`, se fija en el test (`monkeypatch.setenv`), nunca en la configuración de producción.
- Si el conector de Cloud SQL se rompe por un cambio colateral, se revierte solo la parte de `tenant-service` — que en esta fase no se debe haber tocado.
