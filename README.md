# Descarga de Imágenes y Generación de PDF

Script Python 3 que descarga imágenes secuenciales desde URL plantilla y genera PDF único.

## Instalación

```bash
pip install -r requirements.txt
```

O instalación manual:
```bash
pip install requests Pillow tqdm
```

## Uso

**Básico:**
```bash
python descargar_pdf.py --url "https://servidor.com/documento/pagina-{num}.jpg"
```

**Completo (todas opciones):**
```bash
python descargar_pdf.py \
  --url "https://servidor.com/doc/pagina-{num}.jpg" \
  --inicio 1 \
  --max-paginas 500 \
  --salida ./mis_paginas \
  --pdf libro.pdf \
  --errores-max 10 \
  --workers 8 \
  --reintentos 3 \
  --timeout 30
```

**Generar PDF desde imágenes ya descargadas (reanudación):**
```bash
python descargar_pdf.py --url "..." --solo-pdf --salida ./mis_paginas
```

## Parámetros

| Parámetro | Default | Descripción |
|-----------|---------|-------------|
| `--url` | Requerido | URL con `{num}` como marcador |
| `--inicio` | 1 | Número de primera página |
| `--max-paginas` | 1000 | Máximo a intentar descargar |
| `--salida` | ./salida | Carpeta de trabajo/imágenes |
| `--pdf` | documento.pdf | Nombre archivo PDF salida |
| `--errores-max` | 10 | Errores consecutivos para detener |
| `--workers` | 4 | Descargas simultáneas |
| `--reintentos` | 3 | Reintentos por imagen fallida |
| `--timeout` | 30 | Segundos timeout HTTP |
| `--solo-pdf` | - | Generar PDF sin descargar |

## Características

- **Descarga concurrente** — ThreadPoolExecutor, N workers configurables
- **Reanudación** — Omite imágenes ya guardadas (interrupciones sin perder progreso)
- **Reintentos** — Back-off exponencial automático
- **Detención inteligente** — Para tras N errores HTTP consecutivos configurables
- **Progreso** — Barra tqdm en consola
- **Logging** — Archivo `descargar_pdf.log` + stdout
- **Ordenado correcto** — Padding a 5 dígitos (`pagina_00001.jpg`)
- **PDF limpio** — Pillow, resolución 150 dpi, RGB

## Estructura

```
.
├── descargar_pdf.py        # Script principal
├── requirements.txt        # Dependencias
├── README.md              # Este archivo
├── .gitignore             # Rutas ignoradas en git
└── salida/                # [Generada] Imágenes y PDF
    ├── pagina_00001.jpg
    ├── pagina_00002.jpg
    └── documento.pdf
```

## Ejemplos reales

**Documento SlideShare:**
```bash
python descargar_pdf.py \
  --url "https://image.slidesharecdn.com/miarchivo/85/Documento-{num}-320.jpg" \
  --max-paginas 363
```

**Con muchos workers (conexión rápida):**
```bash
python descargar_pdf.py --url "..." --workers 16 --reintentos 5
```

**Recuperar desde fallo anterior:**
```bash
python descargar_pdf.py --url "..." --solo-pdf
```

## Logs

Archivo `descargar_pdf.log` contiene:
- Todas descargas (éxito/fallo)
- Errores HTTP detectados
- Progreso general
- Advertencias

Revisar si hay problemas.

## Manejo de errores

| Error | Causa | Solución |
|-------|-------|----------|
| HTTP 404 | Página no existe | Normal, script sigue a siguiente |
| HTTP 403 | Acceso prohibido | Verificar permisos URL/servidor |
| TimeoutError | Servidor lento | Aumentar `--timeout` |
| ValueError: lista vacía | Sin imágenes | Verificar URL, proxies, conectividad |

## Requisitos Python

- Python 3.8+
- requests
- Pillow
- tqdm

## Licencia

Abierto para uso personal/educativo.
