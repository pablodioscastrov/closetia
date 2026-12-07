import 'dart:typed_data';

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:image_picker/image_picker.dart';

import '../api/modelos.dart';
import '../estado/providers.dart';
import '../widgets/comunes.dart';
import 'captura_angulos.dart';

/// Toma una foto comprimida en el cliente (RNF-09).
Future<Uint8List?> tomarFoto(BuildContext context, {bool preguntar = true}) async {
  ImageSource? fuente = ImageSource.camera;
  if (preguntar) {
    fuente = await showModalBottomSheet<ImageSource>(
      context: context,
      builder: (c) => SafeArea(
        child: Wrap(children: [
          ListTile(leading: const Icon(Icons.photo_camera), title: const Text('Tomar foto'), onTap: () => Navigator.pop(c, ImageSource.camera)),
          ListTile(leading: const Icon(Icons.photo_library), title: const Text('Elegir de la galería'), onTap: () => Navigator.pop(c, ImageSource.gallery)),
        ]),
      ),
    );
  }
  if (fuente == null) return null;
  final foto = await ImagePicker().pickImage(source: fuente, maxWidth: 1600, maxHeight: 1600, imageQuality: 85);
  return foto?.readAsBytes();
}

/// Crear (con análisis de IA de la primera foto, RF-08) o editar una prenda (RF-05, RF-11, RF-31).
class PantallaPrendaForm extends ConsumerStatefulWidget {
  const PantallaPrendaForm({super.key, this.prenda});
  final Prenda? prenda;
  @override
  ConsumerState<PantallaPrendaForm> createState() => _PantallaPrendaFormState();
}

class _PantallaPrendaFormState extends ConsumerState<PantallaPrendaForm> {
  final _form = GlobalKey<FormState>();
  late final nombre = TextEditingController(text: widget.prenda?.nombre);
  late final marca = TextEditingController(text: widget.prenda?.marca);
  late final talla = TextEditingController(text: widget.prenda?.talla);
  late final color = TextEditingController(text: widget.prenda?.colorPrincipal);
  late final material = TextEditingController(text: widget.prenda?.material);
  late final precio = TextEditingController(text: widget.prenda?.precio?.toStringAsFixed(0));
  late final notas = TextEditingController(text: widget.prenda?.notas);
  late int? categoriaId = widget.prenda?.categoriaId;
  late String temporada = widget.prenda?.temporada ?? 'todo';
  late bool favorita = widget.prenda?.favorita ?? false;
  late Set<int> usos = {...?widget.prenda?.usos.map((u) => u.id)};
  late String? colorHex = widget.prenda?.colorHex;
  bool usosTocados = false;

  Uint8List? foto;
  Map<String, dynamic>? analisis;
  bool analizando = false, guardando = false;
  int _versionCategoria = 0;

  bool get esNueva => widget.prenda == null;

  @override
  void initState() {
    super.initState();
    if (esNueva) WidgetsBinding.instance.addPostFrameCallback((_) => _primeraFoto());
  }

  Future<void> _primeraFoto() async {
    final bytes = await tomarFoto(context);
    if (bytes == null || !mounted) return;
    setState(() {
      foto = bytes;
      analizando = true;
    });
    try {
      final r = await ref.read(repoProvider).analizarFoto(bytes);
      if (!mounted) return;
      setState(() {
        analisis = r;
        final cat = r['categoria_sugerida'];
        if (cat != null) {
          categoriaId = cat['id'];
          _versionCategoria++;
          if (nombre.text.isEmpty) nombre.text = '${cat['nombre']} ${r['color_principal']?['nombre'] ?? ''}'.trim();
        }
        if (r['color_principal'] != null) {
          color.text = r['color_principal']['nombre'];
          colorHex = r['color_principal']['hex'];
        }
        usos = {for (final u in (r['usos_sugeridos'] as List)) u['id'] as int};
      });
    } catch (e) {
      if (mounted) mostrarMensaje(context, 'No se pudo analizar la foto: $e. Completa los datos manualmente.');
    } finally {
      if (mounted) setState(() => analizando = false);
    }
  }

  void _alCambiarCategoria(int? id, List<Categoria> cats, List<EtiquetaUso> etiquetas) {
    setState(() {
      categoriaId = id;
      // RF-33: cada categoría sugiere usos por defecto mientras el usuario no los haya cambiado.
      if (!usosTocados && esNueva && id != null) {
        final cat = cats.firstWhere((c) => c.id == id);
        usos = {for (final e in etiquetas) if (cat.usosSugeridos.contains(e.slug)) e.id};
      }
    });
  }

