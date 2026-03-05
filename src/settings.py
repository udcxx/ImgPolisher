from __future__ import annotations

from dataclasses import dataclass
from typing import List

from PySide6.QtCore import QSettings


@dataclass(frozen=True)
class PresetWidth:
    width: int
    label: str = ""  # optional short description


class AppSettings:
    """
    Thin wrapper around QSettings.
    """
    ORG = "ImageTool"
    APP = "ImageTool"

    KEY_WARN_OVERWRITE = "ui/warn_overwrite"
    KEY_WIDTH_PRESETS = "resize/width_presets"  # list of "width|label"
    KEY_JPEG_QUALITY = "jpeg/quality"

    def __init__(self) -> None:
        self._qs = QSettings(self.ORG, self.APP)

    def should_warn_overwrite(self) -> bool:
        return self._qs.value(self.KEY_WARN_OVERWRITE, True, type=bool)

    def set_warn_overwrite(self, value: bool) -> None:
        self._qs.setValue(self.KEY_WARN_OVERWRITE, bool(value))

    def jpeg_quality(self) -> int:
        q = self._qs.value(self.KEY_JPEG_QUALITY, 80, type=int)
        return max(1, min(95, int(q)))

    def set_jpeg_quality(self, q: int) -> None:
        self._qs.setValue(self.KEY_JPEG_QUALITY, max(1, min(95, int(q))))

    def width_presets(self) -> List[PresetWidth]:
        raw = self._qs.value(self.KEY_WIDTH_PRESETS, [], type=list)
        presets: List[PresetWidth] = []
        for item in raw:
            try:
                s = str(item)
                if "|" in s:
                    w_s, label = s.split("|", 1)
                else:
                    w_s, label = s, ""
                w = int(w_s)
                if w > 0:
                    presets.append(PresetWidth(width=w, label=label))
            except Exception:
                continue

        if not presets:
            presets = [
                PresetWidth(720, "Webスマホ用"),
                PresetWidth(1200, "Web標準"),
                PresetWidth(1920, "FullHD"),
            ]

        # de-dup by width
        seen = set()
        out = []
        for p in presets:
            if p.width in seen:
                continue
            seen.add(p.width)
            out.append(p)
        return out

    def set_width_presets(self, presets: List[PresetWidth]) -> None:
        raw = [f"{p.width}|{p.label}" for p in presets]
        self._qs.setValue(self.KEY_WIDTH_PRESETS, raw)