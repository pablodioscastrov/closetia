import 'package:closetia/api/modelos.dart';
import 'package:closetia/widgets/comunes.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  test('Prenda se construye desde el JSON de la API', () {
    final p = Prenda.fromJson({
      'id': 7,
      'nombre': 'Tenis blancos',
      'categoria_id': 3,
      'categoria': {
        'id': 3,
        'nombre': 'Tenis',
        'slug': 'tenis',
        'grupo': 'calzado',
        'categoria_padre_id': 1,
        'angulos_requeridos': ['lateral_ext', 'suela'],
        'usos_sugeridos': ['deportivo'],
      },
      'paleta': [],
      'temporada': 'todo',
      'estado': 'activa',
      'favorita': true,
      'precio': 250000,
      'imagenes': [
        {'id': 1, 'angulo': 'suela', 'analizada': true, 'tiene_sin_fondo': false},
        {'id': 2, 'angulo': 'lateral_ext', 'analizada': true, 'tiene_sin_fondo': true},
      ],
      'etiquetas_uso': [
        {'id': 2, 'nombre': 'Gimnasio / deportivo', 'slug': 'deportivo', 'predefinida': true}
      ],
      'veces_usada': 4,
      'ultimo_uso': '2026-11-20',
      'angulos_faltantes': [],
      'creada_en': '2026-11-01T10:00:00Z',
    });
    expect(p.categoria.grupo, 'calzado');
    expect(p.imagenPrincipal!.id, 2);
    expect(p.precio, 250000.0);
    expect(p.ultimoUso, DateTime(2026, 11, 20));
  });

  test('Viaje calcula cantidades y última recomendación', () {
    final v = Viaje.fromJson({
      'id': 1, 'nombre': 'Cartagena', 'destino': 'Cartagena', 'fecha_inicio': '2026-12-10', 'fecha_fin': '2026-12-14',
      'dias': 5, 'noches': 4, 'tipo': 'playa', 'actividades': ['playa'], 'modo': 'mixto',
      'lavanderia_disponible': false, 'estado': 'planeado', 'accesorios': [],
      'clima_resumen': {'ultima_recomendacion': {'outfits_posibles': 12}},
      'cantidades': [{'clave': 'superior', 'cantidad': 4}],
      'prendas': [{'prenda_id': 3, 'fija': true, 'origen': 'usuario', 'empacada': false, 'usada': false}],
      'outfits': [{'fecha': '2026-12-10', 'momento_del_dia': 'manana', 'outfit_id': null, 'prendas_ids': [3]}],
    });
    expect(v.cantidades['superior'], 4);
    expect(v.ultimaRecomendacion['outfits_posibles'], 12);
    expect(v.outfits.first.toJson()['fecha'], '2026-12-10');
  });

  test('Colores hexadecimales', () {
    expect(colorDesdeHex('#ff0000'), const Color(0xFFFF0000));
    expect(fechaIso(DateTime(2026, 1, 5)), '2026-01-05');
  });
}
