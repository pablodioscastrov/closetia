// Prueba de carga de ClosetIA con k6 (fase 6, sección 10 del proyecto).
//
// Requisitos: sistema levantado (docker compose up) y datos demo (python scripts/cargar_demo.py).
// Ejecutar:
//   k6 run tests/carga/closetia.k6.js
//   docker run --rm -i --network host -v "$PWD/tests/carga:/carga" grafana/k6 run /carga/closetia.k6.js
// Variables: BASE_URL (por defecto http://localhost:8000), CORREO, CLAVE.
//
// Umbrales = requerimientos no funcionales:
//   RNF-01: consultas normales p95 < 500 ms; análisis de imagen p95 < 5 s.
//   RNF-06: menos de 1 % de errores.

import http from 'k6/http';
import { check, group, sleep } from 'k6';
import encoding from 'k6/encoding';

const BASE = (__ENV.BASE_URL || 'http://localhost:8000') + '/api/v1';
const CORREO = __ENV.CORREO || 'demo@closetia.co';
const CLAVE = __ENV.CLAVE || 'Demo12345';

// PNG de 1x1 px (rojo). Suficiente para medir el camino completo de subida y análisis.
const PNG = encoding.b64decode(
  'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAIAAACQd1PeAAAADElEQVR4nGP4z8AAAAMBAQDJ/pLvAAAAAElFTkSuQmCC',
  'std',
);

export const options = {
  scenarios: {
    consultas: {
      executor: 'ramping-vus',
      exec: 'consultas',
      startVUs: 1,
      stages: [
        { duration: '30s', target: 20 },
        { duration: '1m', target: 20 },
        { duration: '15s', target: 0 },
      ],
    },
    imagenes_y_ia: {
      executor: 'constant-vus',
      exec: 'imagenesYRecomendaciones',
      vus: 3,
      duration: '1m30s',
      startTime: '10s',
    },
  },
  thresholds: {
    'http_req_duration{tipo:consulta}': ['p(95)<500'],
    'http_req_duration{tipo:analisis}': ['p(95)<5000'],
    http_req_failed: ['rate<0.01'],
  },
};

export function setup() {
  const r = http.post(`${BASE}/auth/login`, JSON.stringify({ correo: CORREO, contrasena: CLAVE }), {
    headers: { 'Content-Type': 'application/json' },
  });
  if (r.status !== 200) {
    throw new Error(`No se pudo iniciar sesión (${r.status}). ¿Ejecutó scripts/cargar_demo.py?`);
  }
  return { token: r.json('access_token') };
}

function auth(data, tipo) {
  return { headers: { Authorization: `Bearer ${data.token}` }, tags: { tipo } };
}

export function consultas(data) {
  group('consultas del closet', () => {
    const p = http.get(`${BASE}/prendas?tamano=30`, auth(data, 'consulta'));
    check(p, { 'prendas 200': (r) => r.status === 200 });
    check(http.get(`${BASE}/outfits`, auth(data, 'consulta')), { 'outfits 200': (r) => r.status === 200 });
    check(http.get(`${BASE}/usos`, auth(data, 'consulta')), { 'usos 200': (r) => r.status === 200 });
    check(http.get(`${BASE}/estadisticas/closet`, auth(data, 'consulta')), {
      'estadísticas 200': (r) => r.status === 200,
    });
    check(http.get(`${BASE}/categorias`, auth(data, 'consulta')), { 'categorías 200': (r) => r.status === 200 });
  });
  sleep(1);
}

export function imagenesYRecomendaciones(data) {
  group('análisis de imagen', () => {
    const r = http.post(
      `${BASE}/prendas/analizar`,
      { archivo: http.file(PNG, 'prenda.png', 'image/png') },
      auth(data, 'analisis'),
    );
    check(r, { 'analizar 200': (x) => x.status === 200 });
  });
  group('recomendaciones', () => {
    const params = auth(data, 'analisis');
    params.headers['Content-Type'] = 'application/json';
    const r = http.post(
      `${BASE}/recomendaciones/outfits`,
      JSON.stringify({ ocasion: 'casual', cantidad: 3 }),
      params,
    );
    check(r, { 'recomendar 200': (x) => x.status === 200 });
  });
  sleep(2);
}
