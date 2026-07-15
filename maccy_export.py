#!/usr/bin/env python3
"""Maccy SQLite 저장소의 이미지 클립을 Finder용 이미지 파일로 추출한다."""

from __future__ import annotations

import argparse
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from urllib.parse import quote


DEFAULT_DB = (
    Path.home()
    / "Library/Containers/org.p0deje.Maccy/Data/Library/Application Support/Maccy/Storage.sqlite"
)
MAC_EPOCH_UNIX_SECONDS = 978_307_200

TYPE_EXTENSIONS = {
    "public.png": ".png",
    "public.jpeg": ".jpg",
    "public.jpeg-2000": ".jp2",
    "public.gif": ".gif",
    "public.tiff": ".tiff",
    "public.heic": ".heic",
    "public.heif": ".heif",
    "public.webp": ".webp",
    "com.compuserve.gif": ".gif",
}


@dataclass(frozen=True)
class ImageClip:
    content_id: int
    item_id: int
    data_type: str
    value: bytes
    copied_at: float | None


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Maccy 클립보드 DB의 이미지를 파일로 추출합니다. TIFF는 PNG로 변환합니다."
    )
    parser.add_argument(
        "--db",
        type=Path,
        default=DEFAULT_DB,
        help=f"Maccy SQLite 경로 (기본값: {DEFAULT_DB})",
    )
    parser.add_argument(
        "--output",
        type=Path,
        help="결과 폴더 (기본값: ~/Desktop/Maccy Images YYYY-MM-DD HHMMSS)",
    )
    parser.add_argument(
        "--keep-original",
        action="store_true",
        help="TIFF/HEIC 등을 PNG로 바꾸지 않고 원본 형식으로 저장합니다.",
    )
    parser.add_argument(
        "--no-open",
        action="store_true",
        help="추출 후 Finder에서 결과 폴더를 열지 않습니다.",
    )
    parser.add_argument(
        "--overwrite",
        action="store_true",
        help="지정한 결과 폴더가 이미 있으면 그 안의 같은 이름 파일을 덮어씁니다.",
    )
    return parser.parse_args(argv)


def sqlite_readonly_uri(path: Path) -> str:
    # URI 연결을 사용하면 실수로 DB를 생성하거나 수정하지 않는다. WAL은 정상 반영된다.
    return f"file:{quote(str(path.resolve()), safe='/')}?mode=ro"


def load_image_clips(db_path: Path) -> list[ImageClip]:
    if not db_path.is_file():
        raise FileNotFoundError(f"Maccy DB를 찾을 수 없습니다: {db_path}")

    query = """
        SELECT
            c.Z_PK AS content_id,
            c.ZITEM AS item_id,
            c.ZTYPE AS data_type,
            c.ZVALUE AS value,
            h.ZLASTCOPIEDAT AS copied_at
        FROM ZHISTORYITEMCONTENT AS c
        JOIN ZHISTORYITEM AS h ON h.Z_PK = c.ZITEM
        WHERE c.ZTYPE IN ({placeholders})
           OR c.ZTYPE LIKE 'public.image%'
        ORDER BY h.ZLASTCOPIEDAT ASC, c.Z_PK ASC
    """.format(placeholders=", ".join("?" for _ in TYPE_EXTENSIONS))

    with sqlite3.connect(sqlite_readonly_uri(db_path), uri=True) as connection:
        rows = connection.execute(query, tuple(TYPE_EXTENSIONS)).fetchall()

    return [
        ImageClip(
            content_id=row[0],
            item_id=row[1],
            data_type=row[2],
            value=row[3],
            copied_at=row[4],
        )
        for row in rows
        if row[3]
    ]


def extension_for(clip: ImageClip) -> str:
    known = TYPE_EXTENSIONS.get(clip.data_type)
    if known:
        return known

    data = clip.value
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return ".png"
    if data.startswith((b"\xff\xd8\xff",)):
        return ".jpg"
    if data.startswith((b"GIF87a", b"GIF89a")):
        return ".gif"
    if data.startswith((b"II*\x00", b"MM\x00*")):
        return ".tiff"
    if len(data) >= 12 and data[4:12] in (b"ftypheic", b"ftypheix", b"ftypmif1"):
        return ".heic"
    return ".img"


