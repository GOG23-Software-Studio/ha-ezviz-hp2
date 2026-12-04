Attempting to perform the InitializeDefaultDrives operation on the 'FileSystem' provider failed.
# GOG23 Mirilla

Integraci�n experimental para Home Assistant que intenta mostrar en directo una mirilla EZVIZ de bater�a a trav�s de la nube de EZVIZ, sin un contenedor ni un puente externo.

> **Estado:** prototipo en validaci�n. La reproducci�n continua en una EZVIZ HP2 todav�a no se ha confirmado. No se debe presentar la compatibilidad con HP2 como probada hasta superar las pruebas de imagen y de varias aperturas y cierres.

## Qu� pretende ofrecer

- Una entidad de c�mara de Home Assistant para abrir el v�deo en el panel.
- Uso de la sesi�n de la integraci�n oficial EZVIZ; no se guarda una segunda contrase�a.
- Un relay HTTP interno limitado a `127.0.0.1` para que Home Assistant lea el flujo.
- Cierre de la sesi�n al salir el �ltimo visor y l�mite m�ximo de 30 segundos por apertura.
- Miniatura desde la �ltima imagen v�lida, sin despertar la mirilla al cargar el panel.
- Atributos separados para indicar si el transporte est� abierto y si Home Assistant ha decodificado fotogramas JPEG.

El v�deo viaja por los servidores de EZVIZ. La mirilla puede tardar varios segundos en despertarse y la visualizaci�n consume bater�a.

## Requisitos previstos

- Home Assistant 2026.11 o posterior.
- La integraci�n oficial **EZVIZ** configurada con la cuenta en la nube y la mirilla a�adida.
- Si la c�mara tiene cifrado de imagen activado, su c�digo de verificaci�n guardado en la configuraci�n de esa c�mara en la integraci�n oficial EZVIZ.
- Acceso a Internet desde Home Assistant.

## Instalaci�n

Durante el desarrollo, copia `custom_components/gog23_peephole` en la carpeta `custom_components` de la configuraci�n de Home Assistant y reinicia �nicamente la instancia de pruebas.

El objetivo de distribuci�n es el Marketplace integrado en Home Assistant 2026.11. Para instalarlo desde un enlace o incluirlo en el cat�logo, el repositorio debe ser p�blico y superar las validaciones del Marketplace. El repositorio de desarrollo se mantendr� privado hasta validar la imagen de la HP2; a�n no se ha publicado ni a�adido al cat�logo.

## Configuraci�n prevista

1. A�ade la integraci�n oficial EZVIZ y comprueba que la cuenta aparece cargada.
2. A�ade **GOG23 Mirilla** desde Ajustes > Dispositivos y servicios.
3. Selecciona la cuenta EZVIZ que ya est� configurada.
4. Abre la c�mara desde una tarjeta `picture-entity` o la ventana de m�s informaci�n. El v�deo debe detenerse al cerrar la vista o al alcanzar los 30 segundos.

Ejemplo de tarjeta:

```yaml
type: picture-entity
entity: camera.nombre_de_la_mirilla_live
camera_view: auto
show_name: true
show_state: true
```

## Validaci�n pendiente

La prueba se hace exclusivamente en `homeassistant-lab`, no en el Home Assistant principal. Para considerar la HP2 compatible hay que comprobar una imagen correcta al inicio, a los 10�15 segundos y al final; repetir al menos tres aperturas y cierres; y confirmar que la sesi�n de EZVIZ se detiene y la c�mara vuelve a dormir. Un transporte conectado o una primera imagen no bastan.

Los atributos `live_state`, `frame_status`, `decoded_frames_this_session`, `first_frame_seconds` y `last_error` ayudan a separar la apertura del flujo de la decodificaci�n real. Los errores y diagn�sticos no deben incluir contrase�as, c�digos, claves, tokens ni URLs de sesi�n.

## Cr�ditos y licencia

Este prototipo parte del proyecto [`cceloto/ha-ezviz-live`](https://github.com/cceloto/ha-ezviz-live), distribuido bajo licencia MIT. Se conservan la licencia y los avisos de atribuci�n originales. Consulta [ATTRIBUTION.md](ATTRIBUTION.md).

GOG23 Mirilla es un proyecto comunitario no oficial y no est� afiliado a EZVIZ.
