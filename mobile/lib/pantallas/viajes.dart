import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../api/modelos.dart';
import '../estado/providers.dart';
import '../widgets/comunes.dart';
import 'viaje_detalle.dart';

const tiposViaje = {
  'playa': ('Playa', Icons.beach_access),
  'ciudad': ('Ciudad', Icons.location_city),
  'negocios': ('Negocios', Icons.work_outline),
  'montana': ('Montaña', Icons.terrain),
  'frio': ('Frío', Icons.ac_unit),
  'deportivo': ('Deportivo', Icons.directions_run),
};

/// Lista de viajes (RF-37, RF-46).
class PantallaViajes extends ConsumerWidget {
  const PantallaViajes({super.key});

  Future<void> _nuevo(BuildContext context, WidgetRef ref) async {
    final v = await Navigator.push<Viaje>(context, MaterialPageRoute(builder: (_) => const PantallaViajeForm()));
    ref.invalidate(viajesProvider);
    if (v != null && context.mounted) {
      await Navigator.push(context, MaterialPageRoute(builder: (_) => PantallaViajeDetalle(viajeId: v.id)));
      ref.invalidate(viajesProvider);
    }
  }

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final viajes = ref.watch(viajesProvider);
    return Scaffold(
      appBar: AppBar(title: const Text('Viajes')),
      floatingActionButton: FloatingActionButton.extended(
        onPressed: () => _nuevo(context, ref),
        icon: const Icon(Icons.add),
        label: const Text('Planear viaje'),
      ),
      body: viajes.when(
        loading: () => const Center(child: CircularProgressIndicator()),
        error: (e, _) => VistaError(error: e, reintentar: () => ref.invalidate(viajesProvider)),
        data: (lista) => lista.isEmpty
            ? VistaVacia(
                icono: Icons.luggage,
                texto: 'Planea un viaje y la IA te ayuda a armar una maleta cápsula con pocas prendas que combinen mucho.',
                accion: FilledButton(onPressed: () => _nuevo(context, ref), child: const Text('Planear viaje')),
              )
            : RefreshIndicator(
                onRefresh: () async => ref.invalidate(viajesProvider),
                child: ListView(padding: const EdgeInsets.fromLTRB(12, 12, 12, 96), children: [
                  for (final v in lista)
                    Card(
                      child: ListTile(
                        leading: CircleAvatar(child: Icon(tiposViaje[v.tipo]?.$2 ?? Icons.luggage)),
                        title: Text(v.nombre),
                        subtitle: Text('${v.destino} · ${fechaCorta(v.inicio)} · ${v.dias} días\n'
                            '${v.prendas.length} prendas · ${v.prendas.where((p) => p.empacada).length} empacadas'),
                        isThreeLine: true,
                        trailing: Chip(
                          label: Text({'planeado': 'Planeado', 'en_curso': 'En curso', 'finalizado': 'Finalizado'}[v.estado] ?? v.estado),
                          visualDensity: VisualDensity.compact,
                        ),
                        onTap: () async {
                          await Navigator.push(context, MaterialPageRoute(builder: (_) => PantallaViajeDetalle(viajeId: v.id)));
                          ref.invalidate(viajesProvider);
                        },
                      ),
                    ),
                ]),
              ),
      ),
    );
  }
}

/// Crear o editar los datos de un viaje (RF-37).
class PantallaViajeForm extends ConsumerStatefulWidget {
  const PantallaViajeForm({super.key, this.viaje});
  final Viaje? viaje;
  @override
  ConsumerState<PantallaViajeForm> createState() => _PantallaViajeFormState();
}

class _PantallaViajeFormState extends ConsumerState<PantallaViajeForm> {
  final _form = GlobalKey<FormState>();
  late final nombre = TextEditingController(text: widget.viaje?.nombre);
  late final destino = TextEditingController(text: widget.viaje?.destino);
  late final actividad = TextEditingController();
  late DateTimeRange? fechas = widget.viaje == null ? null : DateTimeRange(start: widget.viaje!.inicio, end: widget.viaje!.fin);
  late String tipo = widget.viaje?.tipo ?? 'ciudad';
  late String modo = widget.viaje?.modo ?? 'mixto';
  late bool lavanderia = widget.viaje?.lavanderia ?? false;
  late List<String> actividades = [...?widget.viaje?.actividades];
  bool guardando = false;

  Future<void> _elegirFechas() async {
    final r = await showDateRangePicker(
      context: context,
      firstDate: DateTime.now().subtract(const Duration(days: 30)),
      lastDate: DateTime.now().add(const Duration(days: 730)),
      initialDateRange: fechas,
      helpText: 'Fechas del viaje',
    );
    if (r != null) setState(() => fechas = r);
  }

