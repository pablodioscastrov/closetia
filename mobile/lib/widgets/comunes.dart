import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../api/api_client.dart';
import '../api/modelos.dart';
import '../estado/providers.dart';

Color colorDesdeHex(String? hex, {Color porDefecto = const Color(0xFFBDBDBD)}) {
  if (hex == null || hex.length != 7) return porDefecto;
  return Color(int.parse('FF${hex.substring(1)}', radix: 16));
}

void mostrarMensaje(BuildContext context, Object mensaje, {bool error = false}) {
  ScaffoldMessenger.of(context).showSnackBar(SnackBar(
    content: Text(mensaje.toString()),
    backgroundColor: error ? Theme.of(context).colorScheme.error : null,
  ));
}

Future<bool> confirmar(BuildContext context, String titulo, String texto, {String accion = 'Aceptar'}) async {
  final r = await showDialog<bool>(
    context: context,
    builder: (c) => AlertDialog(
      title: Text(titulo),
      content: Text(texto),
      actions: [
        TextButton(onPressed: () => Navigator.pop(c, false), child: const Text('Cancelar')),
        FilledButton(onPressed: () => Navigator.pop(c, true), child: Text(accion)),
      ],
    ),
  );
  return r ?? false;
}

/// Imagen de una prenda servida por la API con el token del usuario (las fotos son privadas).
class ImagenPrendaWidget extends StatelessWidget {
  const ImagenPrendaWidget({super.key, required this.prenda, this.variante = 'miniatura', this.imagen, this.fit = BoxFit.cover});
  final Prenda prenda;
  final ImagenPrenda? imagen;
  final String variante;
  final BoxFit fit;

  @override
  Widget build(BuildContext context) {
    final img = imagen ?? prenda.imagenPrincipal;
    final color = colorDesdeHex(prenda.colorHex);
    final marcador = Container(
      color: color.withValues(alpha: 0.35),
      alignment: Alignment.center,
      child: Icon(Icons.checkroom, color: color, size: 36),
    );
    if (img == null) return marcador;
    final v = variante == 'sin_fondo' && !img.tieneSinFondo ? 'original' : variante;
    final api = ApiClient.instancia;
    return Image.network(
      api.urlImagen(img.id, variante: v),
      headers: api.headersAuth,
      fit: fit,
      errorBuilder: (_, __, ___) => marcador,
      loadingBuilder: (c, child, progreso) =>
          progreso == null ? child : Container(color: Colors.black12, child: const Center(child: CircularProgressIndicator(strokeWidth: 2))),
    );
  }
}

class TarjetaPrenda extends StatelessWidget {
  const TarjetaPrenda({super.key, required this.prenda, this.onTap, this.seleccionada = false, this.insignia});
  final Prenda prenda;
  final VoidCallback? onTap;
  final bool seleccionada;
  final Widget? insignia;

  @override
  Widget build(BuildContext context) {
    final esquema = Theme.of(context).colorScheme;
    return Card(
      clipBehavior: Clip.antiAlias,
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(14),
        side: seleccionada ? BorderSide(color: esquema.primary, width: 3) : BorderSide.none,
      ),
      child: InkWell(
        onTap: onTap,
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Expanded(
              child: Stack(fit: StackFit.expand, children: [
                ImagenPrendaWidget(prenda: prenda),
                if (prenda.favorita) const Positioned(top: 6, right: 6, child: Icon(Icons.favorite, color: Colors.pink, size: 20)),
                if (prenda.estado == 'lavanderia')
                  const Positioned(top: 6, left: 6, child: Chip(label: Text('Lavandería'), visualDensity: VisualDensity.compact)),
                if (seleccionada) Positioned(bottom: 6, right: 6, child: Icon(Icons.check_circle, color: esquema.primary)),
                if (insignia != null) Positioned(bottom: 6, left: 6, child: insignia!),
              ]),
            ),
            Padding(
              padding: const EdgeInsets.fromLTRB(8, 6, 8, 8),
              child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                Text(prenda.nombre, maxLines: 1, overflow: TextOverflow.ellipsis, style: const TextStyle(fontWeight: FontWeight.w600)),
                Text('${prenda.categoria.nombre} · ${prenda.vecesUsada} usos',
                    maxLines: 1, overflow: TextOverflow.ellipsis, style: Theme.of(context).textTheme.bodySmall),
              ]),
            ),
          ],
        ),
      ),
    );
  }
}

/// Fila de miniaturas de las prendas de un outfit.
class FilaOutfit extends ConsumerWidget {
  const FilaOutfit({super.key, required this.prendasIds, this.alto = 84});
  final List<int> prendasIds;
  final double alto;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final mapa = ref.watch(prendasPorIdProvider).valueOrNull ?? {};
    return SizedBox(
      height: alto,
      child: ListView(
        scrollDirection: Axis.horizontal,
        children: [
          for (final id in prendasIds)
            Padding(
              padding: const EdgeInsets.only(right: 8),
              child: ClipRRect(
                borderRadius: BorderRadius.circular(10),
                child: SizedBox(
                  width: alto,
                  child: mapa[id] == null
                      ? Container(color: Colors.black12, child: const Icon(Icons.help_outline))
                      : Tooltip(message: mapa[id]!.nombre, child: ImagenPrendaWidget(prenda: mapa[id]!, variante: 'sin_fondo', fit: BoxFit.contain)),
                ),
              ),
            ),
        ],
      ),
    );
  }
}

