import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../api/modelos.dart';
import '../estado/providers.dart';
import '../widgets/comunes.dart';

const ocasiones = {
  'casual': ('Casual', Icons.weekend_outlined),
  'trabajo': ('Trabajo', Icons.work_outline),
  'deporte': ('Deporte', Icons.fitness_center),
  'fiesta': ('Fiesta', Icons.celebration_outlined),
  'formal': ('Formal', Icons.business_center_outlined),
};

/// Outfit del día y recomendaciones con IA (RF-22 a RF-27).
class PantallaRecomendaciones extends ConsumerStatefulWidget {
  const PantallaRecomendaciones({super.key, this.prendaBaseId});
  final int? prendaBaseId;
  @override
  ConsumerState<PantallaRecomendaciones> createState() => _PantallaRecomendacionesState();
}

class _PantallaRecomendacionesState extends ConsumerState<PantallaRecomendaciones> {
  String ocasion = 'casual';
  bool mezclar = false, cargando = false;
  Map<String, dynamic>? clima;
  List<Recomendacion> recs = [];
  final Map<int, int> votos = {};
  String? mensaje;

  @override
  void initState() {
    super.initState();
    if (widget.prendaBaseId != null) WidgetsBinding.instance.addPostFrameCallback((_) => _generar());
  }

  Future<void> _generar() async {
    setState(() {
      cargando = true;
      mensaje = null;
    });
    try {
      final (c, r) = await ref.read(repoProvider).recomendar({
        'ocasion': ocasion,
        'permitir_mezclar': mezclar,
        'prenda_base_id': widget.prendaBaseId,
        'usar_clima': true,
        'cantidad': 3,
      });
      if (!mounted) return;
      setState(() {
        clima = c;
        recs = r;
        votos.clear();
        if (r.isEmpty) mensaje = 'No encontramos combinaciones para esta ocasión. Prueba a permitir mezclar usos o agrega más prendas.';
      });
    } catch (e) {
      if (mounted) setState(() => mensaje = e.toString());
    } finally {
      if (mounted) setState(() => cargando = false);
    }
  }

  Future<void> _votar(Recomendacion r, int valor) async {
    setState(() => votos[r.id] = valor);
    try {
      await ref.read(repoProvider).feedback(r.id, valor);
    } catch (e) {
      if (mounted) mostrarMensaje(context, e, error: true);
    }
  }

  Future<void> _guardar(Recomendacion r) async {
    final ctrl = TextEditingController(text: 'Outfit ${ocasiones[ocasion]!.$1.toLowerCase()}');
    final nombre = await showDialog<String>(
      context: context,
      builder: (c) => AlertDialog(
        title: const Text('Guardar outfit'),
        content: TextField(controller: ctrl, autofocus: true),
        actions: [
          TextButton(onPressed: () => Navigator.pop(c), child: const Text('Cancelar')),
          FilledButton(onPressed: () => Navigator.pop(c, ctrl.text.trim()), child: const Text('Guardar')),
        ],
      ),
    );
    if (nombre == null || nombre.isEmpty) return;
    try {
      await ref.read(repoProvider).guardarRecomendacion(r.id, nombre);
      ref.invalidate(outfitsProvider);
      if (mounted) mostrarMensaje(context, 'Outfit guardado');
    } catch (e) {
      if (mounted) mostrarMensaje(context, e, error: true);
    }
  }

  Future<void> _usarHoy(Recomendacion r) async {
    try {
      await ref.read(repoProvider).registrarUso(DateTime.now(), r.prendasIds);
      if (votos[r.id] == null) await _votar(r, 1);
      refrescarCloset(ref);
      if (mounted) mostrarMensaje(context, '¡Listo! Registramos este outfit como usado hoy');
    } catch (e) {
      if (mounted) mostrarMensaje(context, e, error: true);
    }
  }

