![EZVIZ HP2 · GOG23 Software Studio](docs/studio-banner.svg)

# <img src="custom_components/ezviz_hp2/brand/icon@2x.png" width="48" height="48" align="middle" alt=""> EZVIZ HP2

Un proyecto de [GOG23 Software Studio](https://github.com/GOG23-Software-Studio) · Mantenido por [@oyogor1985](https://github.com/oyogor1985)

[Instalación local](#instalación-local) · [Validación](#validación-de-la-hp2) · [Incidencias](https://github.com/GOG23-Software-Studio/ha-ezviz-hp2/issues)

**Beta de desarrollo 0.1.0b11 · repositorio privado · compatibilidad con EZVIZ HP2 en validación.**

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

## Requisitos

- Home Assistant 2026.11 o posterior.
- Integración oficial **EZVIZ** configurada con la cuenta cloud. La integración HP2 obtiene la información y abre el directo por el protocolo cloud VTM/VTDU; no necesita RTSP ni un puente Docker.
- El código de verificación de imagen es opcional. Primero se prueba el directo cloud sin pedirlo; solo se usará si las pruebas confirman que el vídeo recibido necesita ese descifrado.
- FFmpeg disponible en la instalación de Home Assistant (incluido en Home Assistant OS).
- Acceso a Internet desde Home Assistant.

## Instalación privada o de pruebas

Mientras el repositorio siga privado, instala la integración manualmente:

1. Copia `custom_components/ezviz_hp2` dentro de `<config>/custom_components/` de Home Assistant. La ruta final debe ser `<config>/custom_components/ezviz_hp2/manifest.json`.
2. Reinicia Home Assistant para que cargue los archivos nuevos.
3. Ve a **Ajustes > Dispositivos y servicios > Añadir integración** y busca **EZVIZ HP2**.
4. Selecciona la entrada de la integración oficial EZVIZ que ya contiene la cuenta cloud.

No instales la HP2 con RTSP y no hace falta añadir un contenedor puente. La primera instalación y las actualizaciones manuales requieren copiar la carpeta; al actualizar código que ya está cargado, reinicia Home Assistant.

El repositorio continúa privado y esta versión beta no se ha publicado en el catálogo de Marketplace. La publicación y el envío al catálogo quedan pendientes de completar las comprobaciones indicadas abajo.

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

Esta superposición pertenece a la tarjeta del panel: no modifica los fotogramas del flujo ni aparece en la ventana genérica de más información de la cámara.

## Validación de la HP2

La versión b10 se probó en el contenedor `homeassistant-lab` con Home Assistant 2026.11.1. En tres aperturas se decodificaron fotogramas; el primer fotograma llegó en unos 8 segundos. Dos sesiones se mantuvieron en reproducción durante más de un minuto. Al cerrar el visor, el relé volvió a `idle` con `viewers: 0`; no se registraron errores de vídeo.

La b11 cambia la vista previa: no enseña la última imagen de movimiento mientras se está conectando y espera a recibir un fotograma válido de la sesión en directo. Este cambio queda pendiente de comprobar en el lab y en el HA principal.

Antes de declarar compatibilidad general quedan pendientes una prueba controlada en el Home Assistant principal, comprobar de forma independiente que la mirilla física vuelve a dormir, y validar las acciones `hassfest` y HACS en GitHub. La batería observada en la prueba no sustituye a una comprobación de consumo a más largo plazo.

Los atributos `live_state`, `frame_status`, `decoded_frames_this_session`, `first_frame_seconds`, `input_bytes`, `output_bytes` y `last_frame_error` ayudan a diagnosticar la reproducción. Los registros y diagnósticos no deben incluir contraseñas, códigos, claves, tokens ni URLs de sesión.

## Licencia y atribución

Proyecto comunitario independiente, sin afiliación con EZVIZ. Parte del trabajo de [cceloto/ha-ezviz-live](https://github.com/cceloto/ha-ezviz-live), bajo licencia MIT. Se conservan sus avisos de licencia y atribución; consulta [ATTRIBUTION.md](ATTRIBUTION.md).

## Apoya el proyecto

La integración es gratuita y de código abierto. Si te resulta útil y quieres apoyar el tiempo dedicado a desarrollarla, puedes [invitarme a un café](https://www.buymeacoffee.com/oyogor). Es opcional y no desbloquea funciones.

<a href="https://www.buymeacoffee.com/oyogor" target="_blank" rel="noopener noreferrer"><img src="https://cdn.buymeacoffee.com/buttons/v2/default-yellow.png" alt="Buy Me a Coffee" height="60" width="217"></a>