  Future<void> _nuevoUso() async {
    final ctrl = TextEditingController();
    final n = await showDialog<String>(
      context: context,
      builder: (c) => AlertDialog(
        title: const Text('Nuevo uso'),
        content: TextField(controller: ctrl, autofocus: true, decoration: const InputDecoration(hintText: 'Ej.: senderismo')),
        actions: [
          TextButton(onPressed: () => Navigator.pop(c), child: const Text('Cancelar')),
          FilledButton(onPressed: () => Navigator.pop(c, ctrl.text.trim()), child: const Text('Crear')),
        ],
      ),
    );
    if (n == null || n.isEmpty) return;
    try {
      final e = await ref.read(repoProvider).crearEtiquetaUso(n);
      ref.invalidate(etiquetasProvider);
      setState(() {
        usos.add(e.id);
        usosTocados = true;
      });
    } catch (e) {
      if (mounted) mostrarMensaje(context, e, error: true);
    }
  }

  Future<void> _guardar(List<Categoria> cats, List<EtiquetaUso> etiquetas) async {
    if (!_form.currentState!.validate()) return;
    setState(() => guardando = true);
    final repo = ref.read(repoProvider);
    final datos = <String, dynamic>{
      'nombre': nombre.text.trim(),
      'categoria_id': categoriaId,
      'marca': marca.text.trim().isEmpty ? null : marca.text.trim(),
      'talla': talla.text.trim().isEmpty ? null : talla.text.trim(),
      'color_principal': color.text.trim().isEmpty ? null : color.text.trim().toLowerCase(),
      'color_hex': colorHex,
      'temporada': temporada,
      'material': material.text.trim().isEmpty ? null : material.text.trim(),
      'precio': double.tryParse(precio.text.replaceAll('.', '').replaceAll(',', '.')),
      'notas': notas.text.trim().isEmpty ? null : notas.text.trim(),
      'favorita': favorita,
    };
    try {
      if (esNueva) {
        final sugeridos = (analisis?['usos_sugeridos'] as List?)?.map((u) => u['slug'] as String).toList();
        final p = await repo.crearPrenda({
          ...datos,
          'etiquetas_uso_ids': usos.toList(),
          'categoria_sugerida_ia': analisis?['categoria_sugerida']?['slug'],
          'confianza_ia': analisis?['confianza'],
          'usos_sugeridos_ia': sugeridos,
        });
        if (foto != null) {
          final angulo = p.categoria.angulos.isNotEmpty ? p.categoria.angulos.first : 'frente';
          await repo.subirImagen(p.id, angulo, foto!);
        }
        refrescarCloset(ref);
        if (!mounted) return;
        // RF-06/RF-07: continuar con los demás ángulos
        await Navigator.pushReplacement(
          context,
          MaterialPageRoute(builder: (_) => PantallaCapturaAngulos(prendaId: p.id, desdeCreacion: true)),
        );
      } else {
        await repo.editarPrenda(widget.prenda!.id, datos);
        await repo.asignarUsos(widget.prenda!.id, usos.toList());
        refrescarCloset(ref);
        if (mounted) Navigator.pop(context, true);
      }
    } catch (e) {
      if (mounted) mostrarMensaje(context, e, error: true);
    } finally {
      if (mounted) setState(() => guardando = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final cats = ref.watch(categoriasProvider);
    final etiquetas = ref.watch(etiquetasProvider);
    return Scaffold(
      appBar: AppBar(title: Text(esNueva ? 'Nueva prenda' : 'Editar prenda')),
      body: cats.when(
        loading: () => const Center(child: CircularProgressIndicator()),
        error: (e, _) => VistaError(error: e, reintentar: () => ref.invalidate(categoriasProvider)),
        data: (listaCats) {
          final listaUsos = etiquetas.valueOrNull ?? [];
          return Form(
            key: _form,
            child: ListView(padding: const EdgeInsets.all(16), children: [
              if (esNueva) _tarjetaFoto(),
              const SizedBox(height: 12),
              TextFormField(
                controller: nombre,
                decoration: const InputDecoration(labelText: 'Nombre *'),
                validator: (v) => (v == null || v.trim().isEmpty) ? 'Obligatorio' : null,
              ),
              const SizedBox(height: 12),
              DropdownButtonFormField<int>(
                key: ValueKey('cat$_versionCategoria'),
                initialValue: categoriaId,
                isExpanded: true,
                decoration: const InputDecoration(labelText: 'Categoría *'),
                items: [
                  for (final c in listaCats)
                    DropdownMenuItem(value: c.id, child: Text('${nombresGrupo[c.grupo] ?? c.grupo} › ${c.nombre}')),
                ],
                onChanged: (v) => _alCambiarCategoria(v, listaCats, listaUsos),
                validator: (v) => v == null ? 'Elige una categoría' : null,
              ),
              const SizedBox(height: 16),
              Row(children: [
                Text('Tipo de uso', style: Theme.of(context).textTheme.titleSmall),
                const SizedBox(width: 8),
                if (analisis != null) const Chip(avatar: Icon(Icons.auto_awesome, size: 16), label: Text('Sugerido por IA')),
              ]),
              Wrap(spacing: 6, runSpacing: 4, children: [
                for (final u in listaUsos)
                  FilterChip(
                    label: Text(u.nombre),
                    selected: usos.contains(u.id),
                    onSelected: (s) => setState(() {
                      usosTocados = true;
                      s ? usos.add(u.id) : usos.remove(u.id);
                    }),
                  ),
                ActionChip(avatar: const Icon(Icons.add, size: 18), label: const Text('Otro'), onPressed: _nuevoUso),
              ]),
              const SizedBox(height: 16),
              Row(children: [
                Expanded(child: TextFormField(controller: marca, decoration: const InputDecoration(labelText: 'Marca'))),
                const SizedBox(width: 12),
                SizedBox(width: 110, child: TextFormField(controller: talla, decoration: const InputDecoration(labelText: 'Talla'))),
              ]),
              const SizedBox(height: 12),
              TextFormField(
                controller: color,
                decoration: InputDecoration(
                  labelText: 'Color principal',
                  prefixIcon: Padding(
                    padding: const EdgeInsets.all(12),
                    child: CircleAvatar(radius: 10, backgroundColor: colorDesdeHex(colorHex)),
                  ),
                ),
              ),
              const SizedBox(height: 12),
              SegmentedButton<String>(
                segments: const [
                  ButtonSegment(value: 'todo', label: Text('Todo el año')),
                  ButtonSegment(value: 'calido', label: Text('Calor')),
                  ButtonSegment(value: 'frio', label: Text('Frío')),
                ],
                selected: {temporada},
                onSelectionChanged: (s) => setState(() => temporada = s.first),
              ),
              const SizedBox(height: 12),
              Row(children: [
                Expanded(child: TextFormField(controller: material, decoration: const InputDecoration(labelText: 'Material'))),
                const SizedBox(width: 12),
                Expanded(
                  child: TextFormField(
                    controller: precio,
                    keyboardType: TextInputType.number,
                    decoration: const InputDecoration(labelText: 'Precio (COP)', prefixText: '\$ '),
                  ),
                ),
              ]),
              const SizedBox(height: 12),
              TextFormField(controller: notas, maxLines: 2, decoration: const InputDecoration(labelText: 'Notas')),
              SwitchListTile(
                contentPadding: EdgeInsets.zero,
                title: const Text('Favorita'),
                value: favorita,
                onChanged: (v) => setState(() => favorita = v),
              ),
              const SizedBox(height: 8),
              FilledButton.icon(
                onPressed: guardando || analizando ? null : () => _guardar(listaCats, listaUsos),
                icon: guardando
                    ? const SizedBox(width: 18, height: 18, child: CircularProgressIndicator(strokeWidth: 2))
                    : const Icon(Icons.save_outlined),
                label: Text(esNueva ? 'Guardar y tomar más fotos' : 'Guardar cambios'),
                style: FilledButton.styleFrom(padding: const EdgeInsets.all(14)),
              ),
            ]),
          );
        },
      ),
    );
  }

  Widget _tarjetaFoto() {
    if (foto == null) {
      return OutlinedButton.icon(
        onPressed: _primeraFoto,
        icon: const Icon(Icons.add_a_photo_outlined),
        label: const Padding(padding: EdgeInsets.all(20), child: Text('Tomar la primera foto (de frente)')),
      );
    }
    final conf = ((analisis?['confianza'] ?? 0) as num) * 100;
    return Card(
      clipBehavior: Clip.antiAlias,
      child: Row(children: [
        SizedBox(width: 110, height: 130, child: Image.memory(foto!, fit: BoxFit.cover)),
        Expanded(
          child: Padding(
            padding: const EdgeInsets.all(12),
            child: analizando
                ? const Row(children: [
                    SizedBox(width: 20, height: 20, child: CircularProgressIndicator(strokeWidth: 2)),
                    SizedBox(width: 12),
                    Expanded(child: Text('Analizando la prenda con IA…')),
                  ])
                : Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                    Text(analisis == null ? 'Sin análisis' : 'La IA sugiere: ${analisis!['categoria_sugerida']?['nombre'] ?? '—'}',
                        style: const TextStyle(fontWeight: FontWeight.w600)),
                    if (analisis != null) Text('Confianza ${conf.toStringAsFixed(0)} %. Puedes corregirla abajo.'),
                    TextButton(onPressed: _primeraFoto, child: const Text('Cambiar foto')),
                  ]),
          ),
        ),
      ]),
    );
  }
}
