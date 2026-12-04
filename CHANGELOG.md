# Changelog

Cambios de este proyecto EZVIZ HP2. El código base y sus avisos de licencia se reconocen en [ATTRIBUTION.md](ATTRIBUTION.md).

## [Unreleased]

### Añadido

- Prototipo de integración para abrir la cámara EZVIZ desde Home Assistant usando una cuenta EZVIZ ya configurada.
- Tope de 30 segundos por sesión de vídeo y cierre tras quedarse sin espectadores.
- Estado de fotogramas decodificados y errores seguros para distinguir una conexión abierta de una imagen reproducible.
- Traducción al español y documentación de las pruebas específicas de HP2.

### Pendiente de validar

- Flujo continuo de imagen en EZVIZ HP2 durante varios ciclos de apertura y cierre.
- Detención efectiva del flujo y reposo de la mirilla al cerrar la vista.
- Validaciones hassfest y Marketplace en GitHub Actions.
