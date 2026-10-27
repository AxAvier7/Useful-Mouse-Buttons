# Botones Extra del Mouse

Aplicación de escritorio para Windows que permite asignar los botones laterales
del mouse (X1 y X2) y el botón central a una tecla o combinación de teclas.

Por ejemplo, se puede hacer que el botón lateral izquierdo ejecute `Ctrl+C` y
que el botón central ejecute `Ctrl+V`. Las asignaciones funcionan de forma
global, incluso cuando la ventana está cerrada y la aplicación sigue en segundo
plano.

## Características

- Asignación por botón: X1, X2 y botón central.
- Captura de combinaciones con `Ctrl`, `Shift`, `Alt` y `Win`.
- Opción de conservar la función original del botón.
- Guardado automático de la configuración.
- Icono en la bandeja del sistema para abrir o cerrar la aplicación.
- Inicio automático con Windows (opcional).
- Instancia única: al abrirla de nuevo se muestra la ventana existente.
- Sin dependencias externas: solo se usa la biblioteca estándar de Python.

## Requisitos

- Windows 10 u 11.
- Python 3.10 o superior con `tkinter` (incluido en la instalación oficial).
- No hace falta instalar paquetes adicionales.

Comprobar la instalación:

```powershell
python --version
python -c "import tkinter; print(tkinter.TkVersion)"
```

## Uso

1. Ejecuta `run.bat` o abre una terminal en esta carpeta y ejecuta:

   ```powershell
   python app.py
   ```

2. Pulsa **Agregar** o selecciona una fila y pulsa **Editar**.
3. Elige el botón del mouse en la lista o pulsa **Detectar botón** y haz clic
   con el botón que quieras asignar; se seleccionará solo.
4. Pulsa **Capturar combinación** y presiona la tecla o combinación deseada.
5. Decide si quieres conservar también la función original del botón.
6. Pulsa **Aceptar** y luego **Guardar**.

La ventana se puede cerrar con la X: la aplicación seguirá funcionando en
segundo plano. Para volver a abrirla, usa el icono de la bandeja del sistema o
ejecuta de nuevo `run.bat`.

Para cerrar la aplicación por completo, usa **Salir** en la ventana o en el menú
de la bandeja.

### Arranque con Windows

Marca **Iniciar con Windows** en la ventana principal. La aplicación se
registrará en el inicio del usuario actual y arrancará minimizada en la bandeja.

### Línea de comandos

```powershell
python app.py                 # Abre la ventana
python app.py --background    # Arranca solo en la bandeja
python app.py --quit          # Cierra la instancia en ejecución
```

## Configuración y registros

La configuración se guarda en:

```text
%APPDATA%\UsefulMouseButtons\config.json
```

El registro de la aplicación se guarda en:

```text
%APPDATA%\UsefulMouseButtons\app.log
```

Los archivos de ejecución temporales (token IPC) se eliminan al cerrar la
aplicación correctamente.

## Limitaciones

- Solo se detectan los botones X1, X2 y central. Los botones adicionales que el
  software del fabricante convierte en otras teclas no son visibles para la
  aplicación.
- Algunas aplicaciones ejecutadas como administrador pueden ignorar la entrada
  simulada. En ese caso, ejecuta esta aplicación también como administrador.
- `Ctrl+Alt+Supr` no se puede simular por motivos de seguridad de Windows.
- La captura de teclas debe hacerse con la ventana de la aplicación en primer
  plano.
- Si el mouse o su software ya remapea un botón, esta aplicación puede no
  recibir el evento original.

## Pruebas

```powershell
python -m unittest discover -v
```

## Crear un ejecutable

Instala PyInstaller y genera el ejecutable:

```powershell
python -m pip install pyinstaller
pyinstaller --noconsole --onefile --name BotonesExtraMouse --icon assets/icon.ico --add-data "assets;assets" app.py
```

El ejecutable se crea en `dist\BotonesExtraMouse.exe`. Si usas `--onefile`, el
arranque puede tardar unos segundos la primera vez.

## Estructura

```text
app.py                         Punto de entrada y ciclo de vida
useful_mouse_buttons/
  autostart.py                 Registro de inicio con Windows
  config.py                    Modelo y persistencia de la configuración
  gui.py                       Ventana principal y diálogo de asignación
  hotkeys.py                   Captura, normalización e inyección de teclas
  ipc.py                       Comunicación entre instancias
  mouse_hook.py                Hook global del mouse
  paths.py                     Rutas de datos y recursos
  service.py                   Lógica de asignaciones y hook
  tray.py                      Icono nativo de la bandeja
assets/icon.ico                Icono de la aplicación
tests/                         Pruebas unitarias
run.bat                        Inicio normal sin consola
run_debug.bat                  Inicio con consola para diagnóstico
```
