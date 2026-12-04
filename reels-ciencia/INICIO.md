# Reels científicos para n8n Cloud
## Primera prueba
1. Descomprime el paquete en una carpeta privada del VPS fuera de httpdocs. Necesitas Docker con Compose, un subdominio HTTPS con proxy inverso y salida a api.openai.com por HTTPS y WebSocket. Ejecuta en esa carpeta:
```sh
cp config.example .env
chmod 600 .env
openssl rand -hex 32
```
2. Guarda el resultado en SYNC_TOKEN. Escribe tu clave de proyecto en OPENAI_API_KEY y el origen HTTPS real en PUBLIC_URL. Comprueba acceso y saldo para los modelos de texto y voz indicados. Deja PUBLISH=no. Arranca con `docker compose up -d --build`. En Plesk dirige el subdominio al puerto local 8765 por HTTP, conservando rutas y cabeceras. El vídeo es accesible a quien tenga su enlace aleatorio. Mantén privada la hoja.
3. En Google Sheets importa Cola.csv con separador coma en una pestaña **Cola**. Crea otra vacía **Resultados**, reservada al flujo. Usa texto sin formato en Cola, especialmente en fecha. Solo el primer ejemplo lleva CREAR.
4. Importa Reels_n8n.json en n8n. En Config sustituye ID_GOOGLE_SHEET por el identificador entre /d/ y /edit de tu hoja y servidor por el mismo origen que PUBLIC_URL sin barra final.
5. Selecciona tu credencial Google Sheets OAuth2 con acceso de edición en Leer cola y Actualizar resultados. En Sincronizar reels crea Header Auth con Name X-Reels-Key y Value igual a SYNC_TOKEN. La clave OpenAI se utiliza únicamente desde el servicio Python del VPS.
6. Ejecuta manualmente. Verás COLA en Resultados. Vuelve a ejecutar tras unos minutos hasta ver REVISAR y abre mp4. Comprueba el ejemplo de 4 UA, que debe completar la vuelta en 8 años. Revisa narración, texto, cálculo y animación. Realtime puede variar la lectura. Los subtítulos muestran el guion por frase.
7. Activa el flujo para sincronizar cada hora. Cada ejecución admite hasta lote nuevas filas, incluso en pruebas manuales. El servidor procesa una a una en segundo plano. Cada creación usa una petición de guion y cuatro de voz facturables. Para pausar nuevas creaciones deja lote en 0.

## Producir variantes
Usa un id único, la pareja cuenta/escena y un valor entero. El enfoque orienta la narración. El guion se limita a los hechos calculados por la plantilla.
- astro / orbita · radio de 1 a 30 UA. Tercera ley de Kepler, órbita solar circular idealizada.
- fisica / caida · altura de 1 a 100 metros. Caída y lanzamiento horizontal sin aire.
- mates / fraccion · denominador de 2 a 16. Una parte de un círculo.

Escribe CREAR. Mantén fijas las primeras cinco columnas para ese ID. Para variantes usa otro ID. Para nuevos fenómenos amplía scenes en app.py, lesson y frame en video.py y reconstruye la imagen. Los gráficos se dibujan a 720 × 1280 y se exportan a 1080 × 1920, H.264/AAC, 24 fps. El tiempo depende de la voz. La base de cálculo se muestra para revisión editorial, sin consulta de fuentes externas.

## Publicación opcional
Usa Instagram API con Facebook Login. Vincula cada cuenta profesional a una página de Facebook. En tu app Meta configura permisos de lectura y publicación (instagram_basic, instagram_content_publish y pages_read_engagement, pages_show_list para descubrir páginas). Comprueba el acceso de la app a cada cuenta. Introduce el ID numérico de Instagram y token autorizado por cuenta en .env. Mantén actualizados tokens y versión de Graph. Cambia PUBLISH a yes y ejecuta docker compose up -d. Sincroniza para ver el destino y código actualizados.
 
Comprueba destino_ig, mp4 y texto_ig de la misma fila de Resultados. Copia codigo a Cola y escribe PUBLICAR. Opcionalmente escribe la fecha ISO con zona, por ejemplo 2027-01-12T19:00:00+01:00. La primera sincronización a partir de esa hora autoriza el envío. Sin fecha se autoriza en la siguiente sincronización. La cola puede introducir demora. Para retirar la solicitud antes de esa sincronización borra la acción. Una vez APROBADO el servidor ya puede publicar. Cualquier editor de la hoja puede autorizar. PUBLICADO incluye el identificador devuelto por Meta.

## Operación
- DATOS o aviso indica qué corregir. Si falla n8n revisa credenciales, nombres de pestañas, cabecera y duplicados. Para HTTP 403 revisa X-Reels-Key. Si aparecen errores de generación comprueba saldo, modelos, red y espacio. Consulta docker compose logs reels.
- ERROR detiene ese ID. Tras corregir la causa usa otro ID. COMPROBAR_IG requiere verificar la cuenta y el contenedor antes de otro envío. Los envíos ambiguos no se reintentan automáticamente.
- Usa una sola instancia y una sola hoja. Conserva y respalda el volumen reels_data con SQLite y MP4. Los vídeos y el historial permanecen hasta su limpieza manual. Amplía las filas de Resultados según crezca el historial. Evita ejecuciones simultáneas para mantener la vista actualizada.
