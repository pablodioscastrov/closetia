import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../api/modelos.dart';
import '../estado/providers.dart';
import '../widgets/comunes.dart';
import 'prenda_form.dart';

/// Guía de captura por ángulos (RF-06 y RF-07): indica qué ángulo falta y cómo tomarlo.
class PantallaCapturaAngulos extends ConsumerStatefulWidget {
  const PantallaCapturaAngulos({super.key, required this.prendaId, this.desdeCreacion = false});
  final int prendaId;
  final bool desdeCreacion;
  @override
  ConsumerState<PantallaCapturaAngulos> createState() => _PantallaCapturaAngulosState();
}

class _PantallaCapturaAngulosState extends ConsumerState<PantallaCapturaAngulos> {
  Prenda? prenda;
  String? subiendo;
  Object? error;

  @override
  void initState() {
    super.initState();
    _cargar();
  }

  Future<void> _cargar() async {
    try {
      final p = await ref.read(repoProvider).prenda(widget.prendaId);
      if (mounted) setState(() => prenda = p);
    } catch (e) {
      if (mounted) setState(() => error = e);
    }
  }

  Future<void> _capturar(String angulo) async {
    final bytes = await tomarFoto(context);
    if (bytes == null) return;
    setState(() => subiendo = angulo);
    try {
      await ref.read(repoProvider).subirImagen(widget.prendaId, angulo, bytes);
      await _cargar();
      refrescarCloset(ref);
      final siguiente = prenda?.angulosFaltantes.firstOrNull;
      if (mounted && siguiente != null) {
        mostrarMensaje(context, 'Listo. Ahora: ${nombresAngulo[siguiente]}');
      }
    } catch (e) {
      if (mounted) mostrarMensaje(context, e, error: true);
    } finally {
      if (mounted) setState(() => subiendo = null);
    }
  }

  @override
  Widget build(BuildContext context) {
    final p = prenda;
    if (error != null) return Scaffold(appBar: AppBar(), body: VistaError(error: error!, reintentar: _cargar));
    if (p == null) return const Scaffold(body: Center(child: CircularProgressIndicator()));
    final requeridos = p.categoria.angulos;
    final extras = nombresAngulo.keys.where((a) => !requeridos.contains(a)).toList();
    final tomados = {for (final i in p.imagenes) i.angulo: i};
    final faltan = p.angulosFaltantes;
    final progreso = requeridos.isEmpty ? 1.0 : (requeridos.length - faltan.length) / requeridos.length;

    Widget fila(String angulo, {bool requerido = true}) {
      final img = tomados[angulo];
      final esSiguiente = faltan.isNotEmpty && faltan.first == angulo;
      return Card(
        color: esSiguiente ? Theme.of(context).colorScheme.primaryContainer : null,
        child: ListTile(
          leading: SizedBox(
            width: 56,
            height: 56,
            child: ClipRRect(
              borderRadius: BorderRadius.circular(8),
              child: img != null
                  ? ImagenPrendaWidget(prenda: p, imagen: img)
                  : Container(color: Colors.black12, child: const Icon(Icons.photo_camera_outlined)),
            ),
          ),
          title: Text(nombresAngulo[angulo] ?? angulo),
          subtitle: Text(img != null ? 'Foto tomada${img.analizada ? ' y analizada' : ''}' : (instruccionesAngulo[angulo] ?? '')),
          trailing: subiendo == angulo
              ? const SizedBox(width: 24, height: 24, child: CircularProgressIndicator(strokeWidth: 2))
              : img != null
                  ? IconButton(icon: const Icon(Icons.refresh), tooltip: 'Repetir', onPressed: () => _capturar(angulo))
                  : FilledButton.tonal(onPressed: subiendo == null ? () => _capturar(angulo) : null, child: const Text('Tomar')),
        ),
      );
    }

    return Scaffold(
      appBar: AppBar(title: Text('Fotos de ${p.nombre}')),
      body: ListView(padding: const EdgeInsets.all(12), children: [
        Text(
          faltan.isEmpty ? '¡Completaste todos los ángulos!' : 'Faltan ${faltan.length} de ${requeridos.length} ángulos. '
              'Siguiente: ${nombresAngulo[faltan.first]}.',
          style: Theme.of(context).textTheme.titleMedium,
        ),
        const SizedBox(height: 8),
        LinearProgressIndicator(value: progreso, minHeight: 8, borderRadius: BorderRadius.circular(4)),
        const SizedBox(height: 8),
        const Text('Consejo: usa un fondo liso y buena luz. La app quita el fondo automáticamente.'),
        const SizedBox(height: 12),
        for (final a in requeridos) fila(a),
        ExpansionTile(
          title: const Text('Ángulos opcionales'),
          children: [for (final a in extras) fila(a, requerido: false)],
        ),
        const SizedBox(height: 12),
        FilledButton(
          onPressed: () => Navigator.pop(context, true),
          child: Text(faltan.isEmpty || !widget.desdeCreacion ? 'Terminar' : 'Terminar después'),
        ),
      ]),
    );
  }
}
