# Changelog

Cambios de este proyecto EZVIZ HP2. El código base y sus avisos de licencia se reconocen en [ATTRIBUTION.md](ATTRIBUTION.md).

## [0.2.2]

- Fixed the image decryption imports for supported versions of pyezvizapi.
- Register cameras under EZVIZ HP2's own domain, retaining their MAC connections.

## [0.2.1]

- Fixed diagnostics for independently authenticated EZVIZ HP2 entries.

## [0.2.0]

- EZVIZ HP2 now signs in independently and stores its own session token. Existing entries prompt for reauthentication on upgrade.
- The image verification code is read from the HP2 integration options.
- Updated Marketplace and HACS installation instructions and raised the minimum Home Assistant version to 2026.12.

## [0.1.0b12]

- Evita el desbordamiento de la cola de vídeo al iniciar un visor con fotogramas ya almacenados en el búfer.

### Fixed

- Keep the camera view blank while idle or connecting; show an image only after Home Assistant decodes a frame from the current live session.

### Changed

- Publish aligned MPEG-TS packets as soon as FFmpeg emits them, without waiting for a 64-packet batch before Home Assistant can read the stream.
- Remultiplex the raw EZVIZ MPEG-PS feed to MPEG-TS with Home Assistant's FFmpeg before serving the camera stream, to avoid the HLS demux/mux failure observed with the HP2.
- Keep the image verification code optional and try the direct cloud stream first, matching the previously tested path; use local decryption only if a real HP2 stream confirms it is needed.
- Pause new cloud attempts for 60 seconds after a failed open or a session that produces no MPEG-TS video, preventing repeated player reconnects from repeatedly waking the battery camera.
- Keep the cloud session open while Home Assistant has stream readers; the prior 30-second cap terminated otherwise healthy playback and made the player fail on longer views.
- Include the safe VTM/VTDU refusal stage and result in stream errors so cloud-side rejections can be distinguished from local player failures.

### Fixed

- Transcode the camera video to browser-compatible H.264 before Home Assistant's HLS pipeline; remuxing the original codec alone left the camera stream unreadable in the lab browser.

### Añadido

- Prototipo de integración para abrir la cámara EZVIZ desde Home Assistant usando una cuenta EZVIZ ya configurada.
- Cierre de la sesión al quedarse sin espectadores.
- Estado de fotogramas decodificados y errores seguros para distinguir una conexión abierta de una imagen reproducible.
- Traducción al español y documentación de las pruebas específicas de HP2.

### Pendiente de validar

- Flujo continuo de imagen en EZVIZ HP2 durante varios ciclos de apertura y cierre.
- Detención efectiva del flujo y reposo de la mirilla al cerrar la vista.
- Validaciones hassfest y Marketplace en GitHub Actions.
