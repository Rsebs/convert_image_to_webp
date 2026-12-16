#!/usr/bin/env python3
"""
convert_to_webp.py
Convierte imágenes de cualquier tipo a formato WebP de forma recursiva.

Uso:
    python convert_to_webp.py <ruta_carpeta> [opciones]
    python convert_to_webp.py /d/project/ --delete --quality=100

    Watcher:
        python watcher.py <ruta_carpeta> "<comando>" [opciones]
        python watcher.py "D:\project" 'python convert_to_webp.py "D:\project" --delete --quality=100'


    Converir canción mp3 a ogg
    ffmpeg -i cancion.mp3 -c:a libvorbis -q:a 5 cancion.ogg

Opciones:
    --quality   Calidad de compresión WebP (1-100, default: 85)
    --delete    Eliminar archivos originales tras la conversión
    --overwrite Sobreescribir archivos .webp existentes
    --dry-run   Simular conversión sin modificar archivos
"""

import argparse
import sys
from pathlib import Path

try:
    from PIL import Image
except ImportError:
    print("❌ Pillow no está instalado. Ejecuta: pip install Pillow")
    sys.exit(1)

# Formatos de imagen soportados
SUPPORTED_EXTENSIONS = {
    ".jpg", ".jpeg", ".png", ".gif", ".bmp",
    ".tiff", ".tif", ".ico", ".ppm", ".pgm",
    ".pbm", ".webp", ".avif", ".heic", ".heif",
}


def get_images(folder: Path) -> list[Path]:
    """Busca recursivamente todas las imágenes en la carpeta."""
    images = []
    for file in sorted(folder.rglob("*")):
        if file.is_file() and file.suffix.lower() in SUPPORTED_EXTENSIONS:
            images.append(file)
    return images


def convert_image(
    src: Path,
    quality: int,
    delete_original: bool,
    overwrite: bool,
    dry_run: bool,
) -> tuple[bool, str]:
    """
    Convierte una imagen a WebP.
    Retorna (éxito, mensaje).
    """
    dest = src.with_suffix(".webp")

    # Si ya es WebP, saltar
    if src.suffix.lower() == ".webp":
        return False, "omitida (ya es WebP)"

    # Si el destino ya existe y no se quiere sobreescribir
    if dest.exists() and not overwrite:
        return False, f"omitida (ya existe {dest.name})"

    if dry_run:
        return True, f"[dry-run] se convertiría → {dest.name}"

    try:
        with Image.open(src) as img:
            # Convertir a RGB si tiene canal alfa no soportado por algunos modos
            if img.mode in ("RGBA", "LA", "PA"):
                img.save(dest, "WEBP", quality=quality, method=6, lossless=False)
            elif img.mode == "P":
                img = img.convert("RGBA")
                img.save(dest, "WEBP", quality=quality, method=6, lossless=False)
            else:
                img = img.convert("RGB")
                img.save(dest, "WEBP", quality=quality, method=6)

        orig_size = src.stat().st_size
        new_size = dest.stat().st_size
        savings = (1 - new_size / orig_size) * 100 if orig_size > 0 else 0

        if delete_original:
            src.unlink()

        return True, f"→ {dest.name}  [{_fmt_size(orig_size)} → {_fmt_size(new_size)}, {savings:+.1f}%]"

    except Exception as e:
        return False, f"❌ error: {e}"


def _fmt_size(n: int) -> str:
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024:
            return f"{n:.1f} {unit}"
        n /= 1024
    return f"{n:.1f} TB"


def main():
    parser = argparse.ArgumentParser(
        description="Convierte imágenes a formato WebP de forma recursiva.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    parser.add_argument("folder", type=str, help="Ruta de la carpeta a procesar")
    parser.add_argument("--quality", type=int, default=85, metavar="1-100",
                        help="Calidad WebP (default: 85)")
    parser.add_argument("--delete", action="store_true",
                        help="Eliminar archivos originales tras convertir")
    parser.add_argument("--overwrite", action="store_true",
                        help="Sobreescribir archivos .webp existentes")
    parser.add_argument("--dry-run", action="store_true",
                        help="Simular sin modificar archivos")

    args = parser.parse_args()

    folder = Path(args.folder).resolve()
    if not folder.exists():
        print(f"❌ La carpeta no existe: {folder}")
        sys.exit(1)
    if not folder.is_dir():
        print(f"❌ La ruta no es una carpeta: {folder}")
        sys.exit(1)

    quality = max(1, min(100, args.quality))

    print(f"\n🔍 Buscando imágenes en: {folder}")
    if args.dry_run:
        print("⚠️  Modo dry-run activado — no se modificará ningún archivo\n")

    images = get_images(folder)

    if not images:
        print("No se encontraron imágenes compatibles.")
        sys.exit(0)

    print(f"📁 {len(images)} imagen(es) encontrada(s)\n")

    ok = 0
    skipped = 0
    errors = 0

    for img_path in images:
        rel = img_path.relative_to(folder)
        success, msg = convert_image(
            src=img_path,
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
    print(f"✅ Convertidas : {ok}")
    print(f"⏭️  Omitidas   : {skipped}")
    print(f"❌ Errores     : {errors}")
    if args.delete and ok > 0 and not args.dry_run:
        print(f"🗑️  Originales eliminados: {ok}")
    print()


if __name__ == "__main__":
    main()