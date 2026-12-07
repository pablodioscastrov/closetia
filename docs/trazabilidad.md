# Trazabilidad de requerimientos

| Código | Requerimiento | Backend / IA | App | Prueba |
|---|---|---|---|---|
| RF-01 | Registro con correo y contraseña | `routers/auth.py` (`registro`) | `pantallas/login.dart` | `test_registro_login_refresh_logout` |
| RF-01 (opc.) | Google Sign-In | Pendiente (trabajo futuro) | — | — |
| RF-02 | JWT + refresh token, cierre de sesión | `core/security.py`, `auth.py` | `api/api_client.dart` (renovación automática) | ídem |
| RF-03 | Edición de perfil | `routers/usuarios.py` | `pantallas/perfil.dart` | `test_perfil` |
| RF-04 | Eliminar cuenta y datos | `usuarios.eliminar_cuenta` (borra fotos) | `perfil.dart` | `test_eliminar_cuenta_borra_todo` |
| RF-05 | Crear prenda con atributos | `routers/prendas.py` (`crear`) | `pantallas/prenda_form.dart` | `test_crud_prenda_y_usos_por_defecto` |
| RF-06 | Fotos por ángulo según categoría | `seed.py` (ángulos), `subir_imagen` | `pantallas/captura_angulos.dart` | `test_imagenes_por_angulo` |
| RF-07 | Guía de ángulos faltantes | `angulos_faltantes` en `PrendaOut` | `captura_angulos.dart` | ídem |
| RF-08 | Clasificación sugerida por IA | `POST /prendas/analizar`, `vision/clasificador.py` | `prenda_form.dart` | `test_analizar_con_y_sin_ia`, `test_api_analizar` |
| RF-09 | Remoción de fondo y recorte | `vision/fondo.py`, tarea `procesar_imagen` | variante `sin_fondo` | `test_api_analizar` |
| RF-10 | Color dominante y paleta | `vision/color.py` | detalle de prenda | `test_extraer_color_ignora_fondo` |
| RF-11 | Editar, archivar, eliminar | `PATCH/DELETE /prendas/{id}` | `prenda_detalle.dart` | `test_crud_prenda...` |
| RF-12 | Navegar y filtrar, búsqueda | `GET /prendas` | `pantallas/closet.dart` | `test_filtros_combinados_y_lote` |
| RF-13 | Favoritas y lavandería | `estado`, `favorita`; excluidas en recomendaciones | `prenda_detalle.dart` | `test_recomendaciones_excluyen_lavanderia` |
| RF-14 | Registrar uso por día | `POST /usos` | `pantallas/historial.dart` | `test_outfits_usos_y_estadisticas` |
| RF-15 | Historial por prenda y fecha | `/prendas/{id}/historial`, `GET /usos` | `prenda_detalle.dart`, `historial.dart` | ídem |
| RF-16 | Contador y último uso | `consultas.uso_por_prenda` | tarjetas y detalle | ídem |
| RF-17 | Estadísticas | `/estadisticas/closet` | `pantallas/estadisticas.dart` | ídem |
| RF-18 | Creador de outfits (arrastrar y soltar) | `outfit_prendas.x/y/escala` | `PantallaCreadorOutfit` | `test_outfits_usos...` |
| RF-19 | Guardar outfits | `/outfits` | `pantallas/outfits.dart` | ídem |
| RF-20 | Marcar outfit como usado | `/outfits/{id}/usar` | `outfits.dart` | ídem |
| RF-21 | Planificar outfits | `/planificaciones` | `outfits.dart`, `historial.dart` | ídem |
| RF-22 | Qué combina con una prenda | `/recomendaciones/combina`, `outfits.que_combina` | `prenda_detalle.dart` | — |
| RF-23 | Outfits por ocasión | `recomendador/outfits.py` | `pantallas/recomendaciones.dart` | `test_outfits_respetan_uso` |
| RF-24 | Clima del día | `services/clima.py` | `recomendaciones.dart` | `test_outfits_con_frio_incluyen_abrigo` |
| RF-25 | Evitar repetir, priorizar poco usadas | `puntuar_outfit`, `puntaje_individual` | — | `test_penaliza_recientes` |
| RF-26 | Explicación de la recomendación | `explicacion` | tarjetas de recomendación | `test_api_outfits` |
| RF-27 | Retroalimentación | `/recomendaciones/{id}/feedback`, `consultas.preferencias_pares` | botones 👍 👎 | `test_recomendaciones_feedback_y_guardar` |
| RF-28 | Sincronización entre dispositivos | Datos centralizados en la API | — | — |
| RF-29 | Notificaciones push | Pendiente (requiere Firebase Cloud Messaging) | — | — |
| RF-30 | Modo sin conexión (consulta) | — | `repositorio.dart` (`_getConCache`) | — |
| RF-31 | Categoría y uso (selección múltiple) | `prenda_etiquetas_uso` | `prenda_form.dart` | `test_filtros_combinados_y_lote` |
| RF-32 | Usos personalizados | `/etiquetas-uso` | `prenda_form.dart`, `perfil.dart` | `test_usos_personalizados` |
| RF-33 | Usos por defecto por categoría | `categorias.usos_sugeridos` | `prenda_form.dart` | `test_crud_prenda_y_usos_por_defecto` |
| RF-34 | IA sugiere uso; se guardan correcciones | `sugerir_usos`, `correcciones_ia` | `prenda_form.dart` | — |
| RF-35 | Filtros combinados y cambio en lote | `uso_id` múltiple, `/prendas/lote/usos` | `closet.dart` (mantener presionado) | `test_filtros_combinados_y_lote` |
| RF-36 | Recomendador respeta el uso | `puntaje_individual` (`permitir_mezclar`) | interruptor "Permitir mezclar" | `test_outfits_respetan_uso` |
| RF-37 | Crear viaje | `routers/viajes.py` | `pantallas/viajes.dart` | `test_flujo_viaje` |
| RF-38 | Cantidades por tipo | `cantidades_sugeridas`, `PUT /cantidades` | pestaña Resumen | ídem |
| RF-39 | Pronóstico del destino | `clima.pronostico` | pestaña Resumen | — |
| RF-40 | Modo automático | `recomendador/maleta.py` | botón "Armar maleta con IA" | `test_maleta_cumple_cantidades` |
| RF-41 | Modo manual con outfits posibles y huérfanas | `/outfits-posibles`, `evaluar_seleccion` | pestaña Maleta | `test_flujo_viaje` |
| RF-42 | Modo mixto y alternativas | `fijas`, `alternativas` | pin y botón de intercambio | `test_maleta_cumple_cantidades` |
| RF-43 | Outfits por día y momento | `PUT /viajes/{id}/outfits` | pestaña Días | `test_flujo_viaje` |
| RF-44 | Lista de empaque | `PATCH /empaque` | pestaña Empaque | ídem |
| RF-45 | Reglas de selección | `contexto_viaje`, `prendas_disponibles` | — | `test_maleta_cumple_cantidades` |
| RF-46 | Plantillas y registro al regresar | `/duplicar`, `/finalizar` | pestaña Empaque | `test_flujo_viaje` |
| RF-47 | Exportar a PDF (opcional) | `GET /viajes/{id}/exportar.pdf`, `services/exportar.py` | menú del viaje → "Exportar / compartir PDF" | `test_flujo_viaje` |
| RNF-03 | Seguridad | bcrypt, JWT con versión, validación real de imágenes, límite de intentos de login, CORS | — | `test_imagen_invalida` |
| RNF-04 | Privacidad | Fotos servidas solo al dueño, EXIF/GPS eliminado, consentimiento Ley 1581 | política en registro | `test_prendas_aisladas_entre_usuarios` |
| RNF-07 | Mantenibilidad | ruff, cobertura ≥ 70 % en CI | flutter analyze | CI |
| RNF-09 | Eficiencia de datos | Miniaturas en servidor | compresión en el cliente (`image_picker`) | — |
| RNF-01 | Rendimiento | métrica `closetia_http_duracion_segundos` y alerta `LatenciaAlta` | — | `tests/carga/closetia.k6.js` (umbrales p95) |
| RNF-06 | Disponibilidad | `/salud`, healthchecks de Docker, alerta `APICaida` | — | `test_metricas_prometheus` |