  @override
  Widget build(BuildContext context) {
    final t = Theme.of(context);
    final mapa = ref.watch(prendasPorIdProvider).valueOrNull ?? {};
    final base = widget.prendaBaseId == null ? null : mapa[widget.prendaBaseId];
    return Scaffold(
      appBar: AppBar(title: Text(base == null ? 'Para hoy' : 'Outfits con ${base.nombre}')),
      body: ListView(padding: const EdgeInsets.all(16), children: [
        Text('¿Para qué ocasión?', style: t.textTheme.titleMedium),
        const SizedBox(height: 8),
        Wrap(spacing: 8, runSpacing: 8, children: [
          for (final o in ocasiones.entries)
            ChoiceChip(
              avatar: Icon(o.value.$2, size: 18),
              label: Text(o.value.$1),
              selected: ocasion == o.key,
              onSelected: (_) => setState(() => ocasion = o.key),
            ),
        ]),
        SwitchListTile(
          contentPadding: EdgeInsets.zero,
          title: const Text('Permitir mezclar usos'),
          subtitle: const Text('Por ejemplo, usar prendas de gimnasio en un outfit casual'),
          value: mezclar,
          onChanged: (v) => setState(() => mezclar = v),
        ),
        FilledButton.icon(
          onPressed: cargando ? null : _generar,
          icon: cargando
              ? const SizedBox(width: 18, height: 18, child: CircularProgressIndicator(strokeWidth: 2))
              : const Icon(Icons.auto_awesome),
          label: const Text('Recomendar outfits'),
          style: FilledButton.styleFrom(padding: const EdgeInsets.all(14)),
        ),
        if (clima != null && clima!['temperatura'] != null)
          Padding(
            padding: const EdgeInsets.only(top: 12),
            child: Row(children: [
              Icon(clima!['lluvia'] == true ? Icons.umbrella : Icons.wb_sunny_outlined),
              const SizedBox(width: 8),
              Text('${clima!['ciudad'] ?? ''}: ${(clima!['temperatura'] as num).toStringAsFixed(0)} °C'
                  '${clima!['lluvia'] == true ? ' con lluvia' : ''}'),
            ]),
          ),
        if (clima != null && clima!['temperatura'] == null)
          const Padding(
            padding: EdgeInsets.only(top: 12),
            child: Text('Sin datos del clima (agrega tu ciudad en el perfil).'),
          ),
        if (mensaje != null) Padding(padding: const EdgeInsets.only(top: 16), child: Text(mensaje!)),
        const SizedBox(height: 8),
        for (final r in recs)
          Card(
            margin: const EdgeInsets.only(top: 12),
            child: Padding(
              padding: const EdgeInsets.all(12),
              child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                FilaOutfit(prendasIds: r.prendasIds, alto: 96),
                const SizedBox(height: 8),
                Text(r.prendasIds.map((i) => mapa[i]?.nombre ?? '?').join(' + '), style: const TextStyle(fontWeight: FontWeight.w600)),
                const SizedBox(height: 6),
                for (final e in r.explicacion)
                  Padding(
                    padding: const EdgeInsets.only(bottom: 2),
                    child: Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
                      const Text('•  '),
                      Expanded(child: Text(e, style: t.textTheme.bodySmall)),
                    ]),
                  ),
                if (r.motor == 'contingencia')
                  Text('Modo básico: el servicio de IA no respondió.', style: TextStyle(color: t.colorScheme.error, fontSize: 12)),
                Row(children: [
                  IconButton(
                    tooltip: 'Me gusta',
                    icon: Icon(votos[r.id] == 1 ? Icons.thumb_up : Icons.thumb_up_outlined),
                    onPressed: () => _votar(r, 1),
                  ),
                  IconButton(
                    tooltip: 'No me gusta',
                    icon: Icon(votos[r.id] == -1 ? Icons.thumb_down : Icons.thumb_down_outlined),
                    onPressed: () => _votar(r, -1),
                  ),
                  const Spacer(),
                  TextButton(onPressed: () => _guardar(r), child: const Text('Guardar')),
                  FilledButton.tonal(onPressed: () => _usarHoy(r), child: const Text('Usar hoy')),
                ]),
              ]),
            ),
          ),
      ]),
    );
  }
}
