"""
descargar_pdf.py
================
Descarga imágenes secuenciales desde una URL plantilla y genera un PDF.

Instalación de dependencias:
    pip install requests Pillow tqdm

Uso rápido:
    python descargar_pdf.py --url "https://image.slidesharecdn.com/vidalschmill-disciplinainteligente-221121031934-7b9fdce2/85/Vidal-Schmill-Disciplina-inteligente-pdf-{num}-320.jpg"

Uso avanzado:
    python descargar_pdf.py \
        --url "https://image.slidesharecdn.com/vidalschmill-disciplinainteligente-221121031934-7b9fdce2/85/Vidal-Schmill-Disciplina-inteligente-pdf-{num}-320.jpg" \
        --inicio 1 \
        --max-paginas 363 \
        --salida ./salida \
        --pdf vidalschmill-disciplinainteligente.pdf \
        --errores-max 10 \
        --workers 8
"""

import argparse
import logging
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import requests
from PIL import Image
from tqdm import tqdm

# ---------------------------------------------------------------------------
# Configuración de logging
# ---------------------------------------------------------------------------
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler("descargar_pdf.log", encoding="utf-8"),
    ],
)
log = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Descarga de una sola imagen
# ---------------------------------------------------------------------------
def descargar_imagen(
    url: str,
    destino: Path,
    reintentos: int = 3,
    timeout: int = 30,
    session: requests.Session | None = None,
) -> bool:
    """
    Descarga una imagen desde *url* y la guarda en *destino*.

    Retorna True si la descarga fue exitosa, False en caso contrario.
    Omite la descarga si el archivo ya existe (reanudación).
    """
    if destino.exists():
        log.debug("Ya existe, omitiendo: %s", destino.name)
        return True

    http = session or requests

    for intento in range(1, reintentos + 1):
        try:
            resp = http.get(url, timeout=timeout, stream=True)
            if resp.status_code == 200:
                destino.write_bytes(resp.content)
                log.debug("Descargado: %s", url)
                return True
            if resp.status_code in (403, 404):
                log.debug("HTTP %s — página no existe: %s", resp.status_code, url)
                return False
            # Para otros códigos (5xx, etc.) reintentar
            log.warning(
                "HTTP %s en intento %d/%d: %s",
                resp.status_code, intento, reintentos, url,
            )
        except requests.RequestException as exc:
            log.warning("Error de red en intento %d/%d: %s — %s", intento, reintentos, url, exc)

        if intento < reintentos:
            time.sleep(2 ** intento)  # back-off exponencial

    log.error("Falló después de %d intentos: %s", reintentos, url)
    return False


# ---------------------------------------------------------------------------
# Descubrimiento y descarga concurrente de páginas
# ---------------------------------------------------------------------------
def descargar_paginas(
    url_plantilla: str,
    carpeta: Path,
    inicio: int = 1,
    max_paginas: int = 1000,
    errores_max_consecutivos: int = 10,
    workers: int = 4,
    reintentos: int = 3,
    timeout: int = 30,
) -> list[Path]:
    """
    Descarga páginas de forma concurrente hasta encontrar *errores_max_consecutivos*
    fallos consecutivos o alcanzar *max_paginas*.

    Retorna la lista ordenada de imágenes descargadas con éxito.
    """
    carpeta.mkdir(parents=True, exist_ok=True)

    # Determinar extensión esperada desde la plantilla
    extension = Path(url_plantilla.split("?")[0]).suffix or ".jpg"

    paginas_ok: dict[int, Path] = {}
    errores_consecutivos = 0
    num = inicio

    session = requests.Session()
    adapter = requests.adapters.HTTPAdapter(
        max_retries=0,  # los reintentos los controlamos nosotros
        pool_connections=workers,
        pool_maxsize=workers * 2,
    )
    session.mount("http://", adapter)
    session.mount("https://", adapter)

    log.info("Iniciando descarga desde página %d (máx %d, workers %d)", inicio, max_paginas, workers)

    with tqdm(desc="Descargando", unit="pág") as barra:
        while num <= inicio + max_paginas - 1 and errores_consecutivos < errores_max_consecutivos:
            # Lanzar un lote del tamaño del pool
            lote = {}
            for _ in range(workers):
                if num > inicio + max_paginas - 1:
                    break
                url = url_plantilla.replace("{num}", str(num))
                nombre = carpeta / f"pagina_{num:05d}{extension}"
                lote[num] = (url, nombre)
                num += 1

            futuros = {}
            with ThreadPoolExecutor(max_workers=workers) as executor:
                for n, (url, dest) in lote.items():
                    fut = executor.submit(
                        descargar_imagen, url, dest, reintentos, timeout, session
                    )
                    futuros[fut] = n

                for fut in as_completed(futuros):
                    n = futuros[fut]
                    ok = fut.result()
                    if ok:
                        paginas_ok[n] = lote[n][1]
                        errores_consecutivos = 0
                    else:
                        errores_consecutivos += 1
                        log.info(
                            "Página %d no disponible (%d errores consecutivos)",
                            n, errores_consecutivos,
                        )
                    barra.update(1)

            if errores_consecutivos >= errores_max_consecutivos:
                log.info(
                    "Deteniendo: %d errores consecutivos alcanzados.", errores_max_consecutivos
                )
                break

    session.close()

    if not paginas_ok:
        log.error("No se descargó ninguna imagen.")
        return []

    imagenes_ordenadas = [paginas_ok[k] for k in sorted(paginas_ok)]
    log.info("Total páginas descargadas: %d", len(imagenes_ordenadas))
    return imagenes_ordenadas


