import 'dart:io';

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:path_provider/path_provider.dart';
import 'package:share_plus/share_plus.dart';

import '../api/modelos.dart';
import '../estado/providers.dart';
import '../widgets/comunes.dart';
import 'viajes.dart';

const _momentos = {'manana': 'Mañana', 'tarde': 'Tarde', 'noche': 'Noche', 'dia': 'Todo el día'};

/// Detalle del viaje: cantidades, maleta (automática, manual o mixta), outfits por día y empaque.
class PantallaViajeDetalle extends ConsumerStatefulWidget {
  const PantallaViajeDetalle({super.key, required this.viajeId});
  final int viajeId;
  @override
  ConsumerState<PantallaViajeDetalle> createState() => _PantallaViajeDetalleState();
}

class _PantallaViajeDetalleState extends ConsumerState<PantallaViajeDetalle> {
  Viaje? v;
  Map<String, dynamic>? evaluacion;
  Object? error;
  bool trabajando = false;

  @override
  void initState() {
    super.initState();
    _cargar();
  }

  Future<void> _cargar() async {
    try {
      final viaje = await ref.read(repoProvider).viaje(widget.viajeId);
      if (!mounted) return;
      setState(() {
        v = viaje;
        error = null;
      });
      _evaluar();
    } catch (e) {
      if (mounted) setState(() => error = e);
    }
  }

  /// RF-41: outfits posibles y prendas huérfanas con la maleta actual.
  Future<void> _evaluar() async {
    if (v == null || v!.prendas.isEmpty) {
      setState(() => evaluacion = null);
      return;
    }
    try {
      final r = await ref.read(repoProvider).outfitsPosibles(widget.viajeId);
      if (mounted) setState(() => evaluacion = r);
    } catch (_) {
      if (mounted) setState(() => evaluacion = null);
    }
  }

  /// RF-47: genera el PDF en el servidor, lo guarda temporalmente y abre el menú de compartir.
  Future<void> _exportarPdf(Viaje viaje) async {
    setState(() => trabajando = true);
    try {
      final bytes = await ref.read(repoProvider).exportarViajePdf(viaje.id);
      final dir = await getTemporaryDirectory();
      final nombre = viaje.nombre.replaceAll(RegExp(r'[^A-Za-z0-9]+'), '_');
      final archivo = File('${dir.path}/maleta_$nombre.pdf');
      await archivo.writeAsBytes(bytes, flush: true);
      await SharePlus.instance.share(ShareParams(
        files: [XFile(archivo.path, mimeType: 'application/pdf')],
        subject: 'Maleta: ${viaje.nombre}',
      ));
    } catch (e) {
      if (mounted) mostrarMensaje(context, e, error: true);
    } finally {
      if (mounted) setState(() => trabajando = false);
    }
  }

  Future<void> _ejecutar(Future<Viaje> Function() accion, [String? ok]) async {
    setState(() => trabajando = true);
    try {
      final nuevo = await accion();
      if (!mounted) return;
      setState(() => v = nuevo);
      _evaluar();
      if (ok != null) mostrarMensaje(context, ok);
    } catch (e) {
      if (mounted) mostrarMensaje(context, e, error: true);
    } finally {
      if (mounted) setState(() => trabajando = false);
    }
  }

  String _nombreClave(String clave, List<Categoria> cats) =>
      nombresGrupo[clave] ?? cats.where((c) => c.slug == clave).firstOrNull?.nombre ?? clave;

