import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../estado/providers.dart';
import 'closet.dart';
import 'historial.dart';
import 'outfits.dart';
import 'recomendaciones.dart';
import 'viajes.dart';

class PantallaInicio extends ConsumerStatefulWidget {
  const PantallaInicio({super.key});
  @override
  ConsumerState<PantallaInicio> createState() => _PantallaInicioState();
}

class _PantallaInicioState extends ConsumerState<PantallaInicio> {
  int indice = 0;

  @override
  void initState() {
    super.initState();
    // Al entrar con una sesión nueva se descartan los datos en memoria de la sesión anterior.
    Future.microtask(() {
      for (final p in [perfilProvider, prendasProvider, outfitsProvider, viajesProvider, estadisticasProvider, etiquetasProvider]) {
        ref.invalidate(p);
      }
    });
  }

  @override
  Widget build(BuildContext context) {
    const paginas = [PantallaCloset(), PantallaOutfits(), PantallaRecomendaciones(), PantallaHistorial(), PantallaViajes()];
    return Scaffold(
      body: IndexedStack(index: indice, children: paginas),
      bottomNavigationBar: NavigationBar(
        selectedIndex: indice,
        onDestinationSelected: (i) => setState(() => indice = i),
        destinations: const [
          NavigationDestination(icon: Icon(Icons.checkroom_outlined), selectedIcon: Icon(Icons.checkroom), label: 'Closet'),
          NavigationDestination(icon: Icon(Icons.style_outlined), selectedIcon: Icon(Icons.style), label: 'Outfits'),
          NavigationDestination(icon: Icon(Icons.auto_awesome_outlined), selectedIcon: Icon(Icons.auto_awesome), label: 'Para hoy'),
          NavigationDestination(icon: Icon(Icons.calendar_month_outlined), selectedIcon: Icon(Icons.calendar_month), label: 'Historial'),
          NavigationDestination(icon: Icon(Icons.luggage_outlined), selectedIcon: Icon(Icons.luggage), label: 'Viajes'),
        ],
      ),
    );
  }
}
