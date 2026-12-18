#!/usr/bin/env python3
"""Organiza automaticamente episodios soltos em /srv/midia/Series para o padrao Jellyfin."""

import os
import re
import shutil
import subprocess
import time

SERIES_ROOT = "/srv/midia/Series"
MIN_AGE_SECONDS = 60
VIDEO_EXTS = {".mp4", ".mkv", ".avi", ".mov", ".m4v", ".webm"}
SUB_EXTS = {".srt", ".ass", ".ssa", ".sub", ".vtt"}
TEMP_EXTS = {".part", ".tmp", ".crdownload", ".!qb"}
IGNORED_DIRS = {"extras", "specials", "featurettes", "trailers", "samples"}

RE_SXE = re.compile(
    r"(?:^|[\s._\-\[\(])[Ss](\d{1,2})[\s._\-]?[Ee](\d{1,3})(?!\s*[-–]?\s*[Ee]\d)(?:[\s._\-\]\)]|$)"
)
RE_NUM_X_NUM = re.compile(
    r"(?:^|[\s._\-\[\(])(\d{1,2})[xX](\d{1,3})(?!\s*[-–]\s*\d)(?:[\s._\-\]\)]|$)"
)
RE_FOLDER_SEASON = re.compile(r"^(?:season|temporada|temp|s)\s*0*(\d{1,2})$", re.IGNORECASE)
RE_EP_ONLY = re.compile(
    r"(?:^|[\s._\-\[\(])(?:[Ee][Pp]?\.?\s*|Epis[oó]dio\s*)(\d{1,3})(?!\s*[-–]\s*\d)(?:[\s._\-\]\)]|$)"
)


def is_file_open(path: str) -> bool:
    """Retorna True se algum processo (ex: smbd) ainda estiver com o arquivo aberto."""
    try:
        res = subprocess.run(
            ["/usr/bin/lsof", "-t", path],
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            timeout=5,
        )
        return bool(res.stdout.strip())
    except Exception:
        return True


def is_stable(path: str, now: float) -> bool:
    try:
        st = os.stat(path)
    except FileNotFoundError:
        return False
    if now - st.st_mtime < MIN_AGE_SECONDS:
        return False
    return not is_file_open(path)


def parse_season_ep(stem: str, folder_season: int | None) -> tuple[int, int] | None:
    m = RE_SXE.search(stem) or RE_NUM_X_NUM.search(stem)
    if m:
        return int(m.group(1)), int(m.group(2))
    if folder_season is not None:
        m = RE_EP_ONLY.search(stem)
        if m:
            return folder_season, int(m.group(1))
    return None


def organize_series_dir(series_name: str, series_path: str, now: float) -> int:
    moved = 0
    for root, dirs, files in os.walk(series_path):
        rel = os.path.relpath(root, series_path)
        depth = 0 if rel == "." else len(rel.split(os.sep))
        dirs[:] = [
            d for d in dirs
            if not d.startswith(".") and d.lower() not in IGNORED_DIRS and depth < 2
        ]

        folder_season = None
        if depth == 1:
            m_folder = RE_FOLDER_SEASON.match(os.path.basename(root))
            if m_folder:
                folder_season = int(m_folder.group(1))

        for fname in sorted(files):
            if fname.startswith("."):
                continue
            stem, ext = os.path.splitext(fname)
            ext_lower = ext.lower()
            if ext_lower in TEMP_EXTS or ext_lower not in VIDEO_EXTS:
                continue

            src = os.path.join(root, fname)
            parsed = parse_season_ep(stem, folder_season)
            if not parsed:
                continue

            season, ep = parsed
            season_dir = os.path.join(series_path, f"Season {season:02d}")
            target_stem = f"{series_name} S{season:02d}E{ep:02d}"
            dst = os.path.join(season_dir, f"{target_stem}{ext_lower}")

            if os.path.abspath(src) == os.path.abspath(dst):
                continue
            if os.path.exists(dst):
                print(f"[SKIP] Destino ja existe: {dst}")
                continue
            if not is_stable(src, now):
                continue

            os.makedirs(season_dir, mode=0o775, exist_ok=True)
            os.chmod(season_dir, 0o775)
            shutil.move(src, dst)
            os.chmod(dst, 0o664)
            print(f"[MOVED] {src} -> {dst}")
            moved += 1

            for sub_ext in SUB_EXTS:
                for cand in (f"{stem}{sub_ext}", f"{stem}.pt{sub_ext}", f"{stem}.pt-BR{sub_ext}"):
                    sub_src = os.path.join(root, cand)
                    if os.path.isfile(sub_src) and is_stable(sub_src, now):
                        suffix = cand[len(stem):]
                        sub_dst = os.path.join(season_dir, f"{target_stem}{suffix}")
                        if not os.path.exists(sub_dst):
                            shutil.move(sub_src, sub_dst)
                            os.chmod(sub_dst, 0o664)
                            print(f"[MOVED_SUB] {sub_src} -> {sub_dst}")
    return moved


def main() -> None:
    if not os.path.isdir(SERIES_ROOT):
        return
    now = time.time()
    total = 0
    for entry in sorted(os.listdir(SERIES_ROOT)):
        if entry.startswith("."):
            continue
        full = os.path.join(SERIES_ROOT, entry)
        if os.path.isdir(full):
            total += organize_series_dir(entry, full, now)
    if total:
        print(f"Organizacao concluida: {total} video(s) padronizado(s).")


if __name__ == "__main__":
    main()
