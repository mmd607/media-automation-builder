"""Voice, music and loudness."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

from .media import MediaError, probe, run


def speak(text: str, model: Path, out: Path) -> float:
    """Piper as a separate program (GPL-3.0). It runs on this machine; the voice file must already be there."""
    r = subprocess.run([sys.executable, "-m", "piper", "-m", str(model), "-f", str(out)],
                       input=text.replace("*", "").encode("utf-8"), capture_output=True)
    if r.returncode or not out.is_file():
        raise MediaError(f"piper failed: {r.stderr.decode('utf-8', 'replace').strip()[-400:]}")
    return probe(out)["seconds"]


def mix(voices: list[tuple[Path, float]], music: Path | None, music_db: float, seconds: float, out: Path) -> Path | None:
    """voices: (file, start second). Voice and music, quieter while somebody speaks, at about -14 LUFS."""
    if not voices and not music:
        return None
    args, graph = ["ffmpeg", "-y", "-v", "error"], []
    for path, _ in voices:
        args += ["-i", path]
    fmt = "aresample=48000,aformat=channel_layouts=stereo"
    for i, (_, start) in enumerate(voices):
        graph.append(f"[{i}:a]{fmt},adelay={round(start * 1000)}:all=1[v{i}]")
    if voices:
        graph.append("".join(f"[v{i}]" for i in range(len(voices)))
                     + f"amix=inputs={len(voices)}:normalize=0:duration=longest,apad,atrim=0:{seconds:.3f}[voice]")
    if music:
        args += ["-stream_loop", "-1", "-i", music]
        level = 0 if not voices else music_db
        graph.append(f"[{len(voices)}:a]{fmt},atrim=0:{seconds:.3f},volume={level}dB,afade=t=in:d=0.4,"
                     f"afade=t=out:st={max(0, seconds - 1.2):.3f}:d=1.2[music]")
    if voices and music:
        graph.append("[voice]asplit[a][key];[music][key]sidechaincompress=threshold=0.03:ratio=4:attack=30:release=400[duck];"
                     "[a][duck]amix=inputs=2:normalize=0[sum]")
    last = "sum" if voices and music else "voice" if voices else "music"
    graph.append(f"[{last}]loudnorm=I=-14:TP=-1.5:LRA=11,aresample=48000[out]")
    run(args + ["-filter_complex", ";".join(graph), "-map", "[out]", "-t", f"{seconds:.3f}", out])
    return out
