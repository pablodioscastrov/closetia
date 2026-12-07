import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../api/api_client.dart';
import '../estado/providers.dart';
import '../widgets/comunes.dart';

class PantallaLogin extends ConsumerStatefulWidget {
  const PantallaLogin({super.key});
  @override
  ConsumerState<PantallaLogin> createState() => _PantallaLoginState();
}

class _PantallaLoginState extends ConsumerState<PantallaLogin> {
  final _form = GlobalKey<FormState>();
  final correo = TextEditingController();
  final clave = TextEditingController();
  final nombre = TextEditingController();
  final ciudad = TextEditingController();
  bool registro = false, cargando = false, acepta = false, verClave = false;

  Future<void> _enviar() async {
    if (!_form.currentState!.validate()) return;
    if (registro && !acepta) {
      mostrarMensaje(context, 'Debes aceptar la política de tratamiento de datos', error: true);
      return;
    }
    setState(() => cargando = true);
    try {
      final s = ref.read(sesionProvider);
      if (registro) {
        await s.registro({
          'correo': correo.text.trim(),
          'contrasena': clave.text,
          'nombre': nombre.text.trim(),
          'ciudad': ciudad.text.trim().isEmpty ? null : ciudad.text.trim(),
          'acepta_tratamiento_datos': acepta,
        });
      } else {
        await s.login(correo.text.trim(), clave.text);
      }
    } catch (e) {
      if (mounted) mostrarMensaje(context, e, error: true);
    } finally {
      if (mounted) setState(() => cargando = false);
    }
  }

  Future<void> _configurarServidor() async {
    final ctrl = TextEditingController(text: ApiClient.instancia.baseUrl);
    final url = await showDialog<String>(
      context: context,
      builder: (c) => AlertDialog(
        title: const Text('Servidor'),
        content: Column(mainAxisSize: MainAxisSize.min, children: [
          TextField(controller: ctrl, keyboardType: TextInputType.url, decoration: const InputDecoration(labelText: 'URL del backend')),
          const SizedBox(height: 8),
          const Text('Emulador: http://10.0.2.2:8000\nCelular en la misma red: http://IP-de-tu-PC:8000',
              style: TextStyle(fontSize: 12)),
        ]),
        actions: [
          TextButton(onPressed: () => Navigator.pop(c), child: const Text('Cancelar')),
          FilledButton(onPressed: () => Navigator.pop(c, ctrl.text), child: const Text('Guardar')),
        ],
      ),
    );
    if (url != null && url.isNotEmpty) {
      await ApiClient.instancia.cambiarServidor(url);
      if (mounted) setState(() {});
    }
  }

  Future<void> _verPolitica() => showDialog(
        context: context,
        builder: (c) => AlertDialog(
          title: const Text('Tratamiento de datos'),
          content: const SingleChildScrollView(
            child: Text(
              'ClosetIA guarda tu correo, nombre, ciudad y las fotos de tus prendas únicamente para '
              'prestarte el servicio de closet digital y recomendaciones. Las fotos solo las puedes ver tú, '
              'se transmiten cifradas (HTTPS) y se borran definitivamente si eliminas tu cuenta. '
              'Las fotos se analizan con el servicio de IA propio de la aplicación; no se venden ni se '
              'comparten con terceros. Puedes consultar, corregir o eliminar tus datos en cualquier momento '
              'desde tu perfil (Ley 1581 de 2012).',
            ),
          ),
          actions: [TextButton(onPressed: () => Navigator.pop(c), child: const Text('Entendido'))],
        ),
      );

  @override
  Widget build(BuildContext context) {
    final t = Theme.of(context);
    return Scaffold(
      appBar: AppBar(actions: [
        IconButton(tooltip: 'Servidor', onPressed: _configurarServidor, icon: const Icon(Icons.dns_outlined)),
      ]),
      body: SafeArea(
        child: Center(
          child: SingleChildScrollView(
            padding: const EdgeInsets.all(24),
            child: ConstrainedBox(
              constraints: const BoxConstraints(maxWidth: 420),
              child: Form(
                key: _form,
                child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
                  Icon(Icons.checkroom, size: 72, color: t.colorScheme.primary),
                  const SizedBox(height: 8),
                  Text('ClosetIA', textAlign: TextAlign.center, style: t.textTheme.headlineMedium),
                  Text('Tu armario digital con inteligencia artificial',
                      textAlign: TextAlign.center, style: t.textTheme.bodyMedium),
                  const SizedBox(height: 32),
                  if (registro) ...[
                    TextFormField(
                      controller: nombre,
                      decoration: const InputDecoration(labelText: 'Nombre', prefixIcon: Icon(Icons.person_outline)),
                      validator: (v) => (v == null || v.trim().isEmpty) ? 'Escribe tu nombre' : null,
                    ),
                    const SizedBox(height: 12),
                  ],
                  TextFormField(
                    controller: correo,
                    keyboardType: TextInputType.emailAddress,
                    autofillHints: const [AutofillHints.email],
                    decoration: const InputDecoration(labelText: 'Correo', prefixIcon: Icon(Icons.mail_outline)),
                    validator: (v) => (v == null || !v.contains('@')) ? 'Correo inválido' : null,
                  ),
                  const SizedBox(height: 12),
                  TextFormField(
                    controller: clave,
                    obscureText: !verClave,
                    decoration: InputDecoration(
                      labelText: 'Contraseña',
                      prefixIcon: const Icon(Icons.lock_outline),
                      suffixIcon: IconButton(
                        icon: Icon(verClave ? Icons.visibility_off : Icons.visibility),
                        onPressed: () => setState(() => verClave = !verClave),
                      ),
                      helperText: registro ? 'Mínimo 8 caracteres, con letras y números' : null,
                    ),
                    validator: (v) => (v == null || v.length < (registro ? 8 : 1)) ? 'Contraseña muy corta' : null,
                  ),
                  if (registro) ...[
                    const SizedBox(height: 12),
                    TextFormField(
                      controller: ciudad,
                      decoration: const InputDecoration(
                          labelText: 'Ciudad (para el clima)', prefixIcon: Icon(Icons.location_city_outlined)),
                    ),
                    CheckboxListTile(
                      value: acepta,
                      contentPadding: EdgeInsets.zero,
                      onChanged: (v) => setState(() => acepta = v ?? false),
                      title: const Text('Acepto el tratamiento de mis datos personales'),
                      subtitle: GestureDetector(
                        onTap: _verPolitica,
                        child: Text('Leer política', style: TextStyle(color: t.colorScheme.primary)),
                      ),
                    ),
                  ],
                  const SizedBox(height: 20),
                  FilledButton(
                    onPressed: cargando ? null : _enviar,
                    style: FilledButton.styleFrom(padding: const EdgeInsets.all(16)),
                    child: cargando
                        ? const SizedBox(height: 20, width: 20, child: CircularProgressIndicator(strokeWidth: 2))
                        : Text(registro ? 'Crear cuenta' : 'Iniciar sesión'),
                  ),
                  TextButton(
                    onPressed: () => setState(() => registro = !registro),
                    child: Text(registro ? '¿Ya tienes cuenta? Inicia sesión' : '¿No tienes cuenta? Regístrate'),
                  ),
                  const SizedBox(height: 8),
                  Text('Servidor: ${ApiClient.instancia.baseUrl}', textAlign: TextAlign.center, style: t.textTheme.bodySmall),
                ]),
              ),
            ),
          ),
        ),
      ),
    );
  }
}
