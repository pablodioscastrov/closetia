import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../api/modelos.dart';
import '../estado/providers.dart';
import '../widgets/comunes.dart';

/// Calendario de uso (RF-14 a RF-16) y outfits planificados (RF-21).
class PantallaHistorial extends ConsumerStatefulWidget {
  const PantallaHistorial({super.key});
  @override
  ConsumerState<PantallaHistorial> createState() => _PantallaHistorialState();
}

class _PantallaHistorialState extends ConsumerState<PantallaHistorial> {
  DateTime mes = DateTime(DateTime.now().year, DateTime.now().month);
  DateTime? diaSeleccionado = DateTime.now();
  List<Uso> usos = [];
  List<Map<String, dynamic>> planes = [];
  bool cargando = true;
  Object? error;

  @override
  void initState() {
    super.initState();
    _cargar();
  }

  Future<void> _cargar() async {
    setState(() => cargando = true);
    final repo = ref.read(repoProvider);
    try {
      final fin = DateTime(mes.year, mes.month + 1, 0);
      final u = await repo.usos(desde: mes, hasta: fin);
      List<Map<String, dynamic>> p = [];
      try {
        p = await repo.planificaciones();
      } catch (_) {}
      if (!mounted) return;
      setState(() {
        usos = u;
        planes = p;
        error = null;
      });
    } catch (e) {
      if (mounted) setState(() => error = e);
    } finally {
      if (mounted) setState(() => cargando = false);
    }
  }

  bool _mismoDia(DateTime a, DateTime b) => a.year == b.year && a.month == b.month && a.day == b.day;

  Future<void> _registrar() async {
    final fecha = await showDatePicker(
      context: context,
      initialDate: diaSeleccionado ?? DateTime.now(),
      firstDate: DateTime(2020),
      lastDate: DateTime.now(),
      helpText: '¿Qué día?',
    );
    if (fecha == null || !mounted) return;
    final ids = await elegirPrendas(context, titulo: '¿Qué te pusiste el ${fechaCorta(fecha)}?');
    if (ids == null || ids.isEmpty) return;
    try {
      await ref.read(repoProvider).registrarUso(fecha, ids);
      refrescarCloset(ref);
      setState(() {
        mes = DateTime(fecha.year, fecha.month);
        diaSeleccionado = fecha;
      });
      await _cargar();
    } catch (e) {
      if (mounted) mostrarMensaje(context, e, error: true);
    }
  }

