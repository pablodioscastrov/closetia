import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../api/modelos.dart';
import '../estado/providers.dart';
import '../widgets/comunes.dart';
import 'recomendaciones.dart' show ocasiones;

/// Outfits guardados (RF-19 a RF-21).
class PantallaOutfits extends ConsumerWidget {
  const PantallaOutfits({super.key});

  Future<void> _crear(BuildContext context, WidgetRef ref, {Outfit? outfit}) async {
    final ok = await Navigator.push<bool>(context, MaterialPageRoute(builder: (_) => PantallaCreadorOutfit(outfit: outfit)));
    if (ok == true) ref.invalidate(outfitsProvider);
  }

  Future<void> _accion(BuildContext context, WidgetRef ref, Outfit o, String accion) async {
    final repo = ref.read(repoProvider);
    try {
      switch (accion) {
        case 'usar':
          await repo.usarOutfit(o.id);
          refrescarCloset(ref);
          if (context.mounted) mostrarMensaje(context, 'Outfit marcado como usado hoy');
        case 'planificar':
          final f = await showDatePicker(
            context: context,
            firstDate: DateTime.now(),
            lastDate: DateTime.now().add(const Duration(days: 365)),
            helpText: '¿Qué día lo usarás?',
          );
          if (f == null) return;
          await repo.planificar(f, o.id);
          if (context.mounted) mostrarMensaje(context, 'Planificado para el ${fechaCorta(f)}');
        case 'editar':
          if (context.mounted) await _crear(context, ref, outfit: o);
        case 'eliminar':
          if (!context.mounted || !await confirmar(context, 'Eliminar outfit', '¿Eliminar "${o.nombre}"?', accion: 'Eliminar')) return;
          await repo.borrarOutfit(o.id);
          ref.invalidate(outfitsProvider);
      }
    } catch (e) {
      if (context.mounted) mostrarMensaje(context, e, error: true);
    }
  }

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final outfits = ref.watch(outfitsProvider);
    return Scaffold(
      appBar: AppBar(title: const Text('Mis outfits')),
      floatingActionButton: FloatingActionButton.extended(
        onPressed: () => _crear(context, ref),
        icon: const Icon(Icons.add),
        label: const Text('Crear outfit'),
      ),
      body: outfits.when(
        loading: () => const Center(child: CircularProgressIndicator()),
        error: (e, _) => VistaError(error: e, reintentar: () => ref.invalidate(outfitsProvider)),
        data: (lista) => lista.isEmpty
            ? VistaVacia(
                icono: Icons.style,
                texto: 'Aún no tienes outfits guardados.\nCrea uno o guarda una recomendación de la IA.',
                accion: FilledButton(onPressed: () => _crear(context, ref), child: const Text('Crear outfit')),
              )
            : RefreshIndicator(
                onRefresh: () async => ref.invalidate(outfitsProvider),
                child: ListView.builder(
                  padding: const EdgeInsets.fromLTRB(12, 12, 12, 96),
                  itemCount: lista.length,
                  itemBuilder: (_, i) {
                    final o = lista[i];
                    return Card(
                      child: Padding(
                        padding: const EdgeInsets.all(12),
                        child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                          Row(children: [
                            if (o.origen == 'ia') const Padding(padding: EdgeInsets.only(right: 6), child: Icon(Icons.auto_awesome, size: 18)),
                            Expanded(child: Text(o.nombre, style: Theme.of(context).textTheme.titleMedium)),
                            if (o.ocasion != null) Chip(label: Text(ocasiones[o.ocasion]?.$1 ?? o.ocasion!), visualDensity: VisualDensity.compact),
                            PopupMenuButton<String>(
                              onSelected: (v) => _accion(context, ref, o, v),
                              itemBuilder: (_) => const [
                                PopupMenuItem(value: 'usar', child: Text('Usar hoy')),
                                PopupMenuItem(value: 'planificar', child: Text('Planificar')),
                                PopupMenuItem(value: 'editar', child: Text('Editar')),
                                PopupMenuItem(value: 'eliminar', child: Text('Eliminar')),
                              ],
                            ),
                          ]),
                          const SizedBox(height: 8),
                          FilaOutfit(prendasIds: o.items.map((x) => x.prendaId).toList()),
                        ]),
                      ),
                    );
                  },
                ),
              ),
      ),
    );
  }
}

/// Creador de outfits en un lienzo con arrastrar y soltar (RF-18).
class PantallaCreadorOutfit extends ConsumerStatefulWidget {
  const PantallaCreadorOutfit({super.key, this.outfit});
  final Outfit? outfit;
  @override
  ConsumerState<PantallaCreadorOutfit> createState() => _PantallaCreadorOutfitState();
}

class _PantallaCreadorOutfitState extends ConsumerState<PantallaCreadorOutfit> {
  late final nombre = TextEditingController(text: widget.outfit?.nombre ?? '');
  late String? ocasion = widget.outfit?.ocasion;
  late List<ItemOutfit> items = [
    for (final i in widget.outfit?.items ?? <ItemOutfit>[]) ItemOutfit(i.prendaId, x: i.x, y: i.y, escala: i.escala)
  ];
  int? activo;
  double _escalaInicial = 1;
  bool guardando = false;

  static const posicionPorGrupo = {
    'accesorio': (0.2, 0.08),
    'superior': (0.5, 0.28),
    'exterior': (0.78, 0.3),
    'completo': (0.5, 0.4),
    'inferior': (0.5, 0.62),
    'calzado': (0.5, 0.88),
    'interior': (0.2, 0.6),
    'medias': (0.82, 0.86),
  };