  // ---------- Pestaña 1: resumen y cantidades (RF-38, RF-39) ----------
  Widget _resumen(Viaje viaje, List<Categoria> cats) {
    final t = Theme.of(context);
    final clima = viaje.clima;
    final rec = viaje.ultimaRecomendacion;
    final lavanderia = viaje.lavanderia ? ' · con lavandería' : '';
    final huerfanas = (rec['huerfanas'] as List? ?? []).length;
    return ListView(padding: const EdgeInsets.all(16), children: [
      Card(
        child: ListTile(
          leading: Icon(tiposViaje[viaje.tipo]?.$2 ?? Icons.luggage),
          title: Text('${viaje.destino} · ${tiposViaje[viaje.tipo]?.$1 ?? viaje.tipo}'),
          subtitle: Text([
            '${fechaCorta(viaje.inicio)} → ${fechaCorta(viaje.fin)}',
            '${viaje.dias} días, ${viaje.noches} noches${lavanderia}',
            if (viaje.actividades.isNotEmpty) 'Actividades: ${viaje.actividades.join(", ")}',
          ].join('\n')),
          isThreeLine: true,
        ),
      ),
      Card(
        child: ListTile(
          leading: const Icon(Icons.thermostat),
          title: Text(clima['disponible'] == true
              ? 'Entre ${clima['temp_min']} y ${clima['temp_max']} °C'
              : 'Pronóstico aún no disponible'),
          subtitle: Text(clima['disponible'] == true
              ? 'Probabilidad máxima de lluvia: ${clima['prob_lluvia_max'] ?? '—'} %'
              : 'El pronóstico se publica unos 16 días antes. Se usa una temperatura típica según el tipo de viaje.'),
          trailing: IconButton(
            tooltip: 'Actualizar clima',
            icon: const Icon(Icons.refresh),
            onPressed: () => _ejecutar(() => ref.read(repoProvider).refrescarClima(viaje.id), 'Clima actualizado'),
          ),
        ),
      ),
      const SizedBox(height: 8),
      Row(children: [
        Text('Cantidad de prendas', style: t.textTheme.titleMedium),
        const Spacer(),
        TextButton.icon(onPressed: () => _agregarClave(viaje, cats), icon: const Icon(Icons.add), label: const Text('Tipo')),
      ]),
      const Text('La app propone cantidades según los días. Ajústalas a tu gusto.'),
      for (final e in viaje.cantidades.entries)
        ListTile(
          contentPadding: EdgeInsets.zero,
          title: Text(_nombreClave(e.key, cats)),
          trailing: Row(mainAxisSize: MainAxisSize.min, children: [
            IconButton(
              icon: const Icon(Icons.remove_circle_outline),
              onPressed: () => _cambiarCantidad(viaje, e.key, e.value - 1),
            ),
            SizedBox(width: 28, child: Text('${e.value}', textAlign: TextAlign.center, style: t.textTheme.titleMedium)),
            IconButton(
              icon: const Icon(Icons.add_circle_outline),
              onPressed: () => _cambiarCantidad(viaje, e.key, e.value + 1),
            ),
          ]),
        ),
      const SizedBox(height: 12),
      if (viaje.modo != 'manual')
        FilledButton.icon(
          onPressed: trabajando
              ? null
              : () => _ejecutar(() => ref.read(repoProvider).recomendarMaleta(viaje.id), 'Maleta propuesta por la IA'),
          icon: trabajando
              ? const SizedBox(width: 18, height: 18, child: CircularProgressIndicator(strokeWidth: 2))
              : const Icon(Icons.auto_awesome),
          label: Text(viaje.modo == 'mixto' ? 'Completar maleta con IA (respeta tus fijas)' : 'Armar maleta con IA'),
          style: FilledButton.styleFrom(padding: const EdgeInsets.all(14)),
        ),
      if (rec.isNotEmpty)
        Card(
          margin: const EdgeInsets.only(top: 12),
          child: ListTile(
            leading: const Icon(Icons.insights),
            title: Text('${rec['outfits_posibles']} outfits distintos posibles'),
            subtitle: Text('Versatilidad: cada prenda participa en ${rec['versatilidad']} outfits en promedio'
                '${huerfanas > 0 ? '. $huerfanas prendas no combinan con nada.' : ''}'),
          ),
        ),
      const SizedBox(height: 8),
      SegmentedButton<String>(
        segments: const [
          ButtonSegment(value: 'automatico', label: Text('IA')),
          ButtonSegment(value: 'mixto', label: Text('Mixto')),
          ButtonSegment(value: 'manual', label: Text('Manual')),
        ],
        selected: {viaje.modo},
        onSelectionChanged: (s) => _ejecutar(() => ref.read(repoProvider).editarViaje(viaje.id, {'modo': s.first})),
      ),
    ]);
  }

  void _cambiarCantidad(Viaje viaje, String clave, int n) {
    final nuevas = Map<String, int>.from(viaje.cantidades);
    if (n <= 0) {
      nuevas.remove(clave);
    } else {
      nuevas[clave] = n;
    }
    _ejecutar(() => ref.read(repoProvider).definirCantidades(viaje.id, nuevas));
  }