/// Hoja inferior para elegir varias prendas del closet (outfits, usos, maleta).
Future<List<int>?> elegirPrendas(BuildContext context, {List<int> iniciales = const [], String titulo = 'Elige prendas', String? grupo}) {
  return showModalBottomSheet<List<int>>(
    context: context,
    isScrollControlled: true,
    useSafeArea: true,
    builder: (_) => _SelectorPrendas(iniciales: iniciales, titulo: titulo, grupo: grupo),
  );
}

class _SelectorPrendas extends ConsumerStatefulWidget {
  const _SelectorPrendas({required this.iniciales, required this.titulo, this.grupo});
  final List<int> iniciales;
  final String titulo;
  final String? grupo;
  @override
  ConsumerState<_SelectorPrendas> createState() => _SelectorPrendasState();
}

class _SelectorPrendasState extends ConsumerState<_SelectorPrendas> {
  late final Set<int> sel = {...widget.iniciales};
  String? grupo;

  @override
  void initState() {
    super.initState();
    grupo = widget.grupo;
  }

  @override
  Widget build(BuildContext context) {
    final prendas = ref.watch(prendasProvider);
    return DraggableScrollableSheet(
      expand: false,
      initialChildSize: 0.9,
      builder: (context, scroll) => Column(children: [
        ListTile(
          title: Text(widget.titulo, style: Theme.of(context).textTheme.titleMedium),
          subtitle: Text('${sel.length} seleccionadas'),
          trailing: FilledButton(onPressed: () => Navigator.pop(context, sel.toList()), child: const Text('Listo')),
        ),
        SizedBox(
          height: 48,
          child: ListView(scrollDirection: Axis.horizontal, padding: const EdgeInsets.symmetric(horizontal: 8), children: [
            Padding(
              padding: const EdgeInsets.all(4),
              child: ChoiceChip(label: const Text('Todas'), selected: grupo == null, onSelected: (_) => setState(() => grupo = null)),
            ),
            for (final g in nombresGrupo.entries)
              Padding(
                padding: const EdgeInsets.all(4),
                child: ChoiceChip(label: Text(g.value), selected: grupo == g.key, onSelected: (_) => setState(() => grupo = g.key)),
              ),
          ]),
        ),
        Expanded(
          child: prendas.when(
            loading: () => const Center(child: CircularProgressIndicator()),
            error: (e, _) => Center(child: Text('$e')),
            data: (lista) {
              final filtradas = lista.where((p) => grupo == null || p.categoria.grupo == grupo).toList();
              return GridView.builder(
                controller: scroll,
                padding: const EdgeInsets.all(8),
                gridDelegate: const SliverGridDelegateWithFixedCrossAxisCount(crossAxisCount: 3, childAspectRatio: 0.72),
                itemCount: filtradas.length,
                itemBuilder: (_, i) {
                  final p = filtradas[i];
                  return TarjetaPrenda(
                    prenda: p,
                    seleccionada: sel.contains(p.id),
                    onTap: () => setState(() => sel.contains(p.id) ? sel.remove(p.id) : sel.add(p.id)),
                  );
                },
              );
            },
          ),
        ),
      ]),
    );
  }
}

class VistaError extends StatelessWidget {
  const VistaError({super.key, required this.error, required this.reintentar});
  final Object error;
  final VoidCallback reintentar;
  @override
  Widget build(BuildContext context) => Center(
        child: Padding(
          padding: const EdgeInsets.all(24),
          child: Column(mainAxisSize: MainAxisSize.min, children: [
            const Icon(Icons.cloud_off, size: 48),
            const SizedBox(height: 12),
            Text('$error', textAlign: TextAlign.center),
            const SizedBox(height: 12),
            OutlinedButton(onPressed: reintentar, child: const Text('Reintentar')),
          ]),
        ),
      );
}

class VistaVacia extends StatelessWidget {
  const VistaVacia({super.key, required this.icono, required this.texto, this.accion});
  final IconData icono;
  final String texto;
  final Widget? accion;
  @override
  Widget build(BuildContext context) => Center(
        child: Padding(
          padding: const EdgeInsets.all(32),
          child: Column(mainAxisSize: MainAxisSize.min, children: [
            Icon(icono, size: 64, color: Theme.of(context).colorScheme.outline),
            const SizedBox(height: 12),
            Text(texto, textAlign: TextAlign.center),
            if (accion != null) ...[const SizedBox(height: 16), accion!],
          ]),
        ),
      );
}
