from __future__ import annotations

import os
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from PIL import Image


SUPPORTED_EXTS = {".png", ".jpg", ".jpeg"}


@dataclass
class ProcessRequest:
    path: str
    target_width: int
    output_format: str  # "PNG" or "JPEG"
    overwrite: bool
    jpeg_quality: int = 80


@dataclass
class ProcessResult:
    ok: bool
    new_size: Optional[int] = None
    message: str = ""


def is_supported(path: str) -> bool:
    return Path(path).suffix.lower() in SUPPORTED_EXTS


def _safe_replace(src_tmp: str, dst_path: str) -> None:
    # Atomic-ish replace on same filesystem.
    os.replace(src_tmp, dst_path)


def _resize_keep_aspect(img: Image.Image, target_width: int) -> Image.Image:
    if target_width <= 0:
        return img
    w, h = img.size
    if w == target_width:
        return img
    target_height = max(1, round(h * (target_width / w)))
    return img.resize((target_width, target_height), resample=Image.Resampling.LANCZOS)


def process_one(req: ProcessRequest) -> ProcessResult:
    if not is_supported(req.path):
        return ProcessResult(ok=False, message="unsupported")

    src = req.path
    dst = src if req.overwrite else _non_overwrite_path(src, req.output_format)

    try:
        with Image.open(src) as im:
            out_fmt = req.output_format.upper()
            img = im

            # Resize (LANCZOS fixed)
            img = _resize_keep_aspect(img, req.target_width)

            # temp output in same directory for safe replace
            dst_dir = os.path.dirname(dst) or "."
            suffix = ".png" if out_fmt == "PNG" else ".jpg"
            fd, tmp_path = tempfile.mkstemp(prefix=".imagetool_", suffix=suffix, dir=dst_dir)
            os.close(fd)

            try:
                if out_fmt == "JPEG":
                    img = _to_jpeg_ready(img)
                    _save_jpeg(img, tmp_path, quality=req.jpeg_quality)
                elif out_fmt == "PNG":
                    img = _to_png_ready(img)
                    _save_png(img, tmp_path)
                else:
                    os.remove(tmp_path)
                    return ProcessResult(ok=False, message="invalid output format")

                # Replace/Write
                if req.overwrite:
                    _safe_replace(tmp_path, dst)
                else:
                    os.replace(tmp_path, dst)

                new_size = os.path.getsize(dst)
                return ProcessResult(ok=True, new_size=new_size, message="ok")

            except Exception as e:
                try:
                    if os.path.exists(tmp_path):
                        os.remove(tmp_path)
                except Exception:
                    pass
                return ProcessResult(ok=False, message=str(e))

    except Exception as e:
        return ProcessResult(ok=False, message=str(e))


def _to_jpeg_ready(img: Image.Image) -> Image.Image:
    # White background for transparency
    if img.mode in ("RGBA", "LA") or ("transparency" in img.info):
        bg = Image.new("RGB", img.size, (255, 255, 255))
        rgba = img.convert("RGBA")
        bg.paste(rgba, mask=rgba.split()[-1])
        return bg
    if img.mode != "RGB":
        return img.convert("RGB")
    return img


def _to_png_ready(img: Image.Image) -> Image.Image:
    # Keep as-is; ensure compatible mode
    if img.mode not in ("RGB", "RGBA", "P", "L", "LA"):
        return img.convert("RGBA")
    return img


def _save_jpeg(img: Image.Image, path: str, quality: int) -> None:
    # Strip EXIF/GPS/thumbnail: do not pass exif. Keep ICC to avoid color shifts.
    save_kwargs = dict(
        format="JPEG",
        quality=int(quality),
        optimize=True,
        progressive=True,
        subsampling=2,
    )
    icc = img.info.get("icc_profile")
    if icc:
        save_kwargs["icc_profile"] = icc
    img.save(path, **save_kwargs)


def _save_png(img: Image.Image, path: str) -> None:
    # Strip text chunks by re-saving without pnginfo; keep ICC.
    save_kwargs = dict(
        format="PNG",
        optimize=True,
        compress_level=9,
    )
    icc = img.info.get("icc_profile")
    if icc:
        save_kwargs["icc_profile"] = icc
    img.save(path, **save_kwargs)


def _non_overwrite_path(src_path: str, out_fmt: str) -> str:
    p = Path(src_path)
    ext = ".png" if out_fmt.upper() == "PNG" else ".jpg"
    return str(p.with_suffix(ext).with_name(p.stem + "_out" + ext))