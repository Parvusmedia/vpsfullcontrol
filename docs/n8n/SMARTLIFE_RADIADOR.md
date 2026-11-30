# Smart Life — radiador buhardilla (Luca)

Workflow en n8n Cloud: [HPaa9jGQmpDex41t](https://pmedia.app.n8n.cloud/workflow/HPaa9jGQmpDex41t)

## Dispositivos (Buhardilla)

| Rol | Nombre Smart Life | device_id |
|-----|-------------------|-----------|
| Sensor | Temp Buhardilla | `bf308f2ce979bf28efhzfv` |
| Actuador (IR AC) | Aire Buhardilla Brokton | `bf4e5839a6d996b75fpia8` |
| Hub IR | Smart IR | `bfd7e85ebbdfc85211ejhf` |

Actuador: **calor 22 °C**, ventilador **auto**, **un comando Tuya por ejecución** (misma lógica que Mateo). **Auto-apagado:** **45 min** tras encender/ajustar calor; si el sensor sigue **&lt; 22 °C** se prorrogan otros 45 min; si **≥ 22 °C** se envía `power: 0`. Horario: **18:00–08:00** (lun–vie), **18:00–10:00** (sáb–dom).

Aplicar cambios en n8n desde el VPS:

```bash
set -a && . /opt/apps/nextconvers-qualification-gate/config/deployment.local.env && set +a
python3 scripts/n8n_apply_buhardilla_ac_workflow.py
```

## Acceso API (Cloud Agent y VPS)

| Origen | Variable | Uso |
|--------|----------|-----|
| Cloud Agent | `N8N_API_KEY` (JWT `aud: mcp-server-api`) | MCP parcial |
| Cloud Agent / VPS | `N8N_REST_API_KEY` o JWT `aud: public-api` | REST (`/api/v1/...`) |
| VPS Parvus | `/opt/apps/nextconvers-qualification-gate/config/deployment.local.env` | `N8N_BASE_URL` + `N8N_API_KEY` (REST) |

`scripts/n8n_unified.py` trata JWT `public-api` como REST.

## Diagnosticar y corregir ejecución fallida

```bash
# Solo diagnóstico (ej. ejecución 508599)
python3 scripts/n8n_smartlife_radiador_fix.py --execution-id 508599 --dry-run

# Aplicar parches + workflow de alertas
python3 scripts/n8n_smartlife_radiador_fix.py --execution-id 508599 --apply
```

### Causa típica (ejecución 508599)

El nodo **Decidir temperatura** lanzaba `Night heating self-test failed`: el caso de prueba de las **07:30** (`m=450`) esperaba 0 comandos pero, con la ventana 18:00–08:00, debe permitir encendido → **2 comandos**. Corregido en n8n (`450,0` → `450,2`).

### Workflow de alertas

- ID error workflow: `EltiT3iY5IoJY3yU` — **SmartLife Buhardilla — alertas error**
- Enlazado en `settings.errorWorkflow` del workflow principal.
- Telegram: bot **@parvusmediabot** (`/opt/apps/scripts/plesk-disk-guard.local.env`), destino **@etichauer** (chat en fly456 `.env`). Credencial n8n *Parvusmedia Bot (SmartLife alerts)* en `EltiT3iY5IoJY3yU`. Script: `scripts/n8n_configure_smartlife_telegram.py`.

El script:

1. Lee la ejecución con `includeData=true` y extrae nodo/mensaje de error.
2. Aplica parches seguros (expresiones `$json` → `$input.item.json`, reintentos en Smart Life, timezone `Europe/Madrid`).
3. Crea o actualiza **SmartLife Buhardilla — alertas error** y lo enlaza en `settings.errorWorkflow`.

## Alertas Telegram / WhatsApp

Variables opcionales al ejecutar el script con `--apply`:

| Variable | Uso |
|----------|-----|
| `SMARTLIFE_NOTIFY_TELEGRAM_CHAT_ID` o `TELEGRAM_CHAT_ID` | Chat ID destino |
| `SMARTLIFE_NOTIFY_WHATSAPP_TO` | Número internacional (ej. `+34...`) |
| `TWOCHAT_CREDENTIAL_ID` | ID credencial HTTP Header Auth (2Chat) en n8n |
| `TWOCHAT_FROM_NUMBER` | Número emisor 2Chat (variable de entorno en n8n) |
| `SMARTLIFE_NOTIFY_CHANNEL` | `telegram`, `whatsapp` o `both` (default `both`) |

Telegram reutiliza la credencial `telegramApi` si ya existe en el workflow del radiador.

## Configurar / reparar alertas Telegram

En el VPS (REST n8n + token **@parvusmediabot** + chat destino fly456):

```bash
set -a && . /opt/apps/nextconvers-qualification-gate/config/deployment.local.env && set +a
python3 scripts/n8n_configure_smartlife_telegram.py
```

No imprime secretos; envía un mensaje de prueba a @etichauer.

## Comandos REST auxiliares

```bash
scripts/n8n execution --execution-id 508599 --include-data
scripts/n8n executions --workflow-id HPaa9jGQmpDex41t --status error --limit 10
```