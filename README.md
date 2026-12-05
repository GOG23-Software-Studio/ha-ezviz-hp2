![EZVIZ HP2 · GOG23 Software Studio](docs/studio-banner.svg)

# <img src="custom_components/ezviz_hp2/brand/icon@2x.png" width="48" height="48" align="middle" alt=""> EZVIZ HP2

[English](#english) · [Castellano](#castellano)

## English

A community integration for viewing live video from the **EZVIZ HP2** peephole in Home Assistant. It reuses the cloud account configured in the official EZVIZ integration. No RTSP setup or external Docker bridge is required.

**Version 0.1.0b12 · HP2 tested in a real installation.** Other EZVIZ models may be detected through VTM/VTDU, but are outside the tested compatibility scope.

### Requirements

- Home Assistant **2026.11 or later**, with FFmpeg available.
- The official **EZVIZ** integration configured with a cloud account that contains the HP2.
- Internet access from Home Assistant. The video travels through EZVIZ servers. The camera may take several seconds to wake, and live viewing uses battery power.

### Installation

**HACS custom repository:** once the repository is public, open **HACS > ⋮ > Custom repositories**, add `https://github.com/GOG23-Software-Studio/ha-ezviz-hp2` as an **Integration**, and download EZVIZ HP2. The integration is not yet listed in the default HACS catalog.

**Manual installation:** copy `custom_components/ezviz_hp2` into `<config>/custom_components/`. Restart Home Assistant, then go to **Settings > Devices & services > Add integration > EZVIZ HP2** and select the existing EZVIZ cloud account.

### Viewing and troubleshooting

Open the new camera entity to view live video on demand. The integration does not reuse the previous motion snapshot while connecting. The local relay listens only on loopback and closes the cloud stream after the last reader leaves. Failed openings have a retry pause. An image verification code is optional.

The official EZVIZ integration publishes the battery sensor. See the [Spanish dashboard examples](#configuración) for live video and battery display. The optional card tested with a 45-second countdown starting from the first visible frame is not packaged with this release. Dashboard cards configured for live playback can start a stream as soon as the dashboard loads.

Live video was verified in Home Assistant Lab and in a real installation. b12 includes the fix for the video queue overflow observed in the real installation. Clean installation of the release and long-term battery consumption remain to be verified. For bug reports, provide model, firmware, Home Assistant version and relevant redacted logs via [GitHub Issues](https://github.com/GOG23-Software-Studio/ha-ezviz-hp2/issues).

MIT licensed and based on [cceloto/ha-ezviz-live](https://github.com/cceloto/ha-ezviz-live). See [ATTRIBUTION.md](ATTRIBUTION.md). Independent community project by [GOG23 Software Studio](https://github.com/GOG23-Software-Studio). [Buy me a coffee](https://www.buymeacoffee.com/oyogor).

## Castellano

Un proyecto de [GOG23 Software Studio](https://github.com/GOG23-Software-Studio) · Mantenido por [@oyogor1985](https://github.com/oyogor1985)

[Compatibilidad](#compatibilidad) · [Instalación](#instalación-privada-o-de-pruebas) · [HACS](#publicación-en-hacs) · [Validación](#validación-de-la-hp2) · [Incidencias](https://github.com/GOG23-Software-Studio/ha-ezviz-hp2/issues)

**Beta de desarrollo 0.1.0b12 · HP2 probada en una instalación real.**

[![Validación](https://github.com/GOG23-Software-Studio/ha-ezviz-hp2/actions/workflows/validate.yml/badge.svg)](https://github.com/GOG23-Software-Studio/ha-ezviz-hp2/actions/workflows/validate.yml)

Integración comunitaria para ver la imagen en directo de una mirilla EZVIZ HP2 desde Home Assistant, usando la cuenta en la nube que ya gestiona la integración oficial EZVIZ. No guarda una segunda contraseña ni necesita un contenedor o puente externo.

## Qué incluye

- Entidad de cámara con vídeo bajo demanda en el panel de Home Assistant.
- Relay local enlazado solo a `127.0.0.1`; FFmpeg integrado en Home Assistant convierte el vídeo a H.264 y MPEG-TS para que el componente `stream` lo reproduzca en navegadores comunes.
- Sesión mantenida mientras haya espectadores; se cierra al desconectarse el último visor.
- Pausa de 60 segundos antes de volver a contactar con EZVIZ si una apertura falla o no produce vídeo.
- Pantalla en blanco mientras conecta; solo muestra fotogramas decodificados del directo actual, sin reutilizar imágenes de movimiento anteriores.
- Indicadores que distinguen el transporte abierto de los fotogramas JPEG realmente decodificados.

La imagen viaja por los servidores de EZVIZ. La HP2 puede tardar varios segundos en despertar y la visualización consume batería.

## Compatibilidad

La **EZVIZ HP2** es el único modelo probado con esta integración. La detección usa los canales de vídeo que EZVIZ expone por VTM/VTDU y puede encontrar otros modelos de la misma cuenta. Esos modelos quedan fuera de la compatibilidad validada.

## Requisitos

- Home Assistant 2026.11 o posterior.
- Integración oficial **EZVIZ** configurada con la cuenta cloud. La integración HP2 obtiene la información y abre el directo por el protocolo cloud VTM/VTDU; no necesita RTSP ni un puente Docker.
- El código de verificación de imagen es opcional. Primero se prueba el directo cloud sin pedirlo; solo se usará si las pruebas confirman que el vídeo recibido necesita ese descifrado.
- FFmpeg disponible en la instalación de Home Assistant (incluido en Home Assistant OS).
- Acceso a Internet desde Home Assistant.

## Instalación privada o de pruebas

Para instalar la integración manualmente:

1. Copia `custom_components/ezviz_hp2` dentro de `<config>/custom_components/` de Home Assistant. La ruta final debe ser `<config>/custom_components/ezviz_hp2/manifest.json`.
2. Reinicia Home Assistant para que cargue los archivos nuevos.
3. Ve a **Ajustes > Dispositivos y servicios > Añadir integración** y busca **EZVIZ HP2**.
4. Selecciona la entrada de la integración oficial EZVIZ que ya contiene la cuenta cloud.

No instales la HP2 con RTSP y no hace falta añadir un contenedor puente. La primera instalación y las actualizaciones manuales requieren copiar la carpeta; al actualizar código que ya está cargado, reinicia Home Assistant.

## Configuración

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

### Mostrar la batería sobre la imagen

La batería la publica la integración oficial EZVIZ como entidad `sensor.ezviz_hp2_bateria` (el identificador puede variar en cada instalación). Para colocar el porcentaje en la esquina superior derecha del vídeo del panel, usa una tarjeta `picture-elements`:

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

### Tarjeta opcional con cuenta atrás

En el panel de prueba se verificó una tarjeta que conserva la pantalla sin imagen mientras conecta y empieza una cuenta atrás de **45 segundos** en el botón cuando aparece el vídeo. También muestra la batería si existe la entidad correspondiente en EZVIZ. La tarjeta se instaló aparte en ese panel y aún no se distribuye con el repositorio. La entidad de cámara funciona desde su ventana de información sin esa tarjeta.

## Publicación en HACS

La integración todavía no está incluida en el catálogo predeterminado de HACS. El objetivo es que cualquier usuario pueda encontrar **EZVIZ HP2** en el buscador de HACS.

1. Validar una instalación limpia de la beta que incorpora la corrección del búfer de vídeo.
2. Revisar el contenido y el historial antes de hacer público el repositorio.
3. Pasar las validaciones de **HACS** y **Hassfest** y publicar una versión en GitHub.
4. Solicitar la inclusión en [hacs/default](https://github.com/hacs/default). La integración aparecerá en el catálogo tras la aprobación y la actualización de HACS.

Entre la publicación en GitHub y la inclusión en el catálogo, se podrá añadir la URL del repositorio en **HACS > ⋮ > Repositorios personalizados**, con la categoría **Integración**. Consulta los [requisitos de inclusión de HACS](https://www.hacs.xyz/docs/publish/include/).

## Validación de la HP2

La versión b10 se probó en el contenedor `homeassistant-lab` con Home Assistant 2026.11.1. En tres aperturas se decodificaron fotogramas; el primer fotograma llegó en unos 8 segundos. Dos sesiones se mantuvieron en reproducción durante más de un minuto. Al cerrar el visor, el relé volvió a `idle` con `viewers: 0`; no se registraron errores de vídeo.

La b11 cambia la vista previa para evitar reutilizar la última imagen de movimiento durante la conexión. En el Home Assistant principal se verificó el vídeo desde la entidad y desde una tarjeta del panel, en una instalación con una corrección local del búfer de vídeo. La beta b12 incorpora esa corrección. La validación en una instalación limpia de b12 sigue pendiente.

Quedan pendientes la instalación limpia de la versión que se vaya a publicar y la comprobación del consumo de batería y del retorno de la mirilla al reposo físico.

Los atributos `live_state`, `frame_status`, `decoded_frames_this_session`, `first_frame_seconds`, `input_bytes`, `output_bytes` y `last_frame_error` ayudan a diagnosticar la reproducción. Los registros y diagnósticos no deben incluir contraseñas, códigos, claves, tokens ni URLs de sesión.

## Licencia y atribución

Proyecto comunitario independiente, sin afiliación con EZVIZ. Parte del trabajo de [cceloto/ha-ezviz-live](https://github.com/cceloto/ha-ezviz-live), bajo licencia MIT. Se conservan sus avisos de licencia y atribución; consulta [ATTRIBUTION.md](ATTRIBUTION.md).

## Apoya el proyecto

La integración es gratuita y con licencia MIT. Si te resulta útil y quieres apoyar el tiempo dedicado a desarrollarla, puedes [invitarme a un café](https://www.buymeacoffee.com/oyogor). Es opcional y no desbloquea funciones.

<a href="https://www.buymeacoffee.com/oyogor" target="_blank" rel="noopener noreferrer"><img src="https://cdn.buymeacoffee.com/buttons/v2/default-yellow.png" alt="Buy Me a Coffee" height="60" width="217"></a>
