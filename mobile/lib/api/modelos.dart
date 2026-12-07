// Modelos de datos que reflejan los DTOs de la API (/api/v1).

int _i(dynamic v) => v is int ? v : int.parse(v.toString());
double? _d(dynamic v) => v == null ? null : (v as num).toDouble();
List<T> _lista<T>(dynamic v, T Function(Map<String, dynamic>) f) =>
    (v as List? ?? []).map((e) => f(Map<String, dynamic>.from(e as Map))).toList();
DateTime? _fecha(dynamic v) => v == null ? null : DateTime.parse(v.toString());

String fechaIso(DateTime d) =>
    '${d.year.toString().padLeft(4, '0')}-${d.month.toString().padLeft(2, '0')}-${d.day.toString().padLeft(2, '0')}';

const meses = ['ene', 'feb', 'mar', 'abr', 'may', 'jun', 'jul', 'ago', 'sep', 'oct', 'nov', 'dic'];
String fechaCorta(DateTime d) => '${d.day} ${meses[d.month - 1]} ${d.year}';

/// Nombre legible de cada ángulo de captura (RF-06).
const nombresAngulo = {
  'frente': 'Frente',
  'atras': 'Atrás',
  'lateral_izq': 'Lateral',
  'lateral_der': 'Lateral derecho',
  'lateral_ext': 'Lateral externo',
  'lateral_int': 'Lateral interno',
  'arriba': 'Parte superior',
  'abajo': 'Parte inferior',
  'suela': 'Suela',
  'detalle': 'Detalle',
};

const instruccionesAngulo = {
  'frente': 'Extiende la prenda sobre una superficie lisa y tómala de frente.',
  'atras': 'Dale la vuelta y toma la parte de atrás completa.',
  'lateral_izq': 'Dobla la prenda por la mitad o tómala de lado.',
  'lateral_der': 'Toma el otro costado de la prenda.',
  'lateral_ext': 'Pon el zapato de lado, mostrando la cara exterior.',
  'lateral_int': 'Gira el zapato y muestra la cara interior.',
  'arriba': 'Toma la foto desde arriba, mirando hacia abajo.',
  'abajo': 'Toma la parte de abajo de la prenda.',
  'suela': 'Voltea el zapato y fotografía la suela.',
  'detalle': 'Acércate al cuello, estampado, bolsillo o etiqueta.',
};

const nombresGrupo = {
  'superior': 'Parte superior',
  'exterior': 'Exteriores',
  'inferior': 'Parte inferior',
  'completo': 'Completas',
  'calzado': 'Calzado',
  'interior': 'Ropa interior',
  'medias': 'Medias',
  'accesorio': 'Accesorios',
};

class Categoria {
  final int id;
  final String nombre, slug, grupo;
  final List<String> angulos, usosSugeridos;
  Categoria.fromJson(Map<String, dynamic> j)
      : id = _i(j['id']),
        nombre = j['nombre'],
        slug = j['slug'],
        grupo = j['grupo'],
        angulos = List<String>.from(j['angulos_requeridos'] ?? []),
        usosSugeridos = List<String>.from(j['usos_sugeridos'] ?? []);
}

class EtiquetaUso {
  final int id;
  final String nombre, slug;
  final bool predefinida;
  EtiquetaUso.fromJson(Map<String, dynamic> j)
      : id = _i(j['id']),
        nombre = j['nombre'],
        slug = j['slug'],
        predefinida = j['predefinida'] ?? false;
}

class ImagenPrenda {
  final int id;
  final String angulo;
  final bool analizada, tieneSinFondo;
  ImagenPrenda.fromJson(Map<String, dynamic> j)
      : id = _i(j['id']),
        angulo = j['angulo'],
        analizada = j['analizada'] ?? false,
        tieneSinFondo = j['tiene_sin_fondo'] ?? false;
}

class Prenda {
  final int id, categoriaId, vecesUsada;
  final String nombre, temporada, estado;
  final String? marca, talla, colorPrincipal, colorHex, material, notas;
  final double? precio;
  final bool favorita;
  final Categoria categoria;
  final List<ImagenPrenda> imagenes;
  final List<EtiquetaUso> usos;
  final List<String> angulosFaltantes;
  final DateTime? ultimoUso;
  final Map<String, dynamic> json;

  Prenda.fromJson(Map<String, dynamic> j)
      : json = j,
        id = _i(j['id']),
        categoriaId = _i(j['categoria_id']),
        vecesUsada = j['veces_usada'] ?? 0,
        nombre = j['nombre'],
        temporada = j['temporada'] ?? 'todo',
        estado = j['estado'] ?? 'activa',
        marca = j['marca'],
        talla = j['talla'],
        colorPrincipal = j['color_principal'],
        colorHex = j['color_hex'],
        material = j['material'],
        notas = j['notas'],
        precio = _d(j['precio']),
        favorita = j['favorita'] ?? false,
        categoria = Categoria.fromJson(Map<String, dynamic>.from(j['categoria'])),
        imagenes = _lista(j['imagenes'], ImagenPrenda.fromJson),
        usos = _lista(j['etiquetas_uso'], EtiquetaUso.fromJson),
        angulosFaltantes = List<String>.from(j['angulos_faltantes'] ?? []),
        ultimoUso = _fecha(j['ultimo_uso']);

