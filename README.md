# GOG23 Mirilla

Integración experimental para Home Assistant que intenta mostrar en directo una mirilla EZVIZ de batería a través de la nube de EZVIZ, sin un contenedor ni un puente externo.

> **Estado:** prototipo en validación. La reproducción continua en una EZVIZ HP2 todavía no se ha confirmado. No se debe presentar la compatibilidad con HP2 como probada hasta superar las pruebas de imagen y de varias aperturas y cierres.

## Qué pretende ofrecer

- Una entidad de cámara de Home Assistant para abrir el vídeo en el panel.
- Uso de la sesión de la integración oficial EZVIZ; no se guarda una segunda contraseña.
- Un relay HTTP interno limitado a `127.0.0.1` para que Home Assistant lea el flujo.
- Cierre de la sesión al salir el último visor y límite máximo de 30 segundos por apertura.
- Miniatura desde la última imagen válida, sin despertar la mirilla al cargar el panel.
- Atributos separados para indicar si el transporte está abierto y si Home Assistant ha decodificado fotogramas JPEG.

El vídeo viaja por los servidores de EZVIZ. La mirilla puede tardar varios segundos en despertarse y la visualización consume batería.

## Requisitos previstos

- Home Assistant 2026.11 o posterior.
- La integración oficial **EZVIZ** configurada con la cuenta en la nube y la mirilla añadida.
- Si la cámara tiene cifrado de imagen activado, su código de verificación guardado en la configuración de esa cámara en la integración oficial EZVIZ.
- Acceso a Internet desde Home Assistant.

## Instalación

Durante el desarrollo, copia `custom_components/gog23_peephole` en la carpeta `custom_components` de la configuración de Home Assistant y reinicia únicamente la instancia de pruebas.

El objetivo de distribución es el Marketplace integrado en Home Assistant 2026.11. Para instalarlo desde un enlace o incluirlo en el catálogo, el repositorio debe ser público y superar las validaciones del Marketplace. El repositorio de desarrollo se mantendrá privado hasta validar la imagen de la HP2; aún no se ha publicado ni añadido al catálogo.

## Configuración prevista

1. Añade la integración oficial EZVIZ y comprueba que la cuenta aparece cargada.
2. Añade **GOG23 Mirilla** desde Ajustes > Dispositivos y servicios.
3. Selecciona la cuenta EZVIZ que ya está configurada.
4. Abre la cámara desde una tarjeta `picture-entity` o la ventana de más información. El vídeo debe detenerse al cerrar la vista o al alcanzar los 30 segundos.

Ejemplo de tarjeta:

```yaml
type: picture-entity
entity: camera.nombre_de_la_mirilla_live
camera_view: auto
show_name: true
show_state: true
```

## Validación pendiente

La prueba se hace exclusivamente en `homeassistant-lab`, no en el Home Assistant principal. Para considerar la HP2 compatible hay que comprobar una imagen correcta al inicio, a los 10–15 segundos y al final; repetir al menos tres aperturas y cierres; y confirmar que la sesión de EZVIZ se detiene y la cámara vuelve a dormir. Un transporte conectado o una primera imagen no bastan.

Los atributos `live_state`, `frame_status`, `decoded_frames_this_session`, `first_frame_seconds` y `last_error` ayudan a separar la apertura del flujo de la decodificación real. Los errores y diagnósticos no deben incluir contraseñas, códigos, claves, tokens ni URLs de sesión.

## Créditos y licencia

Este prototipo parte del proyecto [`cceloto/ha-ezviz-live`](https://github.com/cceloto/ha-ezviz-live), distribuido bajo licencia MIT. Se conservan la licencia y los avisos de atribución originales. Consulta [ATTRIBUTION.md](ATTRIBUTION.md).

GOG23 Mirilla es un proyecto comunitario no oficial y no está afiliado a EZVIZ.
