import 'package:flutter/material.dart';
import 'package:flutter/services.dart';

import 'api.dart';
import 'scanner.dart';
import 'screens/home_screen.dart';
import 'screens/login_screen.dart';
import 'screens/setup_screen.dart';
import 'theme.dart';

Future<void> main() async {
  WidgetsFlutterBinding.ensureInitialized();
  await SystemChrome.setPreferredOrientations([DeviceOrientation.portraitUp]);
  await Api.instance.load();
  runApp(const GateDockApp());
}

class GateDockApp extends StatelessWidget {
  const GateDockApp({super.key});

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: 'Gate & Dock',
      debugShowCheckedModeBanner: false,
      theme: Brand.theme(),
      home: const StartScreen(),
    );
  }
}

/// Decides the first screen: server setup -> sign in -> home.
class StartScreen extends StatefulWidget {
  const StartScreen({super.key});

  @override
  State<StartScreen> createState() => _StartScreenState();
}

class _StartScreenState extends State<StartScreen> {
  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) => _route());
  }

  Future<void> _route() async {
    final api = Api.instance;
    Widget next;
    if (api.baseUrl.isEmpty) {
      next = const SetupScreen();
    } else if (api.token.isEmpty) {
      next = const LoginScreen();
    } else {
      try {
        final u = await api.me();
        await api.saveSession(api.token, u);
        await api.loadConfig();
        next = (u['must_change_password'] == true) ? const LoginScreen(forcePasswordChange: true) : const HomeScreen();
      } on ApiException catch (e) {
        if (e.status == 401) await api.clearSession();
        next = const LoginScreen();
      } catch (_) {
        next = const LoginScreen();
      }
    }
    ScannerService.instance.start();
    if (!mounted) return;
    Navigator.of(context).pushReplacement(MaterialPageRoute(builder: (_) => next));
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      body: Container(
        decoration: const BoxDecoration(gradient: Brand.gradient),
        child: Center(child: Image.asset('assets/icon/isens_logo_white.png', width: 180)),
      ),
    );
  }
}
