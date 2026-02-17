# ⚡ The Converter of All Converters

A modern, all-in-one file conversion web app built with **Flask**. Drop files, pick a target format, tweak settings, and download the result — supports **audio, video, images, documents, and game save files**.

![Python](https://img.shields.io/badge/Python-3.10+-blue?logo=python&logoColor=white)
![Flask](https://img.shields.io/badge/Flask-3.0-green?logo=flask&logoColor=white)
![License](https://img.shields.io/badge/License-MIT-yellow)

---

## ✨ Features

- **35 conversions** across five categories
- **Multi-file upload** — drag-and-drop one or many files, batch-convert them all at once (returns a ZIP)
- **Drag-and-drop** with instant format detection
- **AJAX-powered** — no page reloads
- **Advanced image editing** — brightness, contrast, saturation, gamma, blur, sharpen, noise, posterize, pixelate, grayscale, sepia, invert, vignette, resize, rotate, flip, crop
- **Live image preview** — see CSS-approximated adjustments before converting
- **Format-specific settings** — PNG compression, JPEG subsampling, WebP lossy/lossless + preset, TIFF compression, GIF palette size + dithering
- **Game save decryption** — decode LZ-String-compressed `.save.txt` files to editable JSON and re-encrypt them
- **HEIC/HEIF/AVIF support** — automatic fallback to ImageMagick when FFmpeg lacks `libheif`
- Modern, responsive dark-themed UI with glass morphism
- Toast notifications and real-time status feedback
- Auto-detects tool paths (FFmpeg, Pandoc, ImageMagick) including WinGet install locations

## 🔄 Supported Conversions

### 🎵 Audio (8 formats — via FFmpeg)
| Input Formats | Output Formats |
|---|---|
| MP3, WAV, FLAC, AAC, OGG, M4A, WMA, OPUS, AIFF + any video | MP3, WAV, FLAC, AAC (M4A), OGG Vorbis, Opus, AIFF, WMA |

### 🎬 Video (7 formats — via FFmpeg)
| Input Formats | Output Formats |
|---|---|
| MP4, MKV, MOV, WebM, AVI, WMV, FLV, TS, M4V, OGV | MP4 (H.264), WebM (VP9), MKV, AVI, MOV, MPEG-TS, Animated GIF |

### 🖼️ Images (8 formats — via FFmpeg)
| Input Formats | Output Formats |
|---|---|
| PNG, JPG/JPEG, WebP, BMP, TIFF, GIF, ICO, PPM, HEIC, HEIF, AVIF | PNG, JPEG, WebP, BMP, TIFF, GIF, ICO, PPM |

### 📄 Documents (10 formats — via Pandoc)
| Input Formats | Output Formats |
|---|---|
| Markdown, TXT, HTML, RTF, DOCX, ODT, RST, LaTeX, EPUB, CSV, TSV, JSON, XML | PDF, DOCX, HTML, Markdown, RST, LaTeX, EPUB, ODT, RTF, Plain Text |

### 🔐 Save Files (via LZ-String)
| Input | Output |
|---|---|
| `.save.txt` / `.save` (LZ-String compressed) | JSON (pretty-printed, editable) |
| JSON (edited save data) | `.save.txt` (re-compressed for the game) |

## 🚀 Quick Start

### Prerequisites

- **Python 3.10+**
- **FFmpeg** — [install guide](https://ffmpeg.org/download.html)
- **Pandoc** (optional, for document conversions) — [install guide](https://pandoc.org/installing.html)
- **ImageMagick** (optional, for HEIC/HEIF input) — [install guide](https://imagemagick.org/script/download.php)
- For PDF output via Pandoc: a **LaTeX** distribution (e.g. TeX Live, MiKTeX)

### Installation

```bash
# Clone the repository
git clone https://github.com/yourusername/THeCOnverterOfAllConverters.git
cd THeCOnverterOfAllConverters

# Create a virtual environment
python -m venv .venv
source .venv/bin/activate   # Linux/macOS
.venv\Scripts\activate      # Windows

# Install Python dependencies
pip install -r requirements.txt
```

### Running

```bash
python run.py
```

Open [http://127.0.0.1:5000](http://127.0.0.1:5000) in your browser.

## 📁 Project Structure

```
THeCOnverterOfAllConverters/
├── run.py                     # Entry point
├── requirements.txt           # Python dependencies
├── LICENSE                    # MIT License
├── readme.md                  # This file
├── .env.example               # Example environment config
├── app/
│   ├── __init__.py            # Flask factory + tool path auto-detection
│   ├── routes.py              # HTTP routes (/convert, /convert-batch, /api)
│   ├── converters/
│   │   ├── __init__.py
│   │   ├── registry.py        # Conversion registry (dataclass + lookup)
│   │   ├── ffmpeg.py          # Audio & video conversions
│   │   ├── images.py          # Image conversions + filters + HEIC fallback
│   │   ├── pandoc.py          # Document conversions
│   │   └── savefile.py        # Game save decrypt/encrypt (LZ-String)
│   └── utils/
│       ├── __init__.py
│       └── files.py           # File handling utilities
├── static/
│   ├── css/
│   │   └── style.css          # Dark theme, glass morphism, responsive
│   └── js/
│       └── app.js             # Frontend: drag-drop, AJAX, live preview
├── templates/
│   └── index.html             # Single-page app template
├── uploads/                   # Temporary upload storage (gitignored)
└── outputs/                   # Converted file storage (gitignored)
```

## ⚙️ Configuration

Set these in a `.env` file (see `.env.example`):

| Variable | Default | Description |
|---|---|---|
| `SECRET_KEY` | `dev` | Flask secret key (change in production!) |
| `MAX_CONTENT_LENGTH_MB` | `500` | Maximum upload size in megabytes |
| `UPLOAD_DIR` | `uploads/` | Directory for uploaded files |
| `OUTPUT_DIR` | `outputs/` | Directory for converted output files |

## 🏗️ Architecture

The app uses a **registry pattern** for converters:

1. Each converter module defines conversion functions and registers them with `registry.py` on import.
2. The registry stores `Conversion` dataclass instances with metadata and a callable `run` function.
3. Routes query the registry dynamically — `GET /api/conversions?ext=mp4` returns all conversions for that extension.
4. The frontend fetches available conversions via AJAX after file selection.

### Adding a New Conversion

```python
from .registry import Conversion, register

def my_converter(input_path: str, output_path: str, options: dict) -> None:
    # Your conversion logic here
    ...

register(Conversion(
    key="unique_key",
    label="Human-Readable Label",
    input_exts=("ext1", "ext2"),
    output_ext="out_ext",
    engine="your_engine",
    category="audio",  # audio | video | image | document | savefile
    run=my_converter,
))
```

Then import the module in `app/__init__.py` inside `create_app()`.

## 📡 API Reference

### `GET /api/conversions`

Returns all registered conversions, optionally filtered by file extension.

**Query Parameters:**
- `ext` (optional) — File extension to filter by (without dot).

**Response:**
```json
[
  {
    "key": "audio_to_mp3",
    "label": "Audio → MP3",
    "output_ext": "mp3",
    "engine": "ffmpeg",
    "category": "audio"
  }
]
```

### `POST /convert`

Upload a single file and convert it.

**Form Data:**
- `file` — The file to convert (multipart).
- `conversion` — The conversion key.
- Plus optional parameters: `bitrate`, `crf`, `quality`, `width`, `height`, `rotate`, `flip`, `brightness`, `contrast`, `saturation`, `gamma`, `blur`, `sharpen`, `noise`, `posterize`, `pixelate`, `grayscale`, `sepia`, `invert`, `vignette`, and format-specific options.

**Response:** The converted file as an attachment download.

### `POST /convert-batch`

Upload multiple files and convert them all with the same settings.

**Form Data:**
- `file` — One or more files (multipart, same field name).
- `conversion` — The conversion key.
- Same optional parameters as `/convert`.

**Response:** A single file if one was uploaded, or a ZIP archive containing all converted files.

## 📝 License

This project is open source under the [MIT License](LICENSE).
