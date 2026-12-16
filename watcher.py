#!/usr/bin/env python3
"""
watcher.py
Escucha cambios en una carpeta y ejecuta el comando especificado.

Uso:
    python watcher.py <ruta_carpeta> "<comando>" [opciones]

Ejemplo:
    python watcher.py "D:\scenes" "python convert_to_webp.py D:\scenes --delete --quality=100"
"""

import argparse
import os
import subprocess
import sys
import time
from pathlib import Path
from threading import Timer
from fnmatch import fnmatch

try:
    from watchdog.observers import Observer
    from watchdog.events import FileSystemEventHandler
except ImportError:
    print("❌ watchdog no está instalado. Ejecuta: pip install watchdog")
    sys.exit(1)


class DebouncedCommandHandler(FileSystemEventHandler):
    def __init__(self, command: str, debounce_seconds: float, patterns: list[str]):
        self.command = command
        self.debounce_seconds = debounce_seconds
        self.patterns = patterns
        self.timer = None
        self.last_triggered_by = None

    def on_any_event(self, event):
        # Ignorar eventos de directorios
        if event.is_directory:
            return

        # Comprobar si el archivo coincide con los patrones
        file_path = Path(event.src_path)
        if self.patterns and not any(fnmatch(file_path.name.lower(), pat.lower()) for pat in self.patterns):
            return

        # Ignorar cambios temporales o de metadatos comunes que no queremos capturar si no son necesarios
        # Pero en general capturamos modificado, creado, eliminado.
        if event.event_type in ("modified", "created", "deleted", "moved"):
            self.last_triggered_by = (event.event_type, event.src_path)
            self._schedule_command()

    def _schedule_command(self):
        if self.timer is not None:
            self.timer.cancel()
        self.timer = Timer(self.debounce_seconds, self._run_command)
        self.timer.start()

    def _run_command(self):
        print(f"\n🔔 Cambio detectado: [{self.last_triggered_by[0]}] en {self.last_triggered_by[1]}")
        print(f"🚀 Ejecutando: {self.command}\n")
        try:
            # Ejecutar el comando en la consola
            # Usamos shell=True para que pueda correr comandos de sistema, scripts de python, pipelines, etc.
            result = subprocess.run(self.command, shell=True, text=True)
            print(f"\n✅ Comando finalizado con código de salida: {result.returncode}")
        except Exception as e:
            print(f"❌ Error al ejecutar el comando: {e}")
        print("\n👀 Esperando nuevos cambios...")


def main():
    parser = argparse.ArgumentParser(
        description="Escucha cambios en una carpeta y ejecuta el comando especificado.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__
    )
    parser.add_argument("folder", type=str, help="Ruta de la carpeta a escuchar")
    parser.add_argument("command", type=str, help="Comando a ejecutar entre comillas")
    parser.add_argument("--debounce", type=float, default=1.5,
                        help="Tiempo de espera (en segundos) para agrupar cambios antes de ejecutar (default: 1.5)")
    parser.add_argument("--patterns", type=str, default="*",
                        help="Patrones de archivos a escuchar separados por comas (ejemplo: *.png,*.jpg) (default: *)")

    args = parser.parse_args()

    folder = Path(args.folder).resolve()
    if not folder.exists():
        print(f"❌ La carpeta no existe: {folder}")
        sys.exit(1)
    if not folder.is_dir():
        print(f"❌ La ruta no es una carpeta: {folder}")
        sys.exit(1)

    patterns = [p.strip() for p in args.patterns.split(",") if p.strip()]

    print(f"🔍 Inicializando Watcher...")
    print(f"📁 Carpeta: {folder}")
    print(f"🏷️  Patrones: {', '.join(patterns)}")
    print(f"⏱️  Debounce: {args.debounce} segundos")
    print(f"⚙️  Comando:  {args.command}")
    print("\n👀 Escuchando cambios... (Presiona Ctrl+C para salir)\n")

    event_handler = DebouncedCommandHandler(args.command, args.debounce, patterns)
    observer = Observer()
    observer.schedule(event_handler, path=str(folder), recursive=True)
    observer.start()

    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        print("\n🛑 Deteniendo watcher...")
        observer.stop()
    observer.join()


if __name__ == "__main__":
    main()
