import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../api/modelos.dart';
import '../estado/providers.dart';
import '../widgets/comunes.dart';
import 'estadisticas.dart';
import 'perfil.dart';
import 'prenda_detalle.dart';
import 'prenda_form.dart';

/// Filtros del closet (RF-12, RF-35).
class FiltrosCloset {
  String? grupo, color, temporada, estado, q;
  String orden = 'recientes';
  bool soloFavoritas = false;
  Set<int> usos = {};

  Map<String, dynamic> aQuery() => {
        'grupo': grupo,
        'color': color,
        'temporada': temporada,
        'estado': estado,
        'q': q,
        'orden': orden,
        if (soloFavoritas) 'favorita': true,
        if (usos.isNotEmpty) 'uso_id': usos.toList(),
      };

  int get activos =>
      [color, temporada, estado].where((x) => x != null).length + (soloFavoritas ? 1 : 0) + usos.length + (orden != 'recientes' ? 1 : 0);
}

class PantallaCloset extends ConsumerStatefulWidget {
  const PantallaCloset({super.key});
  @override
  ConsumerState<PantallaCloset> createState() => _PantallaClosetState();
}

class _PantallaClosetState extends ConsumerState<PantallaCloset> {
  final filtros = FiltrosCloset();
  final busqueda = TextEditingController();
  Future<List<Prenda>>? _futuro;
  final Set<int> seleccion = {};
  bool buscando = false;

  @override
  void initState() {
    super.initState();
    _cargar();
  }

  void _cargar() => setState(() => _futuro = ref.read(repoProvider).prendas(filtros: filtros.aQuery()));

  Future<void> _refrescar() async {
    refrescarCloset(ref);
    _cargar();
    await _futuro;
  }

