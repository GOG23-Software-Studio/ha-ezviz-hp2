![EZVIZ HP2 · GOG23 Software Studio](docs/studio-banner.svg)

# <img src="custom_components/ezviz_hp2/brand/icon@2x.png" width="48" height="48" align="middle" alt=""> EZVIZ HP2

Un proyecto de [GOG23 Software Studio](https://github.com/GOG23-Software-Studio) · Mantenido por [@oyogor1985](https://github.com/oyogor1985)

[Instalación local](#instalación-local) · [Validación](#validación-de-la-hp2) · [Incidencias](https://github.com/GOG23-Software-Studio/ha-ezviz-hp2/issues)

**Beta de desarrollo 0.1.0b1 · repositorio privado · compatibilidad con EZVIZ HP2 en validación.**

[![Validación](https://github.com/GOG23-Software-Studio/ha-ezviz-hp2/actions/workflows/validate.yml/badge.svg)](https://github.com/GOG23-Software-Studio/ha-ezviz-hp2/actions/workflows/validate.yml)

Integración comunitaria para ver la imagen en directo de una mirilla EZVIZ HP2 desde Home Assistant, usando la cuenta en la nube que ya gestiona la integración oficial EZVIZ. No guarda una segunda contraseña ni necesita un contenedor o puente externo.

## Qué incluye

- Entidad de cámara con vídeo bajo demanda en el panel de Home Assistant.
- Relay local enlazado solo a `127.0.0.1`; el flujo se consume con el componente `stream` de Home Assistant.
- Sesión cerrada al salir el último visor y límite de 30 segundos por apertura.
- Miniatura de la última imagen válida sin despertar la mirilla al cargar el panel.
- Indicadores que distinguen el transporte abierto de los fotogramas JPEG realmente decodificados.

La imagen viaja por los servidores de EZVIZ. La HP2 puede tardar varios segundos en despertar y la visualización consume batería.

## Requisitos

- Home Assistant 2026.11 o posterior.
- Integración oficial **EZVIZ** configurada con la cuenta y la HP2 añadida.
- Si el cifrado de imagen está activado, código de verificación de la HP2 guardado en la integración oficial EZVIZ.
- Acceso a Internet desde Home Assistant.

## Instalación local

Durante el desarrollo, copia `custom_components/ezviz_hp2` en la carpeta `custom_components` de la configuración de Home Assistant y reinicia únicamente la instancia de pruebas.

El repositorio permanecerá privado mientras se valida el flujo real de la HP2. Home Assistant Marketplace solo instala repositorios públicos; no se publicará ni se solicitará su inclusión en el catálogo hasta completar las pruebas y revisar la publicación.

## Configuración

1. Añade la integración oficial EZVIZ y comprueba que la cuenta está cargada.
2. Añade **EZVIZ HP2** desde **Ajustes > Dispositivos y servicios**.
3. Selecciona la cuenta EZVIZ ya configurada.
4. Abre la cámara desde una tarjeta `picture-entity` o su ventana de más información. La vista se detiene al cerrarla o al alcanzar los 30 segundos.

Ejemplo de tarjeta:

```yaml
type: picture-entity
entity: camera.nombre_de_la_mirilla_live
camera_view: auto
show_name: true
show_state: true
```

## Validación de la HP2

Las pruebas se hacen solo en `homeassistant-lab`, nunca en el Home Assistant principal. Antes de declarar compatibilidad hay que comprobar una imagen correcta al inicio, a los 10–15 segundos y al final; repetir al menos tres aperturas y cierres; y confirmar que EZVIZ detiene la sesión y la mirilla vuelve a dormir. Tener el transporte abierto o recibir un primer fotograma no basta.

Los atributos `live_state`, `frame_status`, `decoded_frames_this_session`, `first_frame_seconds` y `last_frame_error` ayudan a diagnosticar la reproducción. Los registros y diagnósticos no deben incluir contraseñas, códigos, claves, tokens ni URLs de sesión.

## Licencia y atribución

Proyecto comunitario independiente, sin afiliación con EZVIZ. Parte del trabajo de [cceloto/ha-ezviz-live](https://github.com/cceloto/ha-ezviz-live), bajo licencia MIT. Se conservan sus avisos de licencia y atribución; consulta [ATTRIBUTION.md](ATTRIBUTION.md).

## Apoya el proyecto

La integración es gratuita y de código abierto. Si te resulta útil y quieres apoyar el tiempo dedicado a desarrollarla, puedes [invitarme a un café](https://www.buymeacoffee.com/oyogor). Es opcional y no desbloquea funciones.

<a href="https://www.buymeacoffee.com/oyogor" target="_blank" rel="noopener noreferrer"><img src="https://cdn.buymeacoffee.com/buttons/v2/default-yellow.png" alt="Buy Me a Coffee" height="60" width="217"></a>