  Future<void> _guardar() async {
    if (!_form.currentState!.validate()) return;
    if (fechas == null) {
      mostrarMensaje(context, 'Elige las fechas del viaje', error: true);
      return;
    }
    if (actividad.text.trim().isNotEmpty) actividades.add(actividad.text.trim());
    setState(() => guardando = true);
    final datos = {
      'nombre': nombre.text.trim(),
      'destino': destino.text.trim(),
      'fecha_inicio': fechaIso(fechas!.start),
      'fecha_fin': fechaIso(fechas!.end),
      'tipo': tipo,
      'modo': modo,
      'actividades': actividades,
      'lavanderia_disponible': lavanderia,
    };
    try {
      final repo = ref.read(repoProvider);
      final v = widget.viaje == null ? await repo.crearViaje(datos) : await repo.editarViaje(widget.viaje!.id, datos);
      if (mounted) Navigator.pop(context, v);
    } catch (e) {
      if (mounted) mostrarMensaje(context, e, error: true);
    } finally {
      if (mounted) setState(() => guardando = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final dias = fechas == null ? null : fechas!.end.difference(fechas!.start).inDays + 1;
    return Scaffold(
      appBar: AppBar(title: Text(widget.viaje == null ? 'Nuevo viaje' : 'Editar viaje')),
      body: Form(
        key: _form,
        child: ListView(padding: const EdgeInsets.all(16), children: [
          TextFormField(
            controller: nombre,
            decoration: const InputDecoration(labelText: 'Nombre del viaje *', hintText: 'Ej.: Vacaciones en Cartagena'),
            validator: (v) => (v ?? '').trim().isEmpty ? 'Obligatorio' : null,
          ),
          const SizedBox(height: 12),
          TextFormField(
            controller: destino,
            decoration: const InputDecoration(labelText: 'Destino (ciudad) *', helperText: 'Se usa para consultar el pronóstico del clima'),
            validator: (v) => (v ?? '').trim().isEmpty ? 'Obligatorio' : null,
          ),
          const SizedBox(height: 12),
          OutlinedButton.icon(
            onPressed: _elegirFechas,
            icon: const Icon(Icons.date_range),
            label: Text(fechas == null
                ? 'Elegir fechas'
                : '${fechaCorta(fechas!.start)} → ${fechaCorta(fechas!.end)} ($dias días, ${dias! - 1} noches)'),
          ),
          const SizedBox(height: 16),
          Text('Tipo de viaje', style: Theme.of(context).textTheme.titleSmall),
          Wrap(spacing: 6, children: [
            for (final t in tiposViaje.entries)
              ChoiceChip(
                avatar: Icon(t.value.$2, size: 18),
                label: Text(t.value.$1),
                selected: tipo == t.key,
                onSelected: (_) => setState(() => tipo = t.key),
              ),
          ]),
          const SizedBox(height: 16),
          Text('Actividades previstas', style: Theme.of(context).textTheme.titleSmall),
          Wrap(spacing: 6, children: [
            for (final a in actividades) InputChip(label: Text(a), onDeleted: () => setState(() => actividades.remove(a))),
          ]),
          TextField(
            controller: actividad,
            decoration: const InputDecoration(hintText: 'Ej.: playa, correr, cena formal (Enter para agregar)'),
            onSubmitted: (v) {
              if (v.trim().isEmpty) return;
              setState(() {
                actividades.add(v.trim());
                actividad.clear();
              });
            },
          ),
          SwitchListTile(
            contentPadding: EdgeInsets.zero,
            title: const Text('Habrá lavandería disponible'),
            subtitle: const Text('Permite llevar menos prendas'),
            value: lavanderia,
            onChanged: (v) => setState(() => lavanderia = v),
          ),
          Text('¿Cómo quieres armar la maleta?', style: Theme.of(context).textTheme.titleSmall),
          const SizedBox(height: 6),
          SegmentedButton<String>(
            segments: const [
              ButtonSegment(value: 'automatico', label: Text('IA'), icon: Icon(Icons.auto_awesome)),
              ButtonSegment(value: 'mixto', label: Text('Mixto')),
              ButtonSegment(value: 'manual', label: Text('Yo'), icon: Icon(Icons.pan_tool_alt_outlined)),
            ],
            selected: {modo},
            onSelectionChanged: (s) => setState(() => modo = s.first),
          ),
          const SizedBox(height: 4),
          Text(
            {
              'automatico': 'La IA elige todas las prendas.',
              'mixto': 'Tú fijas algunas prendas y la IA completa el resto.',
              'manual': 'Tú eliges y la app te muestra cuántos outfits salen.',
            }[modo]!,
            style: Theme.of(context).textTheme.bodySmall,
          ),
          const SizedBox(height: 20),
          FilledButton(onPressed: guardando ? null : _guardar, child: const Text('Guardar')),
        ]),
      ),
    );
  }
}