  Future<void> _abrirFiltros() async {
    final usos = await ref.read(etiquetasProvider.future);
    if (!mounted) return;
    await showModalBottomSheet(
      context: context,
      isScrollControlled: true,
      useSafeArea: true,
      builder: (c) => StatefulBuilder(builder: (c, set) {
        Widget chips<T>(String titulo, Map<T, String> opciones, T? actual, void Function(T?) cambiar) => Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(titulo, style: Theme.of(c).textTheme.titleSmall),
                Wrap(spacing: 6, children: [
                  for (final o in opciones.entries)
                    ChoiceChip(
                      label: Text(o.value),
                      selected: actual == o.key,
                      onSelected: (s) => set(() => cambiar(s ? o.key : null)),
                    ),
                ]),
                const SizedBox(height: 12),
              ],
            );
        return Padding(
          padding: EdgeInsets.fromLTRB(16, 16, 16, 16 + MediaQuery.of(c).viewInsets.bottom),
          child: SingleChildScrollView(
            child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
              Row(children: [
                Text('Filtros', style: Theme.of(c).textTheme.titleLarge),
                const Spacer(),
                TextButton(
                    onPressed: () => set(() {
                          filtros
                            ..color = null
                            ..temporada = null
                            ..estado = null
                            ..soloFavoritas = false
                            ..usos = {}
                            ..orden = 'recientes';
                        }),
                    child: const Text('Limpiar')),
              ]),
              Text('Tipo de uso', style: Theme.of(c).textTheme.titleSmall),
              Wrap(spacing: 6, children: [
                for (final u in usos)
                  FilterChip(
                    label: Text(u.nombre),
                    selected: filtros.usos.contains(u.id),
                    onSelected: (s) => set(() => s ? filtros.usos.add(u.id) : filtros.usos.remove(u.id)),
                  ),
              ]),
              const SizedBox(height: 12),
              chips('Color', {
                for (final c in ['negro', 'blanco', 'gris', 'azul', 'rojo', 'verde', 'beige', 'café', 'rosado', 'amarillo'])
                  c: c[0].toUpperCase() + c.substring(1)
              }, filtros.color, (v) => filtros.color = v),
              chips('Temporada', {'todo': 'Todo el año', 'calido': 'Calor', 'frio': 'Frío'}, filtros.temporada,
                  (v) => filtros.temporada = v),
              chips('Estado', {'activa': 'Disponibles', 'lavanderia': 'En lavandería', 'archivada': 'Archivadas'},
                  filtros.estado, (v) => filtros.estado = v),
              chips('Ordenar por', {
                'recientes': 'Recientes',
                'nombre': 'Nombre',
                'mas_usadas': 'Más usadas',
                'menos_usadas': 'Menos usadas'
              }, filtros.orden, (v) => filtros.orden = v ?? 'recientes'),
              SwitchListTile(
                contentPadding: EdgeInsets.zero,
                title: const Text('Solo favoritas'),
                value: filtros.soloFavoritas,
                onChanged: (v) => set(() => filtros.soloFavoritas = v),
              ),
              const SizedBox(height: 8),
              SizedBox(
                width: double.infinity,
                child: FilledButton(onPressed: () => Navigator.pop(c), child: const Text('Aplicar')),
              ),
            ]),
          ),
        );
      }),
    );
    _cargar();
  }

  Future<void> _cambiarUsoEnLote() async {
    final usos = await ref.read(etiquetasProvider.future);
    if (!mounted) return;
    final agregar = <int>{}, quitar = <int>{};
    final ok = await showDialog<bool>(
      context: context,
      builder: (c) => StatefulBuilder(
        builder: (c, set) => AlertDialog(
          title: Text('Cambiar uso de ${seleccion.length} prendas'),
          content: SingleChildScrollView(
            child: Column(mainAxisSize: MainAxisSize.min, children: [
              for (final u in usos)
                ListTile(
                  title: Text(u.nombre),
                  trailing: SegmentedButton<int>(
                    showSelectedIcon: false,
                    segments: const [
                      ButtonSegment(value: -1, icon: Icon(Icons.remove)),
                      ButtonSegment(value: 0, label: Text('=')),
                      ButtonSegment(value: 1, icon: Icon(Icons.add)),
                    ],
                    selected: {agregar.contains(u.id) ? 1 : (quitar.contains(u.id) ? -1 : 0)},
                    onSelectionChanged: (s) => set(() {
                      agregar.remove(u.id);
                      quitar.remove(u.id);
                      if (s.first == 1) agregar.add(u.id);
                      if (s.first == -1) quitar.add(u.id);
                    }),
                  ),
                ),
            ]),
          ),
          actions: [
            TextButton(onPressed: () => Navigator.pop(c, false), child: const Text('Cancelar')),
            FilledButton(onPressed: () => Navigator.pop(c, true), child: const Text('Aplicar')),
          ],
        ),
      ),
    );
    if (ok != true) return;
    try {
      await ref.read(repoProvider).usosEnLote(seleccion.toList(), agregar: agregar.toList(), quitar: quitar.toList());
      setState(seleccion.clear);
      await _refrescar();
    } catch (e) {
      if (mounted) mostrarMensaje(context, e, error: true);
    }
  }

  Future<void> _nuevaPrenda() async {
    final creada = await Navigator.push<bool>(context, MaterialPageRoute(builder: (_) => const PantallaPrendaForm()));
    if (creada == true) await _refrescar();
  }

  @override
  Widget build(BuildContext context) {
    final modoSeleccion = seleccion.isNotEmpty;
    return Scaffold(
      appBar: AppBar(
        leading: modoSeleccion ? IconButton(icon: const Icon(Icons.close), onPressed: () => setState(seleccion.clear)) : null,
        title: modoSeleccion
            ? Text('${seleccion.length} seleccionadas')
            : buscando
                ? TextField(
                    controller: busqueda,
                    autofocus: true,
                    decoration: const InputDecoration(hintText: 'Buscar prendas…', border: InputBorder.none),
                    onSubmitted: (v) {
                      filtros.q = v.trim();
                      _cargar();
                    },
                  )
                : const Text('Mi closet'),
        actions: modoSeleccion
            ? [IconButton(tooltip: 'Cambiar uso', onPressed: _cambiarUsoEnLote, icon: const Icon(Icons.label_outline))]
            : [
                IconButton(
                  icon: Icon(buscando ? Icons.search_off : Icons.search),
                  onPressed: () => setState(() {
                    buscando = !buscando;
                    if (!buscando) {
                      busqueda.clear();
                      filtros.q = null;
                      _cargar();
                    }
                  }),
                ),
                IconButton(
                  icon: Badge(isLabelVisible: filtros.activos > 0, label: Text('${filtros.activos}'), child: const Icon(Icons.tune)),
                  onPressed: _abrirFiltros,
                ),
                IconButton(
                  tooltip: 'Estadísticas',
                  icon: const Icon(Icons.insights_outlined),
                  onPressed: () => Navigator.push(context, MaterialPageRoute(builder: (_) => const PantallaEstadisticas())),
                ),
                IconButton(
                  tooltip: 'Perfil',
                  icon: const Icon(Icons.account_circle_outlined),
                  onPressed: () => Navigator.push(context, MaterialPageRoute(builder: (_) => const PantallaPerfil())),
                ),
              ],
      ),
      floatingActionButton: FloatingActionButton.extended(
        onPressed: _nuevaPrenda,
        icon: const Icon(Icons.add_a_photo_outlined),
        label: const Text('Agregar prenda'),
      ),
      body: Column(children: [
        SizedBox(
          height: 52,
          child: ListView(
            scrollDirection: Axis.horizontal,
            padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 6),
            children: [
              Padding(
                padding: const EdgeInsets.symmetric(horizontal: 4),
                child: ChoiceChip(
                  label: const Text('Todo'),
                  selected: filtros.grupo == null,
                  onSelected: (_) {
                    filtros.grupo = null;
                    _cargar();
                  },
                ),
              ),
              for (final g in nombresGrupo.entries)
                Padding(
                  padding: const EdgeInsets.symmetric(horizontal: 4),
                  child: ChoiceChip(
                    label: Text(g.value),
                    selected: filtros.grupo == g.key,
                    onSelected: (_) {
                      filtros.grupo = g.key;
                      _cargar();
                    },
                  ),
                ),
            ],
          ),
        ),
        Expanded(
          child: FutureBuilder<List<Prenda>>(
            future: _futuro,
            builder: (context, snap) {
              if (snap.connectionState != ConnectionState.done) return const Center(child: CircularProgressIndicator());
              if (snap.hasError) return VistaError(error: snap.error!, reintentar: _cargar);
              final lista = snap.data!;
              if (lista.isEmpty) {
                return VistaVacia(
                  icono: Icons.checkroom,
                  texto: filtros.activos > 0 || filtros.grupo != null || (filtros.q ?? '').isNotEmpty
                      ? 'No hay prendas con esos filtros.'
                      : 'Tu closet está vacío.\nToma fotos de tus prendas para empezar.',
                  accion: FilledButton.icon(onPressed: _nuevaPrenda, icon: const Icon(Icons.add), label: const Text('Agregar prenda')),
                );
              }
              return RefreshIndicator(
                onRefresh: _refrescar,
                child: GridView.builder(
                  padding: const EdgeInsets.fromLTRB(8, 0, 8, 96),
                  gridDelegate: const SliverGridDelegateWithMaxCrossAxisExtent(maxCrossAxisExtent: 200, childAspectRatio: 0.72),
                  itemCount: lista.length,
                  itemBuilder: (_, i) {
                    final p = lista[i];
                    return GestureDetector(
                      onLongPress: () => setState(() => seleccion.add(p.id)),
                      child: TarjetaPrenda(
                        prenda: p,
                        seleccionada: seleccion.contains(p.id),
                        insignia: p.angulosFaltantes.isNotEmpty
                            ? Tooltip(
                                message: 'Faltan ${p.angulosFaltantes.length} fotos',
                                child: const CircleAvatar(radius: 11, child: Icon(Icons.photo_camera, size: 13)),
                              )
                            : null,
                        onTap: () async {
                          if (modoSeleccion) {
                            setState(() => seleccion.contains(p.id) ? seleccion.remove(p.id) : seleccion.add(p.id));
                            return;
                          }
                          await Navigator.push(context, MaterialPageRoute(builder: (_) => PantallaPrendaDetalle(prendaId: p.id)));
                          await _refrescar();
                        },
                      ),
                    );
                  },
                ),
              );
            },
          ),
        ),
      ]),
    );
  }
}
