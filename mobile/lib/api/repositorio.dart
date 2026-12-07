import 'dart:convert';
import 'dart:typed_data';

import 'package:dio/dio.dart';
import 'package:shared_preferences/shared_preferences.dart';

import 'api_client.dart';
import 'modelos.dart';

/// Acceso a la API. Las consultas del closet se guardan en caché local para
/// poder consultarlo sin conexión (RF-30).
class Repositorio {
  Repositorio(this.c);
  final ApiClient c;
  Dio get _d => c.dio;

  Future<T> _llamar<T>(Future<T> Function() f) async {
    try {
      return await f();
    } catch (e) {
      throw ApiClient.error(e);
    }
  }

  Future<void> _guardarCache(String clave, Object datos) async {
    final p = await SharedPreferences.getInstance();
    await p.setString('cache:$clave', jsonEncode(datos));
  }

  Future<dynamic> _leerCache(String clave) async {
    final p = await SharedPreferences.getInstance();
    final s = p.getString('cache:$clave');
    return s == null ? null : jsonDecode(s);
  }

  Future<dynamic> _getConCache(String ruta, {Map<String, dynamic>? query, String? clave}) async {
    final k = clave ?? ruta;
    try {
      final r = await _d.get(ruta, queryParameters: query);
      await _guardarCache(k, r.data);
      return r.data;
    } on DioException catch (e) {
      if (e.response == null) {
        final cache = await _leerCache(k);
        if (cache != null) return cache;
      }
      throw ApiClient.error(e);
    }
  }

  // ---------- Autenticación ----------
  Future<void> login(String correo, String contrasena) => _llamar(() async {
        final r = await _d.post('/auth/login', data: {'correo': correo, 'contrasena': contrasena});
        await c.guardarTokens(Map<String, dynamic>.from(r.data));
      });

  Future<void> registro(Map<String, dynamic> datos) => _llamar(() async {
        final r = await _d.post('/auth/registro', data: datos);
        await c.guardarTokens(Map<String, dynamic>.from(r.data));
      });

  Future<void> logout() async {
    try {
      await _d.post('/auth/logout');
    } catch (_) {}
    await c.borrarTokens();
    final p = await SharedPreferences.getInstance();
    for (final k in p.getKeys().where((k) => k.startsWith('cache:'))) {
      await p.remove(k);
    }
  }

  Future<Usuario> perfil() => _llamar(() async => Usuario.fromJson((await _d.get('/usuarios/me')).data));

  Future<Usuario> editarPerfil(Map<String, dynamic> datos) =>
      _llamar(() async => Usuario.fromJson((await _d.patch('/usuarios/me', data: datos)).data));

  Future<void> eliminarCuenta() => _llamar(() async {
        await _d.delete('/usuarios/me');
        await c.borrarTokens();
      });

  // ---------- Catálogos ----------
  Future<List<Categoria>> categorias() async {
    final d = await _getConCache('/categorias');
    return (d as List).map((e) => Categoria.fromJson(Map<String, dynamic>.from(e))).toList();
  }

  Future<List<EtiquetaUso>> etiquetasUso() async {
    final d = await _getConCache('/etiquetas-uso');
    return (d as List).map((e) => EtiquetaUso.fromJson(Map<String, dynamic>.from(e))).toList();
  }

  Future<EtiquetaUso> crearEtiquetaUso(String nombre) => _llamar(
      () async => EtiquetaUso.fromJson((await _d.post('/etiquetas-uso', data: {'nombre': nombre})).data));

  Future<void> borrarEtiquetaUso(int id) => _llamar(() => _d.delete('/etiquetas-uso/$id'));

  Future<Map<String, dynamic>> clima() =>
      _llamar(() async => Map<String, dynamic>.from((await _d.get('/clima/actual')).data));

  // ---------- Prendas ----------
  Future<List<Prenda>> prendas({Map<String, dynamic> filtros = const {}}) async {
    final query = {'tamano': 200, ...filtros}..removeWhere((k, v) => v == null || v == '');
    final clave = filtros.isEmpty ? 'prendas' : 'prendas:${jsonEncode(query)}';
    final d = await _getConCache('/prendas', query: query, clave: clave);
    return ((d as Map)['items'] as List).map((e) => Prenda.fromJson(Map<String, dynamic>.from(e))).toList();
  }

  Future<Prenda> prenda(int id) => _llamar(() async => Prenda.fromJson((await _d.get('/prendas/$id')).data));

