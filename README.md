![EZVIZ HP2 · GOG23 Software Studio](docs/studio-banner.svg)

# <img src="custom_components/ezviz_hp2/brand/icon@2x.png" width="48" height="48" align="middle" alt=""> EZVIZ HP2

[English](#english) · [Castellano](#castellano)

## English

A project by [GOG23 Software Studio](https://github.com/GOG23-Software-Studio) · Maintained by [@oyogor1985](https://github.com/oyogor1985)

[Compatibility](#compatibility) · [Installation](#manual-and-test-installation) · [HACS](#publishing-on-hacs) · [Validation](#hp2-validation) · [Issues](https://github.com/GOG23-Software-Studio/ha-ezviz-hp2/issues)

**Development beta 0.1.0b12 · HP2 tested in a real installation.**

[![Validation](https://github.com/GOG23-Software-Studio/ha-ezviz-hp2/actions/workflows/validate.yml/badge.svg)](https://github.com/GOG23-Software-Studio/ha-ezviz-hp2/actions/workflows/validate.yml)

A community integration for viewing live video from an EZVIZ HP2 peephole in Home Assistant. It uses the cloud account already configured in the official EZVIZ integration. It requires no additional password, container or external bridge.

### Features

- A camera entity for on-demand video in Home Assistant.
- A local relay bound exclusively to `127.0.0.1`. FFmpeg converts the video to H.264 in MPEG-TS for the Home Assistant `stream` component.
- Sessions stay open while viewers are connected and close after the last viewer leaves.
- A 60-second pause before contacting EZVIZ again if opening the stream fails or produces no video.
- A blank preview while connecting. Only decoded frames from the current live session are shown, without reusing earlier motion snapshots.
- Diagnostics that distinguish an open connection from successfully decoded JPEG frames.

Video travels through EZVIZ servers. The HP2 may take several seconds to wake, and live viewing uses battery power.

### Compatibility

The **EZVIZ HP2** is the only model tested. Discovery uses the video channels EZVIZ exposes through VTM/VTDU and may find other models on the same account. Those models are outside the tested compatibility scope.

### Requirements

- Home Assistant 2026.11 or later.
- The official **EZVIZ** integration configured with the cloud account. Live video uses VTM/VTDU and requires neither RTSP nor a Docker bridge.
- An optional image verification code. The cloud stream can be tried without entering one. It is only needed if the stream requires image decryption.
- FFmpeg available in Home Assistant, as included in Home Assistant OS.
- Internet access from Home Assistant.

### Manual and test installation

1. Copy `custom_components/ezviz_hp2` into `<config>/custom_components/`. The final path is `<config>/custom_components/ezviz_hp2/manifest.json`.
2. Restart Home Assistant to load the files.
3. Go to **Settings > Devices & services > Add integration** and search for **EZVIZ HP2**.
4. Select the existing official EZVIZ integration entry with the cloud account.

Use the cloud account setup for the HP2. For manual updates, copy the folder again and restart Home Assistant.

### Configuration

1. Check that the official EZVIZ integration has loaded the cloud account and shows the HP2. Use the cloud account setup instead of the RTSP credentials flow.
2. Add **EZVIZ HP2** from **Settings > Devices & services** and select that account.
3. Open the new camera entity. The image verification code is optional when trying live video.
4. The cloud session stays open while Home Assistant has video readers and closes after the last viewer leaves.

Example dashboard card:

```yaml
type: picture-entity
entity: camera.ezviz_hp2_en_directo
camera_view: live
show_name: true
show_state: true
```

#### Show battery over the video

The official EZVIZ integration provides the battery sensor. Replace `sensor.ezviz_hp2_bateria` and the camera entity ID with the IDs in your installation. Use a `picture-elements` card to place the percentage in the top-right corner:

```yaml
type: picture-elements
camera_image: camera.ezviz_hp2_en_directo
camera_view: live
elements:
  - type: state-label
    entity: sensor.ezviz_hp2_bateria
    prefix: "Battery "
    suffix: "%"
    style:
      top: 5%
      right: 5%
      transform: none
      padding: 4px 8px
      color: white
      font-weight: bold
      background: rgba(0, 0, 0, 0.65)
      border-radius: 6px
```

Examples with `camera_view: live` may start streaming when the dashboard loads. To preserve battery, open the camera on demand or use a control that removes the player after viewing.

The overlay belongs to the dashboard card. It leaves the video frames unchanged and appears only on that card.

#### Optional countdown card

A test dashboard card stays blank while connecting and starts a **45-second** countdown on its button when video appears. It displays the battery when the EZVIZ sensor is present. The card was installed separately in the test dashboard and is not distributed with this repository. You can view the camera directly from its entity dialog.

### Publishing on HACS

The integration is not yet listed in the default HACS catalog. The goal is for anyone to find **EZVIZ HP2** in HACS search.

1. Validate a clean installation of the beta that includes the video buffer fix.
2. Review the content and history before making the repository public.
3. Pass **HACS** and **Hassfest** validation and publish a GitHub release.
4. Request inclusion in [hacs/default](https://github.com/hacs/default). The integration will appear after approval and a catalog refresh.

Once published, and while catalog review is pending, add [the repository URL](https://github.com/GOG23-Software-Studio/ha-ezviz-hp2) in **HACS > ⋮ > Custom repositories**, under **Integration**. See the [HACS inclusion requirements](https://www.hacs.xyz/docs/publish/include/).

### HP2 validation

Beta b10 was tested in the `homeassistant-lab` container with Home Assistant 2026.11.1. Three sessions decoded frames, with the first frame arriving in about 8 seconds. Two sessions played for more than a minute. When the viewer closed, the relay returned to `idle` with `viewers: 0` and no video errors were logged.

Beta b11 changed the preview to avoid reusing the latest motion snapshot while connecting. Live video was verified from the camera entity and from a dashboard card in the main Home Assistant installation, with a local video buffer fix. Beta b12 includes that fix.

A clean installation of b12, long-term battery consumption and the physical device returning to sleep still need verification.

The `live_state`, `frame_status`, `decoded_frames_this_session`, `first_frame_seconds`, `input_bytes`, `output_bytes` and `last_frame_error` attributes help troubleshoot playback. Remove passwords, codes, keys, tokens and session URLs from any logs or diagnostics you share.

### License and attribution

An independent community project, unaffiliated with EZVIZ. Based on [cceloto/ha-ezviz-live](https://github.com/cceloto/ha-ezviz-live), under the MIT license. Original license and attribution notices are retained in [ATTRIBUTION.md](ATTRIBUTION.md).

### Support the project

The integration is free and MIT licensed. If it helps you and you want to support development, you can [buy me a coffee](https://www.buymeacoffee.com/oyogor). Donations are optional and unlock no features.

<a href="https://www.buymeacoffee.com/oyogor" target="_blank" rel="noopener noreferrer"><img src="https://cdn.buymeacoffee.com/buttons/v2/default-yellow.png" alt="Buy Me a Coffee" height="60" width="217"></a>

---

## Castellano

Un proyecto de [GOG23 Software Studio](https://github.com/GOG23-Software-Studio) · Mantenido por [@oyogor1985](https://github.com/oyogor1985)

[Compatibilidad](#compatibilidad) · [Instalación](#instalación-manual-y-de-pruebas) · [HACS](#publicación-en-hacs) · [Validación](#validación-de-la-hp2) · [Incidencias](https://github.com/GOG23-Software-Studio/ha-ezviz-hp2/issues)

**Beta de desarrollo 0.1.0b12 · HP2 probada en una instalación real.**

[![Validación](https://github.com/GOG23-Software-Studio/ha-ezviz-hp2/actions/workflows/validate.yml/badge.svg)](https://github.com/GOG23-Software-Studio/ha-ezviz-hp2/actions/workflows/validate.yml)

Integración comunitaria para ver la imagen en directo de una mirilla EZVIZ HP2 desde Home Assistant, usando la cuenta en la nube que ya gestiona la integración oficial EZVIZ. No guarda una segunda contraseña ni necesita un contenedor o puente externo.

### Qué incluye

- Entidad de cámara con vídeo bajo demanda en el panel de Home Assistant.
- Relay local enlazado solo a `127.0.0.1`; FFmpeg integrado en Home Assistant convierte el vídeo a H.264 y MPEG-TS para que el componente `stream` lo reproduzca en navegadores comunes.
- Sesión mantenida mientras haya espectadores; se cierra al desconectarse el último visor.
- Pausa de 60 segundos antes de volver a contactar con EZVIZ si una apertura falla o no produce vídeo.
- Pantalla en blanco mientras conecta; solo muestra fotogramas decodificados del directo actual, sin reutilizar imágenes de movimiento anteriores.
- Indicadores que distinguen el transporte abierto de los fotogramas JPEG realmente decodificados.

La imagen viaja por los servidores de EZVIZ. La HP2 puede tardar varios segundos en despertar y la visualización consume batería.

### Compatibilidad

La **EZVIZ HP2** es el único modelo probado con esta integración. La detección usa los canales de vídeo que EZVIZ expone por VTM/VTDU y puede encontrar otros modelos de la misma cuenta. Esos modelos quedan fuera de la compatibilidad validada.

### Requisitos

- Home Assistant 2026.11 o posterior.
- Integración oficial **EZVIZ** configurada con la cuenta cloud. La integración HP2 obtiene la información y abre el directo por el protocolo cloud VTM/VTDU; no necesita RTSP ni un puente Docker.
- El código de verificación de imagen es opcional. Primero se prueba el directo cloud sin pedirlo; solo se usará si las pruebas confirman que el vídeo recibido necesita ese descifrado.
- FFmpeg disponible en la instalación de Home Assistant (incluido en Home Assistant OS).
- Acceso a Internet desde Home Assistant.

### Instalación manual y de pruebas

Para instalar la integración manualmente:

1. Copia `custom_components/ezviz_hp2` dentro de `<config>/custom_components/` de Home Assistant. La ruta final debe ser `<config>/custom_components/ezviz_hp2/manifest.json`.
2. Reinicia Home Assistant para que cargue los archivos nuevos.
3. Ve a **Ajustes > Dispositivos y servicios > Añadir integración** y busca **EZVIZ HP2**.
4. Selecciona la entrada de la integración oficial EZVIZ que ya contiene la cuenta cloud.

No instales la HP2 con RTSP y no hace falta añadir un contenedor puente. La primera instalación y las actualizaciones manuales requieren copiar la carpeta; al actualizar código que ya está cargado, reinicia Home Assistant.

### Configuración

1. Comprueba que la integración oficial EZVIZ tiene cargada la cuenta cloud y muestra la HP2. No añadas la HP2 mediante el asistente de credenciales RTSP.
2. Añade **EZVIZ HP2** desde **Ajustes > Dispositivos y servicios** y selecciona esa cuenta EZVIZ.
3. Abre la entidad de cámara creada por esta integración. El código de verificación de imagen es opcional; la prueba del directo no lo solicita.
4. La sesión cloud se mantiene mientras Home Assistant tenga lectores de vídeo y se cierra tras salir el último visor.

Ejemplo de tarjeta:

```yaml
type: picture-entity
entity: camera.ezviz_hp2_en_directo
camera_view: live
show_name: true
show_state: true
```

#### Mostrar la batería sobre la imagen

La batería la publica la integración oficial EZVIZ como entidad `sensor.ezviz_hp2_bateria` (el identificador puede variar en cada instalación). Sustituye también el identificador de cámara por el de tu instalación. Para colocar el porcentaje en la esquina superior derecha del vídeo del panel, usa una tarjeta `picture-elements`:

```yaml
type: picture-elements
camera_image: camera.ezviz_hp2_en_directo
camera_view: live
elements:
  - type: state-label
    entity: sensor.ezviz_hp2_bateria
    prefix: "Batería "
    suffix: "%"
    style:
      top: 5%
      right: 5%
      transform: none
      padding: 4px 8px
      color: white
      font-weight: bold
      background: rgba(0, 0, 0, 0.65)
      border-radius: 6px
```

Los ejemplos con `camera_view: live` pueden iniciar la transmisión al cargar la vista. Si quieres preservar la batería, abre la entidad de cámara bajo demanda o usa un control que retire el reproductor al cerrar el directo.

Esta superposición pertenece a la tarjeta del panel: no modifica los fotogramas del flujo ni aparece en la ventana genérica de más información de la cámara.

#### Tarjeta opcional con cuenta atrás

En el panel de prueba se verificó una tarjeta que conserva la pantalla sin imagen mientras conecta y empieza una cuenta atrás de **45 segundos** en el botón cuando aparece el vídeo. También muestra la batería si existe la entidad correspondiente en EZVIZ. La tarjeta se instaló aparte en ese panel y aún no se distribuye con el repositorio. La entidad de cámara funciona desde su ventana de información sin esa tarjeta.

### Publicación en HACS

La integración todavía no está incluida en el catálogo predeterminado de HACS. El objetivo es que cualquier usuario pueda encontrar **EZVIZ HP2** en el buscador de HACS.

1. Validar una instalación limpia de la beta que incorpora la corrección del búfer de vídeo.
2. Revisar el contenido y el historial antes de hacer público el repositorio.
3. Pasar las validaciones de **HACS** y **Hassfest** y publicar una versión en GitHub.
4. Solicitar la inclusión en [hacs/default](https://github.com/hacs/default). La integración aparecerá en el catálogo tras la aprobación y la actualización de HACS.

Una vez publicado en GitHub, y mientras se revisa su inclusión en el catálogo, se podrá añadir [la URL del repositorio](https://github.com/GOG23-Software-Studio/ha-ezviz-hp2) en **HACS > ⋮ > Repositorios personalizados**, con la categoría **Integración**. Consulta los [requisitos de inclusión de HACS](https://www.hacs.xyz/docs/publish/include/).

### Validación de la HP2

La versión b10 se probó en el contenedor `homeassistant-lab` con Home Assistant 2026.11.1. En tres aperturas se decodificaron fotogramas; el primer fotograma llegó en unos 8 segundos. Dos sesiones se mantuvieron en reproducción durante más de un minuto. Al cerrar el visor, el relé volvió a `idle` con `viewers: 0`; no se registraron errores de vídeo.

La b11 cambia la vista previa para evitar reutilizar la última imagen de movimiento durante la conexión. En el Home Assistant principal se verificó el vídeo desde la entidad y desde una tarjeta del panel, en una instalación con una corrección local del búfer de vídeo. La beta b12 incorpora esa corrección. La validación en una instalación limpia de b12 sigue pendiente.

Quedan pendientes la instalación limpia de la versión que se vaya a publicar y la comprobación del consumo de batería y del retorno de la mirilla al reposo físico.

Los atributos `live_state`, `frame_status`, `decoded_frames_this_session`, `first_frame_seconds`, `input_bytes`, `output_bytes` y `last_frame_error` ayudan a diagnosticar la reproducción. Los registros y diagnósticos no deben incluir contraseñas, códigos, claves, tokens ni URLs de sesión.

### Licencia y atribución

Proyecto comunitario independiente, sin afiliación con EZVIZ. Parte del trabajo de [cceloto/ha-ezviz-live](https://github.com/cceloto/ha-ezviz-live), bajo licencia MIT. Se conservan sus avisos de licencia y atribución; consulta [ATTRIBUTION.md](ATTRIBUTION.md).

### Apoya el proyecto

La integración es gratuita y con licencia MIT. Si te resulta útil y quieres apoyar el tiempo dedicado a desarrollarla, puedes [invitarme a un café](https://www.buymeacoffee.com/oyogor). Es opcional y no desbloquea funciones.

<a href="https://www.buymeacoffee.com/oyogor" target="_blank" rel="noopener noreferrer"><img src="https://cdn.buymeacoffee.com/buttons/v2/default-yellow.png" alt="Buy Me a Coffee" height="60" width="217"></a>