def clip_timestamp(value: float | None) -> str:
    if value is None:
        return "unknown-time"
    try:
        # Core Data 시각은 2001-01-01 UTC 기준이다. Finder에서 보기 좋게 현지 시각으로 바꾼다.
        return datetime.fromtimestamp(MAC_EPOCH_UNIX_SECONDS + value).strftime(
            "%Y%m%d-%H%M%S"
        )
    except (OverflowError, OSError, ValueError):
        return "unknown-time"


def needs_png_conversion(extension: str) -> bool:
    return extension.lower() in {".tif", ".tiff", ".heic", ".heif", ".jp2", ".img"}


def convert_to_png(source: Path, destination: Path) -> None:
    sips = shutil.which("sips")
    if not sips:
        raise RuntimeError("PNG 변환에 필요한 macOS 기본 명령어 'sips'를 찾을 수 없습니다.")

    result = subprocess.run(
        [sips, "-s", "format", "png", str(source), "--out", str(destination)],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        check=False,
    )
    if result.returncode != 0 or not destination.is_file():
        detail = result.stderr.strip() or result.stdout.strip() or "알 수 없는 오류"
        raise RuntimeError(f"PNG 변환 실패: {detail}")


def export_clips(
    clips: list[ImageClip], output: Path, keep_original: bool, overwrite: bool
) -> tuple[list[Path], list[str]]:
    if output.exists() and not output.is_dir():
        raise RuntimeError(f"결과 경로가 폴더가 아닙니다: {output}")
    if output.exists() and any(output.iterdir()) and not overwrite:
        raise RuntimeError(
            f"결과 폴더가 비어 있지 않습니다: {output}\n"
            "다른 폴더를 지정하거나 --overwrite를 사용하세요."
        )
    output.mkdir(parents=True, exist_ok=True)

    exported: list[Path] = []
    errors: list[str] = []
    width = max(3, len(str(len(clips))))

    with tempfile.TemporaryDirectory(prefix="maccy-export-") as temp_name:
        temp_dir = Path(temp_name)
        for index, clip in enumerate(clips, start=1):
            source_ext = extension_for(clip)
            stem = f"{index:0{width}d}_{clip_timestamp(clip.copied_at)}"
            convert = not keep_original and needs_png_conversion(source_ext)
            destination = output / f"{stem}{'.png' if convert else source_ext}"

            if destination.exists() and not overwrite:
                errors.append(f"{index}번 이미지: 파일이 이미 존재함 ({destination.name})")
                continue

            try:
                if convert:
                    source = temp_dir / f"{clip.content_id}{source_ext}"
                    source.write_bytes(clip.value)
                    convert_to_png(source, destination)
                else:
                    destination.write_bytes(clip.value)
                exported.append(destination)
            except (OSError, RuntimeError) as error:
                destination.unlink(missing_ok=True)
                errors.append(f"{index}번 이미지(content {clip.content_id}): {error}")

    return exported, errors


def default_output() -> Path:
    timestamp = datetime.now().strftime("%Y-%m-%d %H%M%S")
    return Path.home() / "Desktop" / f"Maccy Images {timestamp}"


def open_in_finder(path: Path) -> None:
    subprocess.run(["open", str(path)], check=False)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    output = (args.output or default_output()).expanduser().resolve()
    db_path = args.db.expanduser().resolve()

    try:
        clips = load_image_clips(db_path)
        if not clips:
            print("Maccy DB에서 이미지 클립을 찾지 못했습니다.", file=sys.stderr)
            return 1

        print(f"이미지 {len(clips)}개를 발견했습니다. 추출을 시작합니다…")
        exported, errors = export_clips(
            clips, output, keep_original=args.keep_original, overwrite=args.overwrite
        )
    except (FileNotFoundError, sqlite3.Error, OSError, RuntimeError) as error:
        print(f"오류: {error}", file=sys.stderr)
        return 1

    print(f"완료: {len(exported)}개 저장")
    print(f"폴더: {output}")
    if errors:
        print(f"실패: {len(errors)}개", file=sys.stderr)
        for error in errors:
            print(f"- {error}", file=sys.stderr)

    if exported and not args.no_open:
        open_in_finder(output)
    return 0 if not errors else 2


if __name__ == "__main__":
    raise SystemExit(main())