  Future<void> _agregar() async {
    final ids = await elegirPrendas(context, iniciales: items.map((i) => i.prendaId).toList(), titulo: 'Prendas del outfit');
    if (ids == null) return;
    final mapa = await ref.read(prendasPorIdProvider.future);
    setState(() {
      items.removeWhere((i) => !ids.contains(i.prendaId));
      for (final id in ids) {
        if (items.any((i) => i.prendaId == id)) continue;
        final pos = posicionPorGrupo[mapa[id]?.categoria.grupo] ?? (0.5, 0.5);
        items.add(ItemOutfit(id, x: pos.$1, y: pos.$2));
      }
    });
  }

  Future<void> _guardar() async {
    if (items.isEmpty) {
      mostrarMensaje(context, 'Agrega al menos una prenda', error: true);
      return;
    }
    if (nombre.text.trim().isEmpty) {
      mostrarMensaje(context, 'Ponle un nombre al outfit', error: true);
      return;
    }
    setState(() => guardando = true);
    try {
      await ref.read(repoProvider).guardarOutfit({
        'nombre': nombre.text.trim(),
        'ocasion': ocasion,
        'items': items.map((i) => i.toJson()).toList(),
      }, id: widget.outfit?.id);
      if (mounted) Navigator.pop(context, true);
    } catch (e) {
      if (mounted) mostrarMensaje(context, e, error: true);
    } finally {
      if (mounted) setState(() => guardando = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final mapa = ref.watch(prendasPorIdProvider).valueOrNull ?? {};
    return Scaffold(
      appBar: AppBar(
        title: Text(widget.outfit == null ? 'Nuevo outfit' : 'Editar outfit'),
        actions: [
          TextButton(onPressed: guardando ? null : _guardar, child: const Text('Guardar')),
        ],
      ),
      body: Column(children: [
        Padding(
          padding: const EdgeInsets.fromLTRB(12, 12, 12, 4),
          child: TextField(controller: nombre, decoration: const InputDecoration(labelText: 'Nombre del outfit', isDense: true)),
        ),
        SizedBox(
          height: 48,
          child: ListView(scrollDirection: Axis.horizontal, padding: const EdgeInsets.symmetric(horizontal: 8), children: [
            for (final o in ocasiones.entries)
              Padding(
                padding: const EdgeInsets.all(4),
                child: ChoiceChip(
                  label: Text(o.value.$1),
                  selected: ocasion == o.key,
                  onSelected: (s) => setState(() => ocasion = s ? o.key : null),
                ),
              ),
          ]),
        ),
        Expanded(
          child: LayoutBuilder(builder: (context, c) {
            final lado = c.maxWidth < c.maxHeight ? c.maxWidth : c.maxHeight;
            final base = lado * 0.32;
            return Container(
              margin: const EdgeInsets.all(8),
              decoration: BoxDecoration(
                color: Theme.of(context).colorScheme.surfaceContainerHighest,
                borderRadius: BorderRadius.circular(16),
              ),
              child: items.isEmpty
                  ? const VistaVacia(icono: Icons.dashboard_customize_outlined, texto: 'Agrega prendas y acomódalas arrastrándolas.\nPellizca para cambiar el tamaño.')
                  : Stack(children: [
                      for (final (n, item) in items.indexed)
                        Positioned(
                          left: item.x * (c.maxWidth - 16) - base * item.escala / 2,
                          top: item.y * (c.maxHeight - 16) - base * item.escala / 2,
                          width: base * item.escala,
                          height: base * item.escala,
                          child: GestureDetector(
                            onTap: () => setState(() => activo = n),
                            onScaleStart: (_) {
                              activo = n;
                              _escalaInicial = item.escala;
                            },
                            onScaleUpdate: (d) => setState(() {
                              item.x = (item.x + d.focalPointDelta.dx / (c.maxWidth - 16)).clamp(0.0, 1.0);
                              item.y = (item.y + d.focalPointDelta.dy / (c.maxHeight - 16)).clamp(0.0, 1.0);
                              if (d.pointerCount > 1) item.escala = (_escalaInicial * d.scale).clamp(0.4, 3.0);
                            }),
                            child: Container(
                              decoration: BoxDecoration(
                                border: activo == n ? Border.all(color: Theme.of(context).colorScheme.primary, width: 2) : null,
                                borderRadius: BorderRadius.circular(8),
                              ),
                              child: mapa[item.prendaId] == null
                                  ? const Icon(Icons.checkroom)
                                  : ImagenPrendaWidget(prenda: mapa[item.prendaId]!, variante: 'sin_fondo', fit: BoxFit.contain),
                            ),
                          ),
                        ),
                    ]),
            );
          }),
        ),
        SafeArea(
          top: false,
          child: Padding(
            padding: const EdgeInsets.all(8),
            child: Row(children: [
              Expanded(child: FilledButton.icon(onPressed: _agregar, icon: const Icon(Icons.add), label: const Text('Prendas'))),
              const SizedBox(width: 8),
              IconButton.outlined(
                tooltip: 'Quitar seleccionada',
                onPressed: activo == null || activo! >= items.length
                    ? null
                    : () => setState(() {
                          items.removeAt(activo!);
                          activo = null;
                        }),
                icon: const Icon(Icons.delete_outline),
              ),
            ]),
          ),
        ),
      ]),
    );
  }
}