  Future<void> _agregarClave(Viaje viaje, List<Categoria> cats) async {
    final opciones = {
      for (final g in nombresGrupo.entries) g.key: 'Grupo: ${g.value}',
      for (final c in cats) c.slug: c.nombre,
    }..removeWhere((k, _) => viaje.cantidades.containsKey(k));
    final clave = await showModalBottomSheet<String>(
      context: context,
      builder: (c) => ListView(children: [
        for (final o in opciones.entries) ListTile(title: Text(o.value), onTap: () => Navigator.pop(c, o.key)),
      ]),
    );
    if (clave != null) _cambiarCantidad(viaje, clave, 1);
  }

  // ---------- Pestaña 2: maleta (RF-40 a RF-42, RF-45) ----------
  Widget _maleta(Viaje viaje, Map<int, Prenda> mapa) {
    final t = Theme.of(context);
    final huerfanas = Set<int>.from(evaluacion?['huerfanas'] ?? []);
    final faltantes = Map<String, dynamic>.from(evaluacion?['faltantes'] ?? {});
    final categoriasFaltantes = List<String>.from(evaluacion?['categorias_faltantes'] ?? []);
    final alternativas = Map<String, dynamic>.from(viaje.ultimaRecomendacion['alternativas'] ?? {});
    final porGrupo = <String, List<ViajePrenda>>{};
    for (final p in viaje.prendas) {
      porGrupo.putIfAbsent(mapa[p.prendaId]?.categoria.grupo ?? 'otro', () => []).add(p);
    }
    return ListView(padding: const EdgeInsets.fromLTRB(12, 12, 12, 96), children: [
      Card(
        color: t.colorScheme.secondaryContainer,
        child: Padding(
          padding: const EdgeInsets.all(12),
          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Text(
              evaluacion == null
                  ? (viaje.prendas.isEmpty ? 'Tu maleta está vacía' : 'Calculando outfits…')
                  : '${evaluacion!['outfits_posibles']} outfits posibles con ${viaje.prendas.length} prendas',
              style: t.textTheme.titleMedium,
            ),
            if (categoriasFaltantes.isNotEmpty)
              Text('Te falta: ${categoriasFaltantes.map((c) => nombresGrupo[c] ?? c).join(', ')}'),
            if (faltantes.isNotEmpty)
              Text('Para cumplir las cantidades faltan: ${faltantes.entries.map((e) => '${e.value} ${nombresGrupo[e.key] ?? e.key}').join(', ')}'),
            if (huerfanas.isNotEmpty) Text('${huerfanas.length} prendas no combinan con nada de la maleta (marcadas en rojo).'),
          ]),
        ),
      ),
      Row(children: [
        Expanded(
          child: OutlinedButton.icon(
            onPressed: () => _editarSeleccion(viaje),
            icon: const Icon(Icons.edit),
            label: const Text('Elegir prendas'),
          ),
        ),
      ]),
      const SizedBox(height: 4),
      const Text('Toca el pin para fijar una prenda: en modo mixto la IA la respetará.', style: TextStyle(fontSize: 12)),
      for (final g in porGrupo.entries) ...[
        Padding(
          padding: const EdgeInsets.only(top: 12, bottom: 4),
          child: Text(nombresGrupo[g.key] ?? g.key, style: t.textTheme.titleSmall),
        ),
        for (final vp in g.value)
          if (mapa[vp.prendaId] != null)
            Card(
              shape: huerfanas.contains(vp.prendaId)
                  ? RoundedRectangleBorder(side: BorderSide(color: t.colorScheme.error, width: 2), borderRadius: BorderRadius.circular(12))
                  : null,
              child: ListTile(
                leading: SizedBox(
                  width: 52,
                  height: 52,
                  child: ClipRRect(borderRadius: BorderRadius.circular(8), child: ImagenPrendaWidget(prenda: mapa[vp.prendaId]!)),
                ),
                title: Text(mapa[vp.prendaId]!.nombre),
                subtitle: Text(vp.origen == 'ia' ? 'Elegida por la IA' : 'Elegida por ti'),
                trailing: Row(mainAxisSize: MainAxisSize.min, children: [
                  if ((alternativas['${vp.prendaId}'] as List? ?? []).isNotEmpty)
                    IconButton(
                      tooltip: 'Cambiar por una alternativa',
                      icon: const Icon(Icons.swap_horiz),
                      onPressed: () => _cambiarPorAlternativa(viaje, vp, List<int>.from(alternativas['${vp.prendaId}']), mapa),
                    ),
                  IconButton(
                    tooltip: vp.fija ? 'Quitar fijación' : 'Fijar',
                    icon: Icon(vp.fija ? Icons.push_pin : Icons.push_pin_outlined),
                    onPressed: () => _guardarSeleccion(viaje, {
                      for (final p in viaje.prendas) p.prendaId: p.prendaId == vp.prendaId ? !p.fija : p.fija,
                    }),
                  ),
                  IconButton(
                    tooltip: 'Quitar',
                    icon: const Icon(Icons.close),
                    onPressed: () => _guardarSeleccion(viaje, {
                      for (final p in viaje.prendas)
                        if (p.prendaId != vp.prendaId) p.prendaId: p.fija,
                    }),
                  ),
                ]),
              ),
            ),
      ],
    ]);
  }

  void _guardarSeleccion(Viaje viaje, Map<int, bool> seleccion) => _ejecutar(() => ref
      .read(repoProvider)
      .seleccionManual(viaje.id, [for (final e in seleccion.entries) {'prenda_id': e.key, 'fija': e.value}]));

  Future<void> _editarSeleccion(Viaje viaje) async {
    final ids = await elegirPrendas(context, iniciales: viaje.prendas.map((p) => p.prendaId).toList(), titulo: 'Prendas para el viaje');
    if (ids == null) return;
    final fijas = {for (final p in viaje.prendas) p.prendaId: p.fija};
    // En modo mixto lo que el usuario elige queda fijo; en manual todo es del usuario.
    _guardarSeleccion(viaje, {for (final id in ids) id: fijas[id] ?? viaje.modo == 'mixto'});
  }

  Future<void> _cambiarPorAlternativa(Viaje viaje, ViajePrenda actual, List<int> opciones, Map<int, Prenda> mapa) async {
    final elegida = await showModalBottomSheet<int>(
      context: context,
      builder: (c) => ListView(shrinkWrap: true, children: [
        const ListTile(title: Text('Alternativas sugeridas por la IA')),
        for (final id in opciones)
          if (mapa[id] != null)
            ListTile(
              leading: SizedBox(width: 48, height: 48, child: ImagenPrendaWidget(prenda: mapa[id]!)),
              title: Text(mapa[id]!.nombre),
              onTap: () => Navigator.pop(c, id),
            ),
      ]),
    );
    if (elegida == null) return;
    _guardarSeleccion(viaje, {
      for (final p in viaje.prendas)
        if (p.prendaId != actual.prendaId) p.prendaId: p.fija,
      elegida: false,
    });
  }

  // ---------- Pestaña 3: outfits por día (RF-43) ----------
  Widget _dias(Viaje viaje) {
    final t = Theme.of(context);
    final dias = List.generate(viaje.dias, (i) => DateTime(viaje.inicio.year, viaje.inicio.month, viaje.inicio.day + i));
    final asignados = viaje.outfits;
    return ListView(padding: const EdgeInsets.all(12), children: [
      const Text('Asigna un outfit a cada día y momento. Puedes elegir entre los outfits posibles con tu maleta.'),
      for (final (n, d) in dias.indexed) ...[
        Padding(
          padding: const EdgeInsets.only(top: 16, bottom: 4),
          child: Text('Día ${n + 1} · ${fechaCorta(d)}', style: t.textTheme.titleMedium),
        ),
        for (final o in asignados.where((o) => o.fecha.year == d.year && o.fecha.month == d.month && o.fecha.day == d.day))
          Card(
            child: Padding(
              padding: const EdgeInsets.all(8),
              child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                Row(children: [
                  Chip(label: Text(_momentos[o.momento] ?? o.momento), visualDensity: VisualDensity.compact),
                  if (o.actividad != null) Padding(padding: const EdgeInsets.only(left: 8), child: Text(o.actividad!)),
                  const Spacer(),
                  IconButton(
                    icon: const Icon(Icons.delete_outline),
                    onPressed: () => _ejecutar(() => ref.read(repoProvider).asignarOutfits(viaje.id, [...asignados]..remove(o))),
                  ),
                ]),
                FilaOutfit(prendasIds: o.prendasIds, alto: 64),
              ]),
            ),
          ),
        TextButton.icon(onPressed: () => _asignar(viaje, d), icon: const Icon(Icons.add), label: const Text('Agregar outfit')),
      ],
    ]);
  }

  Future<void> _asignar(Viaje viaje, DateTime dia) async {
    var momento = 'dia';
    final actividad = TextEditingController();
    final posibles = List<List<int>>.from(
        (evaluacion?['outfits'] as List? ?? []).map((o) => List<int>.from(o as List)));
    final ids = await showModalBottomSheet<List<int>>(
      context: context,
      isScrollControlled: true,
      useSafeArea: true,
      builder: (c) => StatefulBuilder(
        builder: (c, set) => DraggableScrollableSheet(
          expand: false,
          initialChildSize: 0.85,
          builder: (c, scroll) => ListView(controller: scroll, padding: const EdgeInsets.all(12), children: [
            Text('Outfit para el ${fechaCorta(dia)}', style: Theme.of(c).textTheme.titleMedium),
            const SizedBox(height: 8),
            Wrap(spacing: 6, children: [
              for (final m in _momentos.entries)
                ChoiceChip(label: Text(m.value), selected: momento == m.key, onSelected: (_) => set(() => momento = m.key)),
            ]),
            TextField(controller: actividad, decoration: const InputDecoration(hintText: 'Actividad (opcional)')),
            const SizedBox(height: 8),
            OutlinedButton.icon(
              onPressed: () async {
                final elegidas = await elegirPrendas(c, titulo: 'Arma el outfit');
                if (elegidas != null && elegidas.isNotEmpty && c.mounted) Navigator.pop(c, elegidas);
              },
              icon: const Icon(Icons.checkroom),
              label: const Text('Elegir prendas a mano'),
            ),
            const SizedBox(height: 8),
            Text(posibles.isEmpty ? 'No hay outfits posibles calculados todavía.' : 'Outfits posibles con tu maleta:'),
            for (final o in posibles)
              Card(
                child: InkWell(
                  onTap: () => Navigator.pop(c, o),
                  child: Padding(padding: const EdgeInsets.all(8), child: FilaOutfit(prendasIds: o, alto: 60)),
                ),
              ),
          ]),
        ),
      ),
    );
    if (ids == null) return;
    final nuevo = ViajeOutfit(
      fecha: dia,
      momento: momento,
      prendasIds: ids,
      actividad: actividad.text.trim().isEmpty ? null : actividad.text.trim(),
    );
    _ejecutar(() => ref.read(repoProvider).asignarOutfits(viaje.id, [...viaje.outfits, nuevo]));
  }

  // ---------- Pestaña 4: empaque y regreso (RF-44, RF-46) ----------
  Widget _empaque(Viaje viaje, Map<int, Prenda> mapa) {
    final t = Theme.of(context);
    final empacadas = viaje.prendas.where((p) => p.empacada).length;
    final total = viaje.prendas.length + viaje.accesorios.length;
    final listos = empacadas + viaje.accesorios.where((a) => a['empacado'] == true).length;
    return ListView(padding: const EdgeInsets.all(12), children: [
      Text('$listos de $total artículos empacados', style: t.textTheme.titleMedium),
      const SizedBox(height: 6),
      LinearProgressIndicator(value: total == 0 ? 0 : listos / total, minHeight: 8),
      const SizedBox(height: 8),
      for (final vp in viaje.prendas)
        if (mapa[vp.prendaId] != null)
          CheckboxListTile(
            value: vp.empacada,
            secondary: SizedBox(width: 48, height: 48, child: ImagenPrendaWidget(prenda: mapa[vp.prendaId]!)),
            title: Text(mapa[vp.prendaId]!.nombre),
            subtitle: Text(mapa[vp.prendaId]!.categoria.nombre),
            onChanged: (val) => _ejecutar(() => ref.read(repoProvider).empaque(viaje.id, prendas: {vp.prendaId: val ?? false})),
          ),
      const Divider(),
      Row(children: [
        Text('Accesorios y otros', style: t.textTheme.titleSmall),
        const Spacer(),
        TextButton.icon(onPressed: () => _nuevoAccesorio(viaje), icon: const Icon(Icons.add), label: const Text('Agregar')),
      ]),
      for (final (i, a) in viaje.accesorios.indexed)
        CheckboxListTile(
          value: a['empacado'] == true,
          title: Text('${a['nombre']}'),
          secondary: IconButton(
            icon: const Icon(Icons.close),
            onPressed: () => _ejecutar(() => ref.read(repoProvider).empaque(viaje.id, accesorios: [...viaje.accesorios]..removeAt(i))),
          ),
          onChanged: (val) {
            final lista = [for (final x in viaje.accesorios) Map<String, dynamic>.from(x)];
            lista[i]['empacado'] = val ?? false;
            _ejecutar(() => ref.read(repoProvider).empaque(viaje.id, accesorios: lista));
          },
        ),
      const SizedBox(height: 24),
      if (viaje.estado != 'finalizado')
        FilledButton.icon(
          onPressed: () => _finalizar(viaje, mapa),
          icon: const Icon(Icons.flight_land),
          label: const Text('Regresé: registrar lo que usé'),
        )
      else
        const Card(child: ListTile(leading: Icon(Icons.check_circle), title: Text('Viaje finalizado y registrado en tu historial'))),
    ]);
  }

  Future<void> _nuevoAccesorio(Viaje viaje) async {
    final ctrl = TextEditingController();
    final n = await showDialog<String>(
      context: context,
      builder: (c) => AlertDialog(
        title: const Text('Nuevo artículo'),
        content: TextField(controller: ctrl, autofocus: true, decoration: const InputDecoration(hintText: 'Ej.: cargador, bloqueador')),
        actions: [
          TextButton(onPressed: () => Navigator.pop(c), child: const Text('Cancelar')),
          FilledButton(onPressed: () => Navigator.pop(c, ctrl.text.trim()), child: const Text('Agregar')),
        ],
      ),
    );
    if (n == null || n.isEmpty) return;
    _ejecutar(() => ref.read(repoProvider).empaque(viaje.id, accesorios: [...viaje.accesorios, {'nombre': n, 'empacado': false}]));
  }

  Future<void> _finalizar(Viaje viaje, Map<int, Prenda> mapa) async {
    final sugeridas = {for (final o in viaje.outfits) ...o.prendasIds};
    final iniciales = sugeridas.isEmpty ? viaje.prendas.map((p) => p.prendaId).toList() : sugeridas.toList();
    final ids = await elegirPrendas(context, iniciales: iniciales, titulo: '¿Qué prendas usaste en el viaje?');
    if (ids == null) return;
    await _ejecutar(() => ref.read(repoProvider).finalizarViaje(viaje.id, usadas: ids), 'Usos del viaje registrados');
    refrescarCloset(ref);
  }

  @override
  Widget build(BuildContext context) {
    if (error != null) return Scaffold(appBar: AppBar(), body: VistaError(error: error!, reintentar: _cargar));
    final viaje = v;
    if (viaje == null) return const Scaffold(body: Center(child: CircularProgressIndicator()));
    final cats = ref.watch(categoriasProvider).valueOrNull ?? [];
    final mapa = ref.watch(prendasPorIdProvider).valueOrNull ?? {};
    return DefaultTabController(
      length: 4,
      child: Scaffold(
        appBar: AppBar(
          title: Text(viaje.nombre),
          actions: [
            PopupMenuButton<String>(
              onSelected: (op) async {
                final repo = ref.read(repoProvider);
                switch (op) {
                  case 'editar':
                    final nuevo = await Navigator.push<Viaje>(context, MaterialPageRoute(builder: (_) => PantallaViajeForm(viaje: viaje)));
                    if (nuevo != null) _cargar();
                  case 'pdf':
                    await _exportarPdf(viaje);
                  case 'duplicar':
                    await _ejecutar(() => repo.duplicarViaje(viaje.id), 'Viaje duplicado como plantilla');
                  case 'eliminar':
                    if (await confirmar(context, 'Eliminar viaje', '¿Eliminar "${viaje.nombre}"?', accion: 'Eliminar')) {
                      await repo.borrarViaje(viaje.id);
                      if (context.mounted) Navigator.pop(context);
                    }
                }
              },
              itemBuilder: (_) => const [
                PopupMenuItem(value: 'editar', child: Text('Editar datos')),
                PopupMenuItem(value: 'pdf', child: Text('Exportar / compartir PDF')),
                PopupMenuItem(value: 'duplicar', child: Text('Duplicar como plantilla')),
                PopupMenuItem(value: 'eliminar', child: Text('Eliminar')),
              ],
            ),
          ],
          bottom: const TabBar(isScrollable: true, tabs: [
            Tab(text: 'Resumen'),
            Tab(text: 'Maleta'),
            Tab(text: 'Días'),
            Tab(text: 'Empaque'),
          ]),
        ),
        body: Stack(children: [
          TabBarView(children: [_resumen(viaje, cats), _maleta(viaje, mapa), _dias(viaje), _empaque(viaje, mapa)]),
          if (trabajando) const Positioned(top: 0, left: 0, right: 0, child: LinearProgressIndicator()),
        ]),
      ),
    );
  }
}
