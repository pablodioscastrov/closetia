import 'package:flutter/foundation.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../api/api_client.dart';
import '../api/modelos.dart';
import '../api/repositorio.dart';

final repoProvider = Provider<Repositorio>((ref) => Repositorio(ApiClient.instancia));

/// Estado de la sesión.
class Sesion extends ChangeNotifier {
  Sesion(this.repo) {
    ApiClient.instancia.alCerrarSesion = () => notifyListeners();
  }
  final Repositorio repo;
  bool get autenticado => ApiClient.instancia.autenticado;

  Future<void> login(String correo, String clave) async {
    await repo.login(correo, clave);
    notifyListeners();
  }

  Future<void> registro(Map<String, dynamic> datos) async {
    await repo.registro(datos);
    notifyListeners();
  }

  Future<void> logout() async {
    await repo.logout();
    notifyListeners();
  }

  Future<void> eliminarCuenta() async {
    await repo.eliminarCuenta();
    notifyListeners();
  }
}

final sesionProvider = ChangeNotifierProvider<Sesion>((ref) => Sesion(ref.watch(repoProvider)));

final perfilProvider = FutureProvider<Usuario>((ref) => ref.watch(repoProvider).perfil());
final categoriasProvider = FutureProvider<List<Categoria>>((ref) => ref.watch(repoProvider).categorias());
final etiquetasProvider = FutureProvider<List<EtiquetaUso>>((ref) => ref.watch(repoProvider).etiquetasUso());

/// Todas las prendas (no archivadas), usadas para mapear ids a prendas en outfits y viajes.
final prendasProvider = FutureProvider<List<Prenda>>((ref) => ref.watch(repoProvider).prendas());
final prendasPorIdProvider = FutureProvider<Map<int, Prenda>>((ref) async {
  final lista = await ref.watch(prendasProvider.future);
  return {for (final p in lista) p.id: p};
});

final outfitsProvider = FutureProvider<List<Outfit>>((ref) => ref.watch(repoProvider).outfits());
final viajesProvider = FutureProvider<List<Viaje>>((ref) => ref.watch(repoProvider).viajes());
final estadisticasProvider = FutureProvider<Map<String, dynamic>>((ref) => ref.watch(repoProvider).estadisticas());

/// Refresca todo lo que depende de las prendas o de su uso.
void refrescarCloset(WidgetRef ref) {
  ref.invalidate(prendasProvider);
  ref.invalidate(estadisticasProvider);
}
