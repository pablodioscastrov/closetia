import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../estado/providers.dart';
import '../widgets/comunes.dart';
import 'prenda_detalle.dart';

const _coloresNombre = {
  'negro': Color(0xFF141414), 'blanco': Color(0xFFF2F2F2), 'gris': Color(0xFF808080), 'gris claro': Color(0xFFC3C3C3),
  'gris oscuro': Color(0xFF464646), 'beige': Color(0xFFDCC8A5), 'crema': Color(0xFFF5EBD2), 'café': Color(0xFF6E4628),
  'camel': Color(0xFFBE8C50), 'rojo': Color(0xFFC81E28), 'vinotinto': Color(0xFF6E1428), 'rosado': Color(0xFFF096B4),
  'fucsia': Color(0xFFDC288C), 'naranja': Color(0xFFF0821E), 'amarillo': Color(0xFFF5D728), 'mostaza': Color(0xFFC8A028),
  'verde': Color(0xFF28963C), 'verde oliva': Color(0xFF6E7332), 'verde militar': Color(0xFF4B5537),
  'verde menta': Color(0xFFA0DCBE), 'turquesa': Color(0xFF28BEBE), 'azul claro': Color(0xFF8CBEE6), 'azul': Color(0xFF2850C8),
  'azul rey': Color(0xFF1E3CAA), 'azul marino': Color(0xFF19234B), 'azul denim': Color(0xFF506E96), 'morado': Color(0xFF6E3296),
  'lila': Color(0xFFBEA0DC),
};

/// Estadísticas del closet (RF-17).
class PantallaEstadisticas extends ConsumerWidget {
  const PantallaEstadisticas({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final est = ref.watch(estadisticasProvider);
    return Scaffold(
      appBar: AppBar(title: const Text('Estadísticas')),
      body: est.when(
        loading: () => const Center(child: CircularProgressIndicator()),
        error: (e, _) => VistaError(error: e, reintentar: () => ref.invalidate(estadisticasProvider)),
        data: (d) {
          final t = Theme.of(context);
          Widget kpi(String titulo, String valor, IconData icono) => Expanded(
                child: Card(
                  child: Padding(
                    padding: const EdgeInsets.all(12),
                    child: Column(children: [
                      Icon(icono, color: t.colorScheme.primary),
                      const SizedBox(height: 4),
                      Text(valor, style: t.textTheme.titleLarge),
                      Text(titulo, style: t.textTheme.bodySmall, textAlign: TextAlign.center),
                    ]),
                  ),
                ),
              );
          Widget barras(String titulo, Map<String, dynamic> datos, {bool colorear = false}) {
            if (datos.isEmpty) return const SizedBox.shrink();
            final maximo = datos.values.map((v) => (v as num).toDouble()).reduce((a, b) => a > b ? a : b);
            return Card(
              child: Padding(
                padding: const EdgeInsets.all(12),
                child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                  Text(titulo, style: t.textTheme.titleMedium),
                  const SizedBox(height: 8),
                  for (final e in datos.entries)
                    Padding(
                      padding: const EdgeInsets.symmetric(vertical: 3),
                      child: Row(children: [
                        SizedBox(width: 110, child: Text(e.key, maxLines: 1, overflow: TextOverflow.ellipsis)),
                        Expanded(
                          child: ClipRRect(
                            borderRadius: BorderRadius.circular(4),
                            child: LinearProgressIndicator(
                              value: (e.value as num) / maximo,
                              minHeight: 14,
                              color: colorear ? (_coloresNombre[e.key] ?? t.colorScheme.primary) : t.colorScheme.primary,
                              backgroundColor: t.colorScheme.surfaceContainerHighest,
                            ),
                          ),
                        ),
                        SizedBox(width: 32, child: Text('${e.value}', textAlign: TextAlign.end)),
                      ]),
                    ),
                ]),
              ),
            );
          }

          Widget lista(String titulo, List items, String Function(Map) sub) => Card(
                child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                  Padding(padding: const EdgeInsets.fromLTRB(12, 12, 12, 0), child: Text(titulo, style: t.textTheme.titleMedium)),
                  if (items.isEmpty) const Padding(padding: EdgeInsets.all(12), child: Text('Sin datos todavía.')),
                  for (final i in items.take(5))
                    ListTile(
                      dense: true,
                      title: Text(i['nombre']),
                      subtitle: Text(sub(i)),
                      onTap: () => Navigator.push(context, MaterialPageRoute(builder: (_) => PantallaPrendaDetalle(prendaId: i['id']))),
                    ),
                ]),
              );

          return RefreshIndicator(
            onRefresh: () async => ref.invalidate(estadisticasProvider),
            child: ListView(padding: const EdgeInsets.all(12), children: [
              Row(children: [
                kpi('Prendas', '${d['total_prendas']}', Icons.checkroom),
                kpi('Favoritas', '${d['favoritas']}', Icons.favorite_border),
                kpi('En lavandería', '${d['en_lavanderia']}', Icons.local_laundry_service_outlined),
              ]),
              if ((d['valor_total'] ?? 0) > 0)
                Card(
                  child: ListTile(
                    leading: const Icon(Icons.payments_outlined),
                    title: Text('\$ ${(d['valor_total'] as num).toStringAsFixed(0)}'),
                    subtitle: const Text('Valor registrado de tu closet'),
                  ),
                ),
              lista('Más usadas', d['mas_usadas'] as List, (i) => '${i['veces_usada']} usos'),
              lista('Menos usadas', d['menos_usadas'] as List,
                  (i) => i['veces_usada'] == 0 ? 'Nunca usada' : '${i['veces_usada']} usos'),
              lista('Prendas olvidadas (sin uso en 90 días)', d['olvidadas'] as List,
                  (i) => i['ultimo_uso'] == null ? 'Nunca usada: ¿donarla o venderla?' : 'Último uso: ${i['ultimo_uso']}'),
              lista('Costo por uso (de menor a mayor)', d['costo_por_uso'] as List,
                  (i) => '\$ ${(i['costo_por_uso'] as num).toStringAsFixed(0)} por uso'),
              barras('Por categoría', Map<String, dynamic>.from(d['por_categoria'])),
              barras('Por color', Map<String, dynamic>.from(d['por_color']), colorear: true),
            ]),
          );
        },
      ),
    );
  }
}