  ImagenPrenda? get imagenPrincipal {
    if (imagenes.isEmpty) return null;
    for (final a in ['frente', 'lateral_ext']) {
      for (final i in imagenes) {
        if (i.angulo == a) return i;
      }
    }
    return imagenes.first;
  }
}

class ItemOutfit {
  final int prendaId;
  double x, y, escala;
  ItemOutfit(this.prendaId, {this.x = 0.5, this.y = 0.5, this.escala = 1});
  ItemOutfit.fromJson(Map<String, dynamic> j)
      : prendaId = _i(j['prenda_id']),
        x = _d(j['x']) ?? 0.5,
        y = _d(j['y']) ?? 0.5,
        escala = _d(j['escala']) ?? 1;
  Map<String, dynamic> toJson() => {'prenda_id': prendaId, 'x': x, 'y': y, 'escala': escala};
}

class Outfit {
  final int id;
  final String nombre, origen;
  final String? ocasion;
  final List<ItemOutfit> items;
  Outfit.fromJson(Map<String, dynamic> j)
      : id = _i(j['id']),
        nombre = j['nombre'],
        origen = j['origen'] ?? 'manual',
        ocasion = j['ocasion'],
        items = _lista(j['items'], ItemOutfit.fromJson);
}

class Uso {
  final int id;
  final DateTime fecha;
  final int? outfitId, viajeId;
  final List<int> prendasIds;
  Uso.fromJson(Map<String, dynamic> j)
      : id = _i(j['id']),
        fecha = DateTime.parse(j['fecha']),
        outfitId = j['outfit_id'],
        viajeId = j['viaje_id'],
        prendasIds = List<int>.from(j['prendas_ids'] ?? []);
}

class Recomendacion {
  final int id;
  final List<int> prendasIds;
  final double puntaje;
  final List<String> explicacion;
  final String motor;
  Recomendacion.fromJson(Map<String, dynamic> j)
      : id = _i(j['id']),
        prendasIds = List<int>.from(j['prendas_ids']),
        puntaje = _d(j['puntaje']) ?? 0,
        explicacion = List<String>.from(j['explicacion'] ?? []),
        motor = j['motor'] ?? '';
}

class ViajePrenda {
  final int prendaId;
  final bool fija, empacada, usada;
  final String origen;
  ViajePrenda.fromJson(Map<String, dynamic> j)
      : prendaId = _i(j['prenda_id']),
        fija = j['fija'] ?? false,
        empacada = j['empacada'] ?? false,
        usada = j['usada'] ?? false,
        origen = j['origen'] ?? 'usuario';
}

class ViajeOutfit {
  final DateTime fecha;
  final String momento;
  final int? outfitId;
  final List<int> prendasIds;
  final String? actividad;
  ViajeOutfit({required this.fecha, this.momento = 'dia', this.outfitId, this.prendasIds = const [], this.actividad});
  ViajeOutfit.fromJson(Map<String, dynamic> j)
      : fecha = DateTime.parse(j['fecha']),
        momento = j['momento_del_dia'] ?? 'dia',
        outfitId = j['outfit_id'],
        prendasIds = List<int>.from(j['prendas_ids'] ?? []),
        actividad = j['actividad'];
  Map<String, dynamic> toJson() => {
        'fecha': fechaIso(fecha),
        'momento_del_dia': momento,
        'outfit_id': outfitId,
        'prendas_ids': prendasIds,
        'actividad': actividad,
      };
}

class Viaje {
  final int id, dias, noches;
  final String nombre, destino, tipo, modo, estado;
  final DateTime inicio, fin;
  final bool lavanderia;
  final List<String> actividades;
  final Map<String, dynamic> clima;
  final Map<String, int> cantidades;
  final List<ViajePrenda> prendas;
  final List<ViajeOutfit> outfits;
  final List<Map<String, dynamic>> accesorios;

  Viaje.fromJson(Map<String, dynamic> j)
      : id = _i(j['id']),
        dias = j['dias'],
        noches = j['noches'],
        nombre = j['nombre'],
        destino = j['destino'],
        tipo = j['tipo'],
        modo = j['modo'],
        estado = j['estado'],
        inicio = DateTime.parse(j['fecha_inicio']),
        fin = DateTime.parse(j['fecha_fin']),
        lavanderia = j['lavanderia_disponible'] ?? false,
        actividades = List<String>.from(j['actividades'] ?? []),
        clima = Map<String, dynamic>.from(j['clima_resumen'] ?? {}),
        cantidades = {
          for (final c in (j['cantidades'] as List? ?? [])) c['clave'] as String: _i(c['cantidad'])
        },
        prendas = _lista(j['prendas'], ViajePrenda.fromJson),
        outfits = _lista(j['outfits'], ViajeOutfit.fromJson),
        accesorios = (j['accesorios'] as List? ?? []).map((e) => Map<String, dynamic>.from(e as Map)).toList();

  Map<String, dynamic> get ultimaRecomendacion =>
      Map<String, dynamic>.from(clima['ultima_recomendacion'] as Map? ?? {});
}

class Usuario {
  final int id;
  final String correo, nombre;
  final String? ciudad, genero;
  final Map<String, dynamic> preferencias;
  Usuario.fromJson(Map<String, dynamic> j)
      : id = _i(j['id']),
        correo = j['correo'],
        nombre = j['nombre'],
        ciudad = j['ciudad'],
        genero = j['genero_referencia'],
        preferencias = Map<String, dynamic>.from(j['preferencias'] ?? {});
}
