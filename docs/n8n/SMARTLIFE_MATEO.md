# Smart Life — Calefa Mateo (n8n)

Workflow: **N8-SmartLife Calefa Mateo** (`DYJV0r0Z86pQIHH8`).

## Cron (revisión automática)

- **Lun–vie:** minuto **0** de cada hora entre **18:00–23:59** y **00:00–07:59** (`0 18-23,0-7 * * 1-5`).
- **Sáb–dom:** igual en **18:00–23:59** y **00:00–10:59** (`0 18-23,0-10 * * 0,6`).

Aplicar de nuevo desde el VPS: `python3 scripts/n8n_mateo_set_hourly_cron.py`.

## Escena Tap-to-run *Calefa HabMatute 30min*

Cuando **Temp Mateo &lt; 21 °C** (o **fallback habitación principal** válido) y está en ventana:

1. Si hay `tap_to_run_scene_id` → `POST /v1.0/homes/169957682/scenes/{id}/trigger` (requiere API **Scene** suscrita en Tuya IoT).
2. Si no hay ID (estado actual) → **emulación**: un comando `temp` **22 °C**, temporizador **30 min**, luego `switch` OFF (equivalente a la escena de la app).

Durante el ciclo de 30 min no re-dispara. Parche: `python3 scripts/n8n_mateo_patch_scene_cycle.py`.

Para usar la escena real: en [Tuya IoT Platform](https://iot.tuya.com) suscribir **Scene / Scene Linkage**, copiar el ID de la escena en `tap_to_run_scene_id` (nodo Configuracion) y volver a aplicar el parche o editar en n8n.

## Notificación message center (app Smart Life)

Tras encender y verificar el AC, el flujo puede enviar un **push al centro de mensajes** de Smart Life.

### Requisitos en Tuya IoT Platform (proyecto cloud vinculado a la cuenta)

1. Suscribir **App Push Notification Service** (y autorizar el proyecto).
2. Crear plantilla en *Notification center* (tipo **system message** recomendado), por ejemplo:
   - **Título:** `Calefacción Mateo`
   - **Contenido:** `Aire Mateo encendido: ${temp}°C (objetivo ${target}°C).`
3. Esperar aprobación de Tuya y copiar el `template_id` (`PUSH_...`).

### Configuración n8n (nodo Configuracion)

| Campo | Valor |
| --- | --- |
| `smartlife_uid` | UID de la app (p. ej. del dispositivo sensor: campo `uid`) |
| `push_biz_type` | `18` (Smart Life en este hogar) |
| `push_template_id` | ID aprobado (`PUSH_...`) |
| `notify_on_heat` | `true` solo cuando `push_template_id` esté configurado |

Por defecto va en **`false`** hasta que tengas plantilla aprobada: así el flujo **no entra** en la rama push y no puede fallar por API/permisos.

### Scripts

```bash
# Parvus VPS (con deployment.local.env)
python3 scripts/n8n_mateo_patch_push_workflow.py
python3 scripts/n8n_apply_mateo_workflow.py
python3 scripts/n8n_mateo_ensure_push_template.py   # intenta crear/listar plantilla (requiere API push activa)
```