#!/usr/bin/env python3
"""
convert_to_ogg.py
Convierte archivos de audio de cualquier tipo a formato OGG (Vorbis) de forma recursiva.

Uso:
    python convert_to_ogg.py <ruta_carpeta> [opciones]
    python convert_to_ogg.py /d/project/sfx --delete --quality=3
    python convert_to_ogg.py /d/project/music --delete --quality=7

Uso watcher:
    python watcher.py <ruta_carpeta> "<comando>" [opciones]
    python watcher.py "D:\project\sfx" 'python convert_to_ogg.py "D:\project\sfx" --delete --quality=3'
    python watcher.py "D:\project\music" 'python convert_to_ogg.py "D:\project\music" --delete --quality=7'

Opciones:
    --quality   Calidad de compresión Vorbis (-1 a 10, default: 5)
    --delete    Eliminar archivos originales tras la conversión
    --overwrite Sobreescribir archivos .ogg existentes
    --dry-run   Simular conversión sin modificar archivos

Qualities:
1	~80 kbps	Voz, podcasts
3	~112 kbps	Uso general
5	~160 kbps	Default
7	~224 kbps	Música
10	~500 kbps	Archivado
"""

import argparse
import sys
import subprocess
import shutil
from pathlib import Path

# Formatos de audio soportados
SUPPORTED_EXTENSIONS = {
    ".mp3", ".wav", ".flac", ".aac", ".m4a", ".mp4",
    ".wma", ".aiff", ".aif", ".opus", ".ogg", ".oga",
    ".amr", ".ra", ".rm", ".ac3", ".dts", ".mka",
    ".ape", ".wv", ".tta", ".spx",
}


def check_ffmpeg() -> bool:
    """Verifica que ffmpeg esté disponible en el sistema."""
    return shutil.which("ffmpeg") is not None


def get_audio_files(folder: Path) -> list[Path]:
    """Busca recursivamente todos los audios en la carpeta."""
    files = []
    for file in sorted(folder.rglob("*")):
        if file.is_file() and file.suffix.lower() in SUPPORTED_EXTENSIONS:
            files.append(file)
    return files


def get_file_duration(src: Path) -> str:
    """Obtiene la duración del audio usando ffprobe."""
    try:
        result = subprocess.run(
            [
                "ffprobe", "-v", "error",
                "-show_entries", "format=duration",
                "-of", "default=noprint_wrappers=1:nokey=1",
                str(src),
            ],
            capture_output=True,
            text=True,
            timeout=10,
        )
        seconds = float(result.stdout.strip())
        m, s = divmod(int(seconds), 60)
        h, m = divmod(m, 60)
        return f"{h:02d}:{m:02d}:{s:02d}" if h else f"{m:02d}:{s:02d}"
    except Exception:
        return "??:??"


def convert_audio(
    src: Path,
    quality: float,
    delete_original: bool,
    overwrite: bool,
    dry_run: bool,
) -> tuple[bool, str]:
    """
    Convierte un archivo de audio a OGG Vorbis.
    Retorna (éxito, mensaje).
    """
    dest = src.with_suffix(".ogg")

    # Si ya es OGG/OGA, saltar
    if src.suffix.lower() in (".ogg", ".oga"):
        return False, "omitida (ya es OGG)"

    # Si el destino ya existe y no se quiere sobreescribir
    if dest.exists() and not overwrite:
        return False, f"omitida (ya existe {dest.name})"

    if dry_run:
        duration = get_file_duration(src)
        return True, f"[dry-run] se convertiría → {dest.name}  [{duration}]"

    try:
        cmd = [
            "ffmpeg",
            "-y" if overwrite else "-n",
            "-i", str(src),
            "-c:a", "libvorbis",
            "-q:a", str(quality),
            "-vn",                   # descartar streams de video
            str(dest),
        ]

        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=300,
        )

        if result.returncode != 0:
            # Extraer última línea relevante del error de ffmpeg
            err_lines = [l for l in result.stderr.splitlines() if l.strip()]
            err_msg = err_lines[-1] if err_lines else "error desconocido"
            return False, f"❌ error: {err_msg}"

        orig_size = src.stat().st_size
        new_size = dest.stat().st_size
        savings = (1 - new_size / orig_size) * 100 if orig_size > 0 else 0

        if delete_original:
            src.unlink()

        return True, f"→ {dest.name}  [{_fmt_size(orig_size)} → {_fmt_size(new_size)}, {savings:+.1f}%]"

    except subprocess.TimeoutExpired:
        if dest.exists():
            dest.unlink()
        return False, "❌ error: tiempo de espera agotado"
    except Exception as e:
        if dest.exists():
            dest.unlink()
        return False, f"❌ error: {e}"


def _fmt_size(n: int) -> str:
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024:
            return f"{n:.1f} {unit}"
        n /= 1024
    return f"{n:.1f} TB"


def main():
    parser = argparse.ArgumentParser(
        description="Convierte archivos de audio a formato OGG Vorbis de forma recursiva.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    parser.add_argument("folder", type=str, help="Ruta de la carpeta a procesar")
    parser.add_argument("--quality", type=float, default=5, metavar="-1..10",
                        help="Calidad Vorbis: -1 (mínima) a 10 (máxima) (default: 5 ≈ 160 kbps)")
    parser.add_argument("--delete", action="store_true",
                        help="Eliminar archivos originales tras convertir")
    parser.add_argument("--overwrite", action="store_true",
                        help="Sobreescribir archivos .ogg existentes")
    parser.add_argument("--dry-run", action="store_true",
                        help="Simular sin modificar archivos")

    args = parser.parse_args()

    # Verificar ffmpeg
    if not check_ffmpeg():
        print("❌ ffmpeg no está instalado o no está en el PATH.")
        print("   Instálalo con:")
        print("     Ubuntu/Debian : sudo apt install ffmpeg")
        print("     macOS         : brew install ffmpeg")
        print("     Windows       : https://ffmpeg.org/download.html")
        sys.exit(1)

    folder = Path(args.folder).resolve()
    if not folder.exists():
        print(f"❌ La carpeta no existe: {folder}")
        sys.exit(1)
    if not folder.is_dir():
        print(f"❌ La ruta no es una carpeta: {folder}")
        sys.exit(1)

    quality = max(-1, min(10, args.quality))

    print(f"\n🔍 Buscando audios en: {folder}")
    if args.dry_run:
        print("⚠️  Modo dry-run activado — no se modificará ningún archivo\n")

    audio_files = get_audio_files(folder)

    if not audio_files:
        print("No se encontraron archivos de audio compatibles.")
        sys.exit(0)

    print(f"🎵 {len(audio_files)} archivo(s) encontrado(s)  |  calidad Vorbis: {quality}\n")

    ok = 0
    skipped = 0
    errors = 0

    for audio_path in audio_files:
        rel = audio_path.relative_to(folder)
        success, msg = convert_audio(
            src=audio_path,
            quality=quality,
            delete_original=args.delete,
            overwrite=args.overwrite,
            dry_run=args.dry_run,
        )
        status = "✅" if success else ("⏭️ " if "omitida" in msg else "❌")
        print(f"  {status} {rel}  {msg}")

        if success:
            ok += 1
        elif "error" in msg:
            errors += 1
        else:
            skipped += 1

    print(f"\n{'─'*50}")
    print(f"✅ Convertidos : {ok}")
    print(f"⏭️  Omitidos   : {skipped}")
    print(f"❌ Errores     : {errors}")
    if args.delete and ok > 0 and not args.dry_run:
        print(f"🗑️  Originales eliminados: {ok}")
    print()


if __name__ == "__main__":
    main()