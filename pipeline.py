#!/usr/bin/env python3
from __future__ import annotations

import argparse
import re
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from typing import Iterable, Iterator

import imageio_ffmpeg
import yt_dlp

PROJECT_ROOT = Path(__file__).resolve().parent
DEFAULT_OUTPUT_ROOT = PROJECT_ROOT / "output"
TRANSCRIBE_SCRIPT = Path("/home/zv750/projs/mp3-transcriber/transcribe3.py").resolve()


def sanitize_name(value: str) -> str:
    safe = re.sub(r"[^A-Za-z0-9._-]+", "_", value).strip("._")
    return safe or "audio"


def ensure_timestamp_parent(output_root: Path) -> Path:
    parent_dir = output_root / datetime.now().strftime("%Y-%m-%d-%H-%M-%S")
    parent_dir.mkdir(parents=True, exist_ok=True)
    return parent_dir


def build_work_dir(parent_dir: Path, source_name: str) -> Path:
    work_dir = parent_dir / sanitize_name(source_name)
    work_dir.mkdir(parents=True, exist_ok=True)
    return work_dir


def build_output_layout(parent_dir: Path, source_name: str, source_path: Path | None = None) -> tuple[Path, Path, Path, Path]:
    work_dir = build_work_dir(parent_dir, source_name)
    source_dir = work_dir / "source"
    audio_dir = work_dir / "audio"
    transcripts_dir = work_dir / "transcripts"

    for directory in (source_dir, audio_dir, transcripts_dir):
        directory.mkdir(parents=True, exist_ok=True)

    if source_path is not None and source_path.exists():
        destination = source_dir / source_path.name
        if destination.exists():
            destination.unlink()
        shutil.copy2(source_path, destination)

    return work_dir, source_dir, audio_dir, transcripts_dir


def run_ffmpeg_convert(input_path: Path, output_path: Path) -> None:
    ffmpeg_path = imageio_ffmpeg.get_ffmpeg_exe()
    cmd = [
        ffmpeg_path,
        "-y",
        "-i",
        str(input_path),
        "-vn",
        "-acodec",
        "libmp3lame",
        "-q:a",
        "2",
        str(output_path),
    ]
    subprocess.run(cmd, check=True)


def copy_or_convert_audio(input_path: Path, audio_dir: Path) -> Path:
    if input_path.suffix.lower() == ".mp3":
        target_path = audio_dir / f"{input_path.stem}.mp3"
        shutil.copy2(input_path, target_path)
        return target_path

    if input_path.suffix.lower() == ".mp4":
        target_path = audio_dir / f"{input_path.stem}.mp3"
        run_ffmpeg_convert(input_path, target_path)
        return target_path

    raise ValueError(f"Unsupported input type: {input_path}")


def transcribe_audio(audio_path: Path, work_dir: Path, args: argparse.Namespace) -> None:
    cmd = [
        sys.executable,
        str(TRANSCRIBE_SCRIPT),
        str(audio_path),
        "--output-dir",
        str(work_dir),
        "--model",
        args.model,
        "--device",
        args.device,
        "--compute-type",
        args.compute_type,
        "--language",
        args.language,
    ]
    subprocess.run(cmd, cwd=str(TRANSCRIBE_SCRIPT.parent), check=True)


def download_youtube_audio(url: str, audio_dir: Path) -> Path:
    ydl_opts = {
        "format": "bestaudio/best",
        "ffmpeg_location": imageio_ffmpeg.get_ffmpeg_exe(),
        "outtmpl": str(audio_dir / "%(title)s.%(ext)s"),
        "postprocessors": [
            {
                "key": "FFmpegExtractAudio",
                "preferredcodec": "mp3",
                "preferredquality": "192",
            }
        ],
        "quiet": True,
    }

    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        ydl.download([url])

    mp3_files = sorted(audio_dir.glob("*.mp3"))
    if not mp3_files:
        raise FileNotFoundError(f"No MP3 file was produced for URL: {url}")

    return mp3_files[-1]


def process_source(input_path: Path, parent_dir: Path, args: argparse.Namespace) -> Path:
    work_dir, _, audio_dir, transcripts_dir = build_output_layout(
        parent_dir,
        input_path.stem if input_path.suffix else input_path.name,
        source_path=input_path,
    )
    audio_path = copy_or_convert_audio(input_path, audio_dir)
    transcribe_audio(audio_path, transcripts_dir, args)
    return work_dir


def discover_sources(input_path: Path, recursive: bool = True) -> Iterable[Path]:
    if input_path.is_file():
        return [input_path]

    if input_path.is_dir():
        candidates: Iterator[Path]
        if recursive:
            candidates = input_path.rglob("*")
        else:
            candidates = input_path.iterdir()

        files = sorted(
            [
                path
                for path in candidates
                if path.is_file() and path.suffix.lower() in {".mp3", ".mp4"}
            ]
        )
        if not files:
            raise FileNotFoundError(f"No supported audio/video files found in: {input_path}")
        return files

    raise FileNotFoundError(f"Input path does not exist: {input_path}")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Combine YouTube download, MP3 conversion, and transcription.",
        epilog=(
            "Examples:\n"
            "  python3 pipeline.py \"https://www.youtube.com/watch?v=demo\"\n"
            "  python3 pipeline.py /path/to/example.mp4\n"
            "  python3 pipeline.py --input-dir /path/to/input-folder"
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "source",
        nargs="?",
        help="A YouTube URL, a single mp3/mp4 file, or a folder containing mp3/mp4 files.",
    )
    parser.add_argument(
        "--input-dir",
        type=Path,
        default=None,
        help="Process every mp3/mp4 file inside a folder. When the folder contains subfolders, files are found recursively by default.",
    )
    parser.add_argument(
        "--output-root",
        type=Path,
        default=DEFAULT_OUTPUT_ROOT,
        help="Root output directory for converted audio, transcripts, and subtitles.",
    )
    parser.add_argument("--model", default="small", help="Whisper model name (for example: small, medium, large-v3-turbo).")
    parser.add_argument("--device", choices=["cuda", "cpu"], default="cuda", help="Execution device.")
    parser.add_argument("--compute-type", default="float16", help="Compute type for the transcription backend.")
    parser.add_argument("--language", default="zh", help="Language code, or auto for automatic detection.")
    parser.add_argument(
        "--recursive",
        dest="recursive",
        action="store_true",
        default=True,
        help="Search subfolders when processing a directory. This is enabled by default.",
    )
    parser.add_argument(
        "--no-recursive",
        dest="recursive",
        action="store_false",
        help="Only process files directly inside the selected directory.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()

    if args.input_dir is not None:
        source_path = args.input_dir.resolve()
    elif args.source:
        source_path = Path(args.source).expanduser().resolve()
    else:
        raise SystemExit("Please provide a YouTube URL, an mp3/mp4 file, or --input-dir")

    output_root = args.output_root.expanduser().resolve()
    output_root.mkdir(parents=True, exist_ok=True)

    if source_path.exists() and source_path.is_dir() and not any(source_path.iterdir()):
        raise SystemExit(f"Input directory is empty: {source_path}")

    if args.source and re.match(r"^https?://", args.source):
        parent_dir = ensure_timestamp_parent(output_root)
        work_dir, source_dir, audio_dir, transcripts_dir = build_output_layout(parent_dir, "youtube_audio")
        (source_dir / "source_url.txt").write_text(args.source, encoding="utf-8")
        audio_path = download_youtube_audio(args.source, audio_dir)
        transcribe_audio(audio_path, transcripts_dir, args)
        print(f"YouTube transcription completed: {work_dir}")
        return

    parent_dir = ensure_timestamp_parent(output_root)
    for item in discover_sources(source_path, recursive=args.recursive):
        output_dir = process_source(item, parent_dir, args)
        print(f"Processed: {item} -> {output_dir}")


if __name__ == "__main__":
    main()