# ---------------------------------------------------------------------------
# Generación del PDF
# ---------------------------------------------------------------------------
def generar_pdf(imagenes: list[Path], ruta_pdf: Path) -> None:
    """
    Combina todas las imágenes en un único PDF y lo guarda en *ruta_pdf*.
    """
    if not imagenes:
        raise ValueError("La lista de imágenes está vacía; no se puede generar el PDF.")

    ruta_pdf.parent.mkdir(parents=True, exist_ok=True)

    imgs_rgb: list[Image.Image] = []
    for ruta in tqdm(imagenes, desc="Construyendo PDF", unit="pág"):
        try:
            img = Image.open(ruta).convert("RGB")
            imgs_rgb.append(img)
        except Exception as exc:
            log.warning("No se pudo abrir %s: %s", ruta.name, exc)

    if not imgs_rgb:
        raise RuntimeError("Ninguna imagen válida para el PDF.")

    primera, resto = imgs_rgb[0], imgs_rgb[1:]
    primera.save(
        ruta_pdf,
        save_all=True,
        append_images=resto,
        resolution=150,
    )
    log.info("PDF generado: %s (%d páginas)", ruta_pdf, len(imgs_rgb))

    # Liberar memoria
    for img in imgs_rgb:
        img.close()


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------
def construir_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        description="Descarga imágenes secuenciales y genera un PDF.",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    p.add_argument(
        "--url",
        required=True,
        metavar="PLANTILLA",
        help="URL con {num} como marcador de página. Ej: https://host/doc/pag-{num}.jpg",
    )
    p.add_argument("--inicio", type=int, default=1, help="Número de la primera página.")
    p.add_argument("--max-paginas", type=int, default=1000, help="Número máximo de páginas a intentar.")
    p.add_argument("--salida", type=Path, default=Path("./salida"), help="Carpeta donde se guardan las imágenes.")
    p.add_argument("--pdf", type=str, default="documento.pdf", help="Nombre del archivo PDF de salida.")
    p.add_argument("--errores-max", type=int, default=10, help="Errores consecutivos antes de detener la descarga.")
    p.add_argument("--workers", type=int, default=4, help="Número de descargas simultáneas.")
    p.add_argument("--reintentos", type=int, default=3, help="Reintentos por imagen fallida.")
    p.add_argument("--timeout", type=int, default=30, help="Tiempo de espera por petición HTTP (segundos).")
    p.add_argument("--solo-pdf", action="store_true", help="Omitir descarga y generar PDF desde imágenes ya guardadas en --salida.")
    return p


def main() -> None:
    parser = construir_parser()
    args = parser.parse_args()

    carpeta_salida: Path = args.salida
    ruta_pdf = carpeta_salida / args.pdf

    if args.solo_pdf:
        log.info("Modo --solo-pdf: buscando imágenes en %s", carpeta_salida)
        extension_comun = (".jpg", ".jpeg", ".png", ".webp", ".bmp")
        imagenes = sorted(
            [f for f in carpeta_salida.iterdir() if f.suffix.lower() in extension_comun],
            key=lambda p: p.name,
        )
        if not imagenes:
            log.error("No se encontraron imágenes en %s", carpeta_salida)
            sys.exit(1)
    else:
        if "{num}" not in args.url:
            parser.error("La URL plantilla debe contener el marcador {num}.")

        imagenes = descargar_paginas(
            url_plantilla=args.url,
            carpeta=carpeta_salida,
            inicio=args.inicio,
            max_paginas=args.max_paginas,
            errores_max_consecutivos=args.errores_max,
            workers=args.workers,
            reintentos=args.reintentos,
            timeout=args.timeout,
        )

    if not imagenes:
        log.error("Sin imágenes disponibles. Abortando.")
        sys.exit(1)

    generar_pdf(imagenes, ruta_pdf)
    print(f"\nPDF listo: {ruta_pdf.resolve()}")


if __name__ == "__main__":
    main()
