import 'package:dio/dio.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:shared_preferences/shared_preferences.dart';

/// URL por defecto. 10.0.2.2 es el "localhost" del PC visto desde el emulador de Android.
/// Para un celular real use la IP del PC en la red (p. ej. http://192.168.1.10:8000)
/// o la URL del backend desplegado. Se puede cambiar desde la pantalla de inicio de sesión.
const urlPorDefecto = String.fromEnvironment('API_URL', defaultValue: 'http://10.0.2.2:8000');

class ApiError implements Exception {
  final String mensaje;
  final int? codigo;
  ApiError(this.mensaje, [this.codigo]);
  bool get sinConexion => codigo == null;
  @override
  String toString() => mensaje;
}

/// Cliente HTTP con JWT: guarda los tokens de forma segura y renueva el
/// access token automáticamente con el refresh token (RF-02).
class ApiClient {
  ApiClient._();
  static final ApiClient instancia = ApiClient._();

  final _seguro = const FlutterSecureStorage();
  late Dio dio;
  String baseUrl = urlPorDefecto;
  String? accessToken;
  String? _refreshToken;
  DateTime? _expira;
  void Function()? alCerrarSesion;

  String get api => '$baseUrl/api/v1';
  bool get autenticado => accessToken != null;
  Map<String, String> get headersAuth => accessToken == null ? {} : {'Authorization': 'Bearer $accessToken'};

  Future<void> iniciar() async {
    final prefs = await SharedPreferences.getInstance();
    baseUrl = prefs.getString('servidor') ?? urlPorDefecto;
    accessToken = await _seguro.read(key: 'access');
    _refreshToken = await _seguro.read(key: 'refresh');
    _crearDio();
  }

  void _crearDio() {
    dio = Dio(BaseOptions(
      baseUrl: api,
      connectTimeout: const Duration(seconds: 10),
      receiveTimeout: const Duration(seconds: 40),
    ));
    dio.interceptors.add(QueuedInterceptorsWrapper(
      onRequest: (opciones, handler) async {
        final esAuth = opciones.path.startsWith('/auth/');
        if (!esAuth && _refreshToken != null && (_expira == null || DateTime.now().isAfter(_expira!))) {
          await _renovar();
        }
        if (accessToken != null && !esAuth) {
          opciones.headers['Authorization'] = 'Bearer $accessToken';
        }
        handler.next(opciones);
      },
      onError: (error, handler) async {
        final req = error.requestOptions;
        final esAuth = req.path.startsWith('/auth/');
        if (error.response?.statusCode == 401 && !esAuth && _refreshToken != null && req.extra['reintento'] != true) {
          if (await _renovar() && req.data is! FormData) {
            req.extra['reintento'] = true;
            req.headers['Authorization'] = 'Bearer $accessToken';
            try {
              return handler.resolve(await dio.fetch(req));
            } on DioException catch (e) {
              return handler.next(e);
            }
          }
          if (accessToken == null) alCerrarSesion?.call();
        }
        handler.next(error);
      },
    ));
  }

  Future<void> cambiarServidor(String url) async {
    baseUrl = url.trim().replaceAll(RegExp(r'/+$'), '');
    final prefs = await SharedPreferences.getInstance();
    await prefs.setString('servidor', baseUrl);
    _crearDio();
  }

  Future<bool> _renovar() async {
    try {
      final r = await Dio(BaseOptions(baseUrl: api, connectTimeout: const Duration(seconds: 10)))
          .post('/auth/refresh', data: {'refresh_token': _refreshToken});
      await guardarTokens(Map<String, dynamic>.from(r.data));
      return true;
    } on DioException catch (e) {
      if (e.response?.statusCode == 401) await borrarTokens();
      return false;
    }
  }

  Future<void> guardarTokens(Map<String, dynamic> t) async {
    accessToken = t['access_token'];
    _refreshToken = t['refresh_token'];
    final segundos = (t['expira_en'] as num?)?.toInt() ?? 1800;
    _expira = DateTime.now().add(Duration(seconds: segundos - 60));
    await _seguro.write(key: 'access', value: accessToken);
    await _seguro.write(key: 'refresh', value: _refreshToken);
  }

  Future<void> borrarTokens() async {
    accessToken = null;
    _refreshToken = null;
    _expira = null;
    await _seguro.deleteAll();
  }

  String urlImagen(int imagenId, {String variante = 'miniatura'}) => '$api/imagenes/$imagenId?variante=$variante';

  /// Convierte errores de Dio en mensajes legibles en español.
  static ApiError error(Object e) {
    if (e is DioException) {
      final datos = e.response?.data;
      if (e.response == null) {
        return ApiError('No hay conexión con el servidor. Revisa tu internet o la dirección del servidor.');
      }
      var mensaje = 'Error ${e.response!.statusCode}';
      if (datos is Map && datos['detail'] != null) {
        final d = datos['detail'];
        if (d is String) {
          mensaje = d;
        } else if (d is List && d.isNotEmpty) {
          mensaje = d.map((x) => (x is Map ? x['msg'] : x).toString().replaceFirst('Value error, ', '')).join('\n');
        }
      }
      return ApiError(mensaje, e.response!.statusCode);
    }
    return ApiError(e.toString());
  }
}
