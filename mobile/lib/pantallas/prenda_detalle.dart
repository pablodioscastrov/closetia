import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../api/modelos.dart';
import '../estado/providers.dart';
import '../widgets/comunes.dart';
import 'captura_angulos.dart';
import 'prenda_form.dart';
import 'recomendaciones.dart';

class PantallaPrendaDetalle extends ConsumerStatefulWidget {
  const PantallaPrendaDetalle({super.key, required this.prendaId});
  final int prendaId;
  @override
  ConsumerState<PantallaPrendaDetalle> createState() => _PantallaPrendaDetalleState();
}

class _PantallaPrendaDetalleState extends ConsumerState<PantallaPrendaDetalle> {
  Prenda? p;
  List<Uso> historial = [];
  List<Map<String, dynamic>>? combina;
  Object? error;
  bool sinFondo = true;

  @override
  void initState() {
    super.initState();
    _cargar();
  }

  Future<void> _cargar() async {
    final repo = ref.read(repoProvider);
    try {
      final r = await Future.wait([repo.prenda(widget.prendaId), repo.historialPrenda(widget.prendaId)]);
      if (!mounted) return;
      setState(() {
        p = r[0] as Prenda;
        historial = r[1] as List<Uso>;
        error = null;
      });
    } catch (e) {
      if (mounted) setState(() => error = e);
    }
  }

  Future<void> _editar(Map<String, dynamic> cambios, String mensaje) async {
    try {
      final nueva = await ref.read(repoProvider).editarPrenda(widget.prendaId, cambios);
      setState(() => p = nueva);
      refrescarCloset(ref);
      if (mounted) mostrarMensaje(context, mensaje);
    } catch (e) {
      if (mounted) mostrarMensaje(context, e, error: true);
    }
  }

  Future<void> _usarHoy() async {
    try {
      await ref.read(repoProvider).registrarUso(DateTime.now(), [widget.prendaId]);
      refrescarCloset(ref);
      await _cargar();
      if (mounted) mostrarMensaje(context, 'Uso registrado para hoy');
    } catch (e) {
      if (mounted) mostrarMensaje(context, e, error: true);
    }
  }

  Future<void> _queCombina() async {
    try {
      final r = await ref.read(repoProvider).queCombina(widget.prendaId);
      setState(() => combina = r);
    } catch (e) {
      if (mounted) mostrarMensaje(context, e, error: true);
    }
  }

  Future<void> _eliminar() async {
    if (!await confirmar(context, 'Eliminar prenda', 'Se borrarán la prenda, sus fotos y su historial. ¿Continuar?',
        accion: 'Eliminar')) {
      return;
    }
    try {
      await ref.read(repoProvider).borrarPrenda(widget.prendaId);
      refrescarCloset(ref);
      ref.invalidate(outfitsProvider);
      if (mounted) Navigator.pop(context, true);
    } catch (e) {
      if (mounted) mostrarMensaje(context, e, error: true);
    }
  }