  Future<Prenda> crearPrenda(Map<String, dynamic> datos) =>
      _llamar(() async => Prenda.fromJson((await _d.post('/prendas', data: datos)).data));

  Future<Prenda> editarPrenda(int id, Map<String, dynamic> datos) =>
      _llamar(() async => Prenda.fromJson((await _d.patch('/prendas/$id', data: datos)).data));

  Future<void> borrarPrenda(int id) => _llamar(() => _d.delete('/prendas/$id'));

  Future<Prenda> asignarUsos(int id, List<int> usos) => _llamar(() async =>
      Prenda.fromJson((await _d.put('/prendas/$id/usos', data: {'etiquetas_uso_ids': usos})).data));

  Future<void> usosEnLote(List<int> prendas, {List<int> agregar = const [], List<int> quitar = const []}) =>
      _llamar(() => _d.patch('/prendas/lote/usos', data: {'prendas_ids': prendas, 'agregar': agregar, 'quitar': quitar}));

  /// RF-08: análisis con IA de la primera foto.
  Future<Map<String, dynamic>> analizarFoto(Uint8List bytes) => _llamar(() async {
        final form = FormData.fromMap({'archivo': MultipartFile.fromBytes(bytes, filename: 'foto.jpg')});
        return Map<String, dynamic>.from((await _d.post('/prendas/analizar', data: form)).data);
      });

  Future<void> subirImagen(int prendaId, String angulo, Uint8List bytes) => _llamar(() async {
        final form = FormData.fromMap({
          'angulo': angulo,
          'archivo': MultipartFile.fromBytes(bytes, filename: '$angulo.jpg'),
        });
        await _d.post('/prendas/$prendaId/imagenes', data: form);
      });

  Future<void> borrarImagen(int prendaId, int imagenId) =>
      _llamar(() => _d.delete('/prendas/$prendaId/imagenes/$imagenId'));

  Future<List<Uso>> historialPrenda(int id) => _llamar(() async =>
      ((await _d.get('/prendas/$id/historial')).data as List).map((e) => Uso.fromJson(Map<String, dynamic>.from(e))).toList());

  // ---------- Outfits, usos y planificación ----------
  Future<List<Outfit>> outfits() async {
    final d = await _getConCache('/outfits');
    return (d as List).map((e) => Outfit.fromJson(Map<String, dynamic>.from(e))).toList();
  }

  Future<Outfit> guardarOutfit(Map<String, dynamic> datos, {int? id}) => _llamar(() async => Outfit.fromJson(
      (id == null ? await _d.post('/outfits', data: datos) : await _d.patch('/outfits/$id', data: datos)).data));

  Future<void> borrarOutfit(int id) => _llamar(() => _d.delete('/outfits/$id'));

  Future<void> usarOutfit(int id, {DateTime? fecha}) =>
      _llamar(() => _d.post('/outfits/$id/usar', data: {'fecha': fecha == null ? null : fechaIso(fecha)}));

  Future<List<Uso>> usos({DateTime? desde, DateTime? hasta}) async {
    final d = await _getConCache('/usos', query: {
      if (desde != null) 'desde': fechaIso(desde),
      if (hasta != null) 'hasta': fechaIso(hasta),
    }, clave: 'usos:${desde ?? ''}');
    return (d as List).map((e) => Uso.fromJson(Map<String, dynamic>.from(e))).toList();
  }

  Future<void> registrarUso(DateTime fecha, List<int> prendas, {int? outfitId}) => _llamar(() =>
      _d.post('/usos', data: {'fecha': fechaIso(fecha), 'prendas_ids': prendas, 'outfit_id': outfitId}));

  Future<void> borrarUso(int id) => _llamar(() => _d.delete('/usos/$id'));

  Future<List<Map<String, dynamic>>> planificaciones() => _llamar(() async =>
      ((await _d.get('/planificaciones', queryParameters: {'desde': fechaIso(DateTime.now())})).data as List)
          .map((e) => Map<String, dynamic>.from(e))
          .toList());

  Future<void> planificar(DateTime fecha, int outfitId) =>
      _llamar(() => _d.post('/planificaciones', data: {'fecha': fechaIso(fecha), 'outfit_id': outfitId}));

  Future<void> borrarPlanificacion(int id) => _llamar(() => _d.delete('/planificaciones/$id'));

  Future<Map<String, dynamic>> estadisticas() async =>
      Map<String, dynamic>.from(await _getConCache('/estadisticas/closet'));

