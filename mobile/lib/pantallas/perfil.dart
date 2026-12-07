import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../api/api_client.dart';
import '../estado/providers.dart';
import '../widgets/comunes.dart';

/// Perfil (RF-03), usos personalizados (RF-32), cierre de sesión y eliminación de cuenta (RF-04).
class PantallaPerfil extends ConsumerStatefulWidget {
  const PantallaPerfil({super.key});
  @override
  ConsumerState<PantallaPerfil> createState() => _PantallaPerfilState();
}

class _PantallaPerfilState extends ConsumerState<PantallaPerfil> {
  final nombre = TextEditingController();
  final ciudad = TextEditingController();
  String? genero;
  bool cargado = false, guardando = false;

  Future<void> _guardar() async {
    setState(() => guardando = true);
    try {
      await ref.read(repoProvider).editarPerfil({
        'nombre': nombre.text.trim(),
        'ciudad': ciudad.text.trim().isEmpty ? null : ciudad.text.trim(),
        'genero_referencia': genero,
      });
      ref.invalidate(perfilProvider);
      if (mounted) mostrarMensaje(context, 'Perfil actualizado');
    } catch (e) {
      if (mounted) mostrarMensaje(context, e, error: true);
    } finally {
      if (mounted) setState(() => guardando = false);
    }
  }

  Future<void> _eliminarCuenta() async {
    final ok = await confirmar(
      context,
      'Eliminar cuenta',
      'Se borrarán de forma definitiva tu cuenta, todas tus prendas, fotos, outfits, viajes e historial. '
          'Esta acción no se puede deshacer.',
      accion: 'Eliminar todo',
    );
    if (!ok || !mounted) return;
    try {
      await ref.read(sesionProvider).eliminarCuenta();
      if (mounted) Navigator.of(context).popUntil((r) => r.isFirst);
    } catch (e) {
      if (mounted) mostrarMensaje(context, e, error: true);
    }
  }

  @override
  Widget build(BuildContext context) {
    final perfil = ref.watch(perfilProvider);
    final etiquetas = ref.watch(etiquetasProvider).valueOrNull ?? [];
    return Scaffold(
      appBar: AppBar(title: const Text('Perfil')),
      body: perfil.when(
        loading: () => const Center(child: CircularProgressIndicator()),
        error: (e, _) => VistaError(error: e, reintentar: () => ref.invalidate(perfilProvider)),
        data: (u) {
          if (!cargado) {
            nombre.text = u.nombre;
            ciudad.text = u.ciudad ?? '';
            genero = u.genero;
            cargado = true;
          }
          return ListView(padding: const EdgeInsets.all(16), children: [
            ListTile(
              contentPadding: EdgeInsets.zero,
              leading: CircleAvatar(child: Text(u.nombre.isNotEmpty ? u.nombre[0].toUpperCase() : '?')),
              title: Text(u.nombre),
              subtitle: Text(u.correo),
            ),
            const SizedBox(height: 12),
            TextField(controller: nombre, decoration: const InputDecoration(labelText: 'Nombre')),
            const SizedBox(height: 12),
            TextField(
              controller: ciudad,
              decoration: const InputDecoration(labelText: 'Ciudad', helperText: 'Se usa para el clima en las recomendaciones'),
            ),
            const SizedBox(height: 12),
            DropdownButtonFormField<String?>(
              initialValue: genero,
              decoration: const InputDecoration(labelText: 'Género de referencia (opcional)'),
              items: const [
                DropdownMenuItem(value: null, child: Text('Prefiero no decir')),
                DropdownMenuItem(value: 'femenino', child: Text('Femenino')),
                DropdownMenuItem(value: 'masculino', child: Text('Masculino')),
                DropdownMenuItem(value: 'neutro', child: Text('Neutro')),
              ],
              onChanged: (v) => genero = v,
            ),
            const SizedBox(height: 12),
            FilledButton(onPressed: guardando ? null : _guardar, child: const Text('Guardar')),
            const Divider(height: 32),
            Text('Usos personalizados', style: Theme.of(context).textTheme.titleMedium),
            if (etiquetas.where((e) => !e.predefinida).isEmpty)
              const Padding(padding: EdgeInsets.all(8), child: Text('Créalos al agregar o editar una prenda (botón "Otro").')),
            for (final e in etiquetas.where((e) => !e.predefinida))
              ListTile(
                title: Text(e.nombre),
                trailing: IconButton(
                  icon: const Icon(Icons.delete_outline),
                  onPressed: () async {
                    try {
                      await ref.read(repoProvider).borrarEtiquetaUso(e.id);
                      ref.invalidate(etiquetasProvider);
                    } catch (err) {
                      if (context.mounted) mostrarMensaje(context, err, error: true);
                    }
                  },
                ),
              ),
            const Divider(height: 32),
            ListTile(
              contentPadding: EdgeInsets.zero,
              leading: const Icon(Icons.dns_outlined),
              title: const Text('Servidor'),
              subtitle: Text(ApiClient.instancia.baseUrl),
            ),
            OutlinedButton.icon(
              onPressed: () async {
                await ref.read(sesionProvider).logout();
                if (context.mounted) Navigator.of(context).popUntil((r) => r.isFirst);
              },
              icon: const Icon(Icons.logout),
              label: const Text('Cerrar sesión'),
            ),
            const SizedBox(height: 8),
            TextButton.icon(
              onPressed: _eliminarCuenta,
              icon: Icon(Icons.delete_forever, color: Theme.of(context).colorScheme.error),
              label: Text('Eliminar mi cuenta y mis datos', style: TextStyle(color: Theme.of(context).colorScheme.error)),
            ),
          ]);
        },
      ),
    );
  }
}