  @override
  Widget build(BuildContext context) {
    if (error != null) return Scaffold(appBar: AppBar(), body: VistaError(error: error!, reintentar: _cargar));
    final prenda = p;
    if (prenda == null) return const Scaffold(body: Center(child: CircularProgressIndicator()));
    final t = Theme.of(context);
    final mapa = ref.watch(prendasPorIdProvider).valueOrNull ?? {};
    final ultimo = prenda.ultimoUso == null ? null : fechaCorta(prenda.ultimoUso!);
    return Scaffold(
      appBar: AppBar(
        title: Text(prenda.nombre),
        actions: [
          IconButton(
            icon: Icon(prenda.favorita ? Icons.favorite : Icons.favorite_border, color: prenda.favorita ? Colors.pink : null),
            onPressed: () => _editar({'favorita': !prenda.favorita}, prenda.favorita ? 'Quitada de favoritas' : 'Agregada a favoritas'),
          ),
          PopupMenuButton<String>(
            onSelected: (v) async {
              switch (v) {
                case 'editar':
                  final ok = await Navigator.push<bool>(context, MaterialPageRoute(builder: (_) => PantallaPrendaForm(prenda: prenda)));
                  if (ok == true) _cargar();
                case 'archivar':
                  _editar({'estado': prenda.estado == 'archivada' ? 'activa' : 'archivada'}, 'Estado actualizado');
                case 'eliminar':
                  _eliminar();
              }
            },
            itemBuilder: (_) => [
              const PopupMenuItem(value: 'editar', child: Text('Editar')),
              PopupMenuItem(value: 'archivar', child: Text(prenda.estado == 'archivada' ? 'Desarchivar' : 'Archivar')),
              const PopupMenuItem(value: 'eliminar', child: Text('Eliminar')),
            ],
          ),
        ],
      ),
      body: RefreshIndicator(
        onRefresh: _cargar,
        child: ListView(children: [
          AspectRatio(
            aspectRatio: 1,
            child: prenda.imagenes.isEmpty
                ? ImagenPrendaWidget(prenda: prenda)
                : PageView(children: [
                    for (final img in prenda.imagenes)
                      Stack(fit: StackFit.expand, children: [
                        Container(color: t.colorScheme.surfaceContainerHighest),
                        ImagenPrendaWidget(prenda: prenda, imagen: img, variante: sinFondo ? 'sin_fondo' : 'original', fit: BoxFit.contain),
                        Positioned(
                          left: 12,
                          bottom: 12,
                          child: Chip(label: Text('${nombresAngulo[img.angulo]} (${prenda.imagenes.indexOf(img) + 1}/${prenda.imagenes.length})')),
                        ),
                      ]),
                  ]),
          ),
          Padding(
            padding: const EdgeInsets.all(16),
            child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
              Row(children: [
                Expanded(child: Text(prenda.categoria.nombre, style: t.textTheme.titleMedium)),
                if (prenda.imagenes.isNotEmpty)
                  FilterChip(label: const Text('Sin fondo'), selected: sinFondo, onSelected: (v) => setState(() => sinFondo = v)),
              ]),
              const SizedBox(height: 8),
              Wrap(spacing: 6, runSpacing: 4, children: [
                for (final u in prenda.usos) Chip(label: Text(u.nombre), visualDensity: VisualDensity.compact),
              ]),
              const SizedBox(height: 12),
              _dato('Color', prenda.colorPrincipal, color: colorDesdeHex(prenda.colorHex)),
              _dato('Marca', prenda.marca),
              _dato('Talla', prenda.talla),
              _dato('Material', prenda.material),
              _dato('Temporada', {'todo': 'Todo el año', 'calido': 'Calor', 'frio': 'Frío'}[prenda.temporada]),
              _dato('Precio', prenda.precio == null ? null : '\$ ${prenda.precio!.toStringAsFixed(0)}'),
              _dato('Usos', ultimo == null ? '${prenda.vecesUsada}' : '${prenda.vecesUsada} · último: $ultimo'),
              if (prenda.precio != null && prenda.vecesUsada > 0)
                _dato('Costo por uso', '\$ ${(prenda.precio! / prenda.vecesUsada).toStringAsFixed(0)}'),
              _dato('Notas', prenda.notas),
              const SizedBox(height: 12),
              Wrap(spacing: 8, runSpacing: 8, children: [
                FilledButton.icon(onPressed: _usarHoy, icon: const Icon(Icons.today), label: const Text('La usé hoy')),
                OutlinedButton.icon(
                  onPressed: () => _editar({'estado': prenda.estado == 'lavanderia' ? 'activa' : 'lavanderia'},
                      prenda.estado == 'lavanderia' ? 'Disponible de nuevo' : 'Marcada en lavandería'),
                  icon: const Icon(Icons.local_laundry_service_outlined),
                  label: Text(prenda.estado == 'lavanderia' ? 'Ya está limpia' : 'A lavandería'),
                ),
                OutlinedButton.icon(
                  onPressed: () async {
                    await Navigator.push(context, MaterialPageRoute(builder: (_) => PantallaCapturaAngulos(prendaId: prenda.id)));
                    _cargar();
                  },
                  icon: const Icon(Icons.photo_camera_outlined),
                  label: Text(prenda.angulosFaltantes.isEmpty ? 'Fotos' : 'Fotos (faltan ${prenda.angulosFaltantes.length})'),
                ),
                OutlinedButton.icon(
                  onPressed: () => Navigator.push(context, MaterialPageRoute(builder: (_) => PantallaRecomendaciones(prendaBaseId: prenda.id))),
                  icon: const Icon(Icons.auto_awesome),
                  label: const Text('Outfits con esta prenda'),
                ),
              ]),
              const Divider(height: 32),
              Row(children: [
                Text('¿Qué combina con esta prenda?', style: t.textTheme.titleMedium),
                const Spacer(),
                if (combina == null) TextButton(onPressed: _queCombina, child: const Text('Ver')),
              ]),
              if (combina != null)
                combina!.isEmpty
                    ? const Text('Aún no hay prendas que combinen. Agrega más prendas.')
                    : SizedBox(
                        height: 150,
                        child: ListView(scrollDirection: Axis.horizontal, children: [
                          for (final s in combina!)
                            if (mapa[s['prenda_id']] != null)
                              SizedBox(
                                width: 115,
                                child: Tooltip(
                                  message: s['razon'] ?? '',
                                  child: TarjetaPrenda(
                                    prenda: mapa[s['prenda_id']]!,
                                    onTap: () => Navigator.push(
                                        context, MaterialPageRoute(builder: (_) => PantallaPrendaDetalle(prendaId: s['prenda_id']))),
                                  ),
                                ),
                              ),
                        ]),
                      ),
              const Divider(height: 32),
              Text('Historial de uso', style: t.textTheme.titleMedium),
              if (historial.isEmpty) const Padding(padding: EdgeInsets.all(8), child: Text('Todavía no la has usado.')),
              for (final u in historial.take(20))
                ListTile(
                  dense: true,
                  leading: Icon(u.viajeId != null ? Icons.luggage : (u.outfitId != null ? Icons.style : Icons.event)),
                  title: Text(fechaCorta(u.fecha)),
                  subtitle: Text(u.viajeId != null ? 'En un viaje' : (u.outfitId != null ? 'Con un outfit guardado' : 'Uso registrado')),
                ),
            ]),
          ),
        ]),
      ),
    );
  }

  Widget _dato(String etiqueta, String? valor, {Color? color}) {
    if (valor == null || valor.isEmpty) return const SizedBox.shrink();
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 3),
      child: Row(children: [
        SizedBox(width: 110, child: Text(etiqueta, style: const TextStyle(fontWeight: FontWeight.w600))),
        if (color != null) ...[CircleAvatar(radius: 7, backgroundColor: color), const SizedBox(width: 6)],
        Expanded(child: Text(valor)),
      ]),
    );
  }
}