  // ---------- Recomendaciones ----------
  Future<(Map<String, dynamic>, List<Recomendacion>)> recomendar(Map<String, dynamic> datos) =>
      _llamar(() async {
        final r = (await _d.post('/recomendaciones/outfits', data: datos)).data;
        return (
          Map<String, dynamic>.from(r['clima'] ?? {}),
          (r['recomendaciones'] as List).map((e) => Recomendacion.fromJson(Map<String, dynamic>.from(e))).toList()
        );
      });

  Future<List<Map<String, dynamic>>> queCombina(int prendaId) => _llamar(() async =>
      ((await _d.get('/recomendaciones/combina/$prendaId')).data['sugerencias'] as List)
          .map((e) => Map<String, dynamic>.from(e))
          .toList());

  Future<void> feedback(int recId, int valor) =>
      _llamar(() => _d.post('/recomendaciones/$recId/feedback', data: {'valoracion': valor}));

  Future<Outfit> guardarRecomendacion(int recId, String nombre) => _llamar(() async =>
      Outfit.fromJson((await _d.post('/recomendaciones/$recId/guardar', data: {'nombre': nombre})).data));

  // ---------- Viajes ----------
  Future<List<Viaje>> viajes() async {
    final d = await _getConCache('/viajes');
    return (d as List).map((e) => Viaje.fromJson(Map<String, dynamic>.from(e))).toList();
  }

  Future<Viaje> viaje(int id) => _llamar(() async => Viaje.fromJson((await _d.get('/viajes/$id')).data));

  Future<Viaje> crearViaje(Map<String, dynamic> datos) =>
      _llamar(() async => Viaje.fromJson((await _d.post('/viajes', data: datos)).data));

  Future<Viaje> editarViaje(int id, Map<String, dynamic> datos) =>
      _llamar(() async => Viaje.fromJson((await _d.patch('/viajes/$id', data: datos)).data));

  Future<void> borrarViaje(int id) => _llamar(() => _d.delete('/viajes/$id'));

  Future<Viaje> definirCantidades(int id, Map<String, int> cantidades) => _llamar(() async => Viaje.fromJson(
      (await _d.put('/viajes/$id/cantidades',
              data: cantidades.entries.map((e) => {'clave': e.key, 'cantidad': e.value}).toList()))
          .data));

  Future<Viaje> recomendarMaleta(int id) =>
      _llamar(() async => Viaje.fromJson((await _d.post('/viajes/$id/maleta/recomendar')).data));

  Future<Viaje> seleccionManual(int id, List<Map<String, dynamic>> prendas) => _llamar(
      () async => Viaje.fromJson((await _d.put('/viajes/$id/prendas', data: {'prendas': prendas})).data));

  Future<Map<String, dynamic>> outfitsPosibles(int id) =>
      _llamar(() async => Map<String, dynamic>.from((await _d.get('/viajes/$id/outfits-posibles')).data));

  Future<Viaje> asignarOutfits(int id, List<ViajeOutfit> outfits) => _llamar(() async => Viaje.fromJson(
      (await _d.put('/viajes/$id/outfits', data: {'outfits': outfits.map((o) => o.toJson()).toList()})).data));

  Future<Viaje> empaque(int id, {Map<int, bool>? prendas, List<Map<String, dynamic>>? accesorios}) =>
      _llamar(() async => Viaje.fromJson((await _d.patch('/viajes/$id/empaque', data: {
            'prendas': {for (final e in (prendas ?? {}).entries) '${e.key}': e.value},
            if (accesorios != null) 'accesorios': accesorios,
          }))
              .data));

  /// RF-47: descarga el PDF con la lista de empaque y los outfits del viaje.
  Future<Uint8List> exportarViajePdf(int id) => _llamar(() async {
        final r = await _d.get<List<int>>('/viajes/$id/exportar.pdf', options: Options(responseType: ResponseType.bytes));
        return Uint8List.fromList(r.data!);
      });

  Future<Viaje> duplicarViaje(int id) =>
      _llamar(() async => Viaje.fromJson((await _d.post('/viajes/$id/duplicar')).data));

  Future<Viaje> finalizarViaje(int id, {List<int>? usadas}) => _llamar(() async =>
      Viaje.fromJson((await _d.post('/viajes/$id/finalizar', data: {'prendas_usadas_ids': usadas})).data));

  Future<Viaje> refrescarClima(int id) =>
      _llamar(() async => Viaje.fromJson((await _d.post('/viajes/$id/clima')).data));
}