  @override
  Widget build(BuildContext context) {
    final t = Theme.of(context);
    final diasMes = DateTime(mes.year, mes.month + 1, 0).day;
    final desfase = DateTime(mes.year, mes.month, 1).weekday - 1; // lunes = 0
    final usosDelDia = diaSeleccionado == null ? <Uso>[] : usos.where((u) => _mismoDia(u.fecha, diaSeleccionado!)).toList();
    final outfits = ref.watch(outfitsProvider).valueOrNull ?? [];
    return Scaffold(
      appBar: AppBar(title: const Text('Historial de uso')),
      floatingActionButton: FloatingActionButton.extended(
        onPressed: _registrar,
        icon: const Icon(Icons.edit_calendar),
        label: const Text('Registrar uso'),
      ),
      body: error != null
          ? VistaError(error: error!, reintentar: _cargar)
          : RefreshIndicator(
              onRefresh: _cargar,
              child: ListView(padding: const EdgeInsets.fromLTRB(12, 8, 12, 96), children: [
                Row(children: [
                  IconButton(
                    onPressed: () {
                      mes = DateTime(mes.year, mes.month - 1);
                      _cargar();
                    },
                    icon: const Icon(Icons.chevron_left),
                  ),
                  Expanded(
                    child: Text('${meses[mes.month - 1].toUpperCase()} ${mes.year}',
                        textAlign: TextAlign.center, style: t.textTheme.titleMedium),
                  ),
                  IconButton(
                    onPressed: () {
                      mes = DateTime(mes.year, mes.month + 1);
                      _cargar();
                    },
                    icon: const Icon(Icons.chevron_right),
                  ),
                ]),
                Row(children: [
                  for (final d in ['L', 'M', 'X', 'J', 'V', 'S', 'D'])
                    Expanded(child: Center(child: Text(d, style: t.textTheme.labelSmall))),
                ]),
                const SizedBox(height: 4),
                GridView.count(
                  crossAxisCount: 7,
                  shrinkWrap: true,
                  physics: const NeverScrollableScrollPhysics(),
                  children: [
                    for (var i = 0; i < desfase; i++) const SizedBox.shrink(),
                    for (var d = 1; d <= diasMes; d++)
                      Builder(builder: (_) {
                        final fecha = DateTime(mes.year, mes.month, d);
                        final n = usos.where((u) => _mismoDia(u.fecha, fecha)).length;
                        final sel = diaSeleccionado != null && _mismoDia(fecha, diaSeleccionado!);
                        final hoy = _mismoDia(fecha, DateTime.now());
                        return InkWell(
                          borderRadius: BorderRadius.circular(20),
                          onTap: () => setState(() => diaSeleccionado = fecha),
                          child: Container(
                            margin: const EdgeInsets.all(3),
                            decoration: BoxDecoration(
                              shape: BoxShape.circle,
                              color: sel ? t.colorScheme.primary : (n > 0 ? t.colorScheme.primaryContainer : null),
                              border: hoy ? Border.all(color: t.colorScheme.primary) : null,
                            ),
                            alignment: Alignment.center,
                            child: Text('$d', style: TextStyle(color: sel ? t.colorScheme.onPrimary : null)),
                          ),
                        );
                      }),
                  ],
                ),
                if (cargando) const LinearProgressIndicator(),
                const SizedBox(height: 8),
                if (diaSeleccionado != null) ...[
                  Text(fechaCorta(diaSeleccionado!), style: t.textTheme.titleMedium),
                  if (usosDelDia.isEmpty) const Padding(padding: EdgeInsets.all(8), child: Text('Sin registros este día.')),
                  for (final u in usosDelDia)
                    Card(
                      child: Padding(
                        padding: const EdgeInsets.all(8),
                        child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                          Row(children: [
                            Icon(u.viajeId != null ? Icons.luggage : Icons.checkroom, size: 18),
                            const SizedBox(width: 6),
                            Expanded(child: Text(u.viajeId != null ? 'Durante un viaje' : '${u.prendasIds.length} prendas')),
                            IconButton(
                              icon: const Icon(Icons.delete_outline),
                              onPressed: () async {
                                await ref.read(repoProvider).borrarUso(u.id);
                                refrescarCloset(ref);
                                _cargar();
                              },
                            ),
                          ]),
                          FilaOutfit(prendasIds: u.prendasIds, alto: 64),
                        ]),
                      ),
                    ),
                ],
                const Divider(height: 32),
                Text('Planificados', style: t.textTheme.titleMedium),
                if (planes.isEmpty)
                  const Padding(padding: EdgeInsets.all(8), child: Text('Planifica outfits desde la pestaña Outfits.')),
                for (final p in planes)
                  Builder(builder: (_) {
                    final o = outfits.where((x) => x.id == p['outfit_id']).firstOrNull;
                    return Card(
                      child: ListTile(
                        title: Text(o?.nombre ?? 'Outfit'),
                        subtitle: Text(fechaCorta(DateTime.parse(p['fecha']))),
                        trailing: IconButton(
                          icon: const Icon(Icons.close),
                          onPressed: () async {
                            await ref.read(repoProvider).borrarPlanificacion(p['id']);
                            _cargar();
                          },
                        ),
                        onTap: o == null
                            ? null
                            : () => showModalBottomSheet(
                                  context: context,
                                  builder: (_) => Padding(
                                    padding: const EdgeInsets.all(16),
                                    child: FilaOutfit(prendasIds: o.items.map((i) => i.prendaId).toList(), alto: 110),
                                  ),
                                ),
                      ),
                    );
                  }),
              ]),
            ),
    );
  }
}
