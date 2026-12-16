#!/usr/bin/env python3
"""쇼츠 소싱용 자막 추출·전사 파이프라인.

입력 영상(로컬 파일 또는 URL) -> FFmpeg로 16kHz 모노 오디오 추출 -> WhisperX 한국어 전사
(+ 단어 단위 정렬) -> 타임스탬프 .srt / .vtt / .txt 저장.

URL 다운로드(yt-dlp)가 막혀도 로컬 파일 입력만으로 동작합니다.

예)
  python transcribe.py 영상.mp4
  python transcribe.py "https://youtu.be/XXXXXXXXXXX" -o 결과폴더
  python transcribe.py 영상.mp4 --model small --no-align
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

URL_RE = re.compile(r"^https?://", re.I)


# ---------------------------------------------------------------- 자막 포맷

def _ts(seconds: float, sep: str) -> str:
    ms = max(0, int(round(float(seconds) * 1000)))
    h, ms = divmod(ms, 3_600_000)
    m, ms = divmod(ms, 60_000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d}{sep}{ms:03d}"


def _clean(segments: list[dict]) -> list[dict]:
    out = []
    for seg in segments:
        text = (seg.get("text") or "").strip()
        if not text or seg.get("start") is None or seg.get("end") is None:
            continue
        start, end = float(seg["start"]), float(seg["end"])
        if end <= start:
            end = start + 0.5
        out.append({"start": start, "end": end, "text": text})
    return out


def to_srt(segments: list[dict]) -> str:
    blocks = []
    for i, seg in enumerate(_clean(segments), 1):
        blocks.append(f"{i}\n{_ts(seg['start'], ',')} --> {_ts(seg['end'], ',')}\n{seg['text']}\n")
    return "\n".join(blocks)


def to_vtt(segments: list[dict]) -> str:
    lines = ["WEBVTT", ""]
    for seg in _clean(segments):
        lines += [f"{_ts(seg['start'], '.')} --> {_ts(seg['end'], '.')}", seg["text"], ""]
    return "\n".join(lines)


def to_txt(segments: list[dict], title: str = "", source: str = "") -> str:
    """기존 '자막받기'와 같은 [mm:ss] 줄 형식 (채팅에 바로 붙여넣기용)."""
    lines = []
    if title:
        lines.append(f"[자막] {title}")
    if source:
        lines.append(source)
    for seg in _clean(segments):
        total = int(seg["start"])
        lines.append(f"[{total // 60:02d}:{total % 60:02d}] {seg['text']}")
    return "\n".join(lines) + "\n"


def split_long(segments: list[dict], max_chars: int) -> list[dict]:
    """정렬된 단어 정보가 있으면 긴 문장을 max_chars 이하 자막으로 나눔 (쇼츠 화면용)."""
    if max_chars <= 0:
        return segments
    out = []
    for seg in segments:
        words = [w for w in seg.get("words") or [] if "start" in w and "end" in w]
        text = (seg.get("text") or "").strip()
        if len(text) <= max_chars or not words:
            out.append(seg)
            continue
        cur: list[dict] = []
        for w in words:
            cand = " ".join(x["word"].strip() for x in cur + [w])
            if cur and len(cand) > max_chars:
                out.append({"start": cur[0]["start"], "end": cur[-1]["end"],
                            "text": " ".join(x["word"].strip() for x in cur)})
                cur = []
            cur.append(w)
        if cur:
            out.append({"start": cur[0]["start"], "end": cur[-1]["end"],
                        "text": " ".join(x["word"].strip() for x in cur)})
    return out


# ---------------------------------------------------------------- 입력·오디오

def download(url: str, workdir: Path) -> tuple[Path, str]:
    """yt-dlp로 오디오만 받기. 실패하면 RuntimeError."""
    exe = shutil.which("yt-dlp")
    local = Path.home() / "yt-sub" / "yt-dlp.exe"  # '자막받기' 설치 위치
    if not exe and local.is_file():
        exe = str(local)
    cmd = [exe] if exe else [sys.executable, "-m", "yt_dlp"]
    out_tmpl = str(workdir / "source.%(ext)s")
    cmd += ["-f", "bestaudio/best", "--no-playlist", "-q", "--no-warnings",
            "--print", "after_move:title", "-o", out_tmpl, url]
    try:
        res = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8",
                             errors="replace", timeout=600)
    except (OSError, subprocess.TimeoutExpired) as e:
        raise RuntimeError(f"yt-dlp 실행 실패: {e}") from e
    files = [p for p in workdir.glob("source.*") if not p.name.endswith(".part")]
    if res.returncode != 0 or not files:
        msg = (res.stderr or res.stdout or "").strip().splitlines()
        raise RuntimeError("다운로드 실패: " + (msg[-1] if msg else f"exit {res.returncode}"))
    title = (res.stdout or "").strip().splitlines()
    return files[0], (title[-1] if title else "")


def extract_audio(src: Path, dst: Path, start: str | None = None, duration: str | None = None) -> Path:
    ffmpeg = shutil.which("ffmpeg")
    local = Path.home() / "yt-sub" / "ffmpeg.exe"
    if not ffmpeg and local.is_file():
        ffmpeg = str(local)
    if not ffmpeg:
        raise RuntimeError("ffmpeg를 찾지 못했어요. 설치 후 PATH에 추가해 주세요.")
    cmd = [ffmpeg, "-hide_banner", "-loglevel", "error", "-y"]
    if start:
        cmd += ["-ss", start]
    cmd += ["-i", str(src)]
    if duration:
        cmd += ["-t", duration]
    cmd += ["-vn", "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", str(dst)]
    res = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if res.returncode != 0 or not dst.exists() or dst.stat().st_size < 1000:
        raise RuntimeError("오디오 추출 실패 (오디오 트랙이 없는 파일일 수 있어요): " + res.stderr.strip())
    return dst


# ---------------------------------------------------------------- WhisperX

def transcribe(audio_path: Path, model_name: str, language: str, device: str,
               compute_type: str | None, batch_size: int, align: bool) -> list[dict]:
    try:
        import whisperx  # noqa: WPS433 (무거운 import는 여기서만)
    except ImportError as e:
        raise RuntimeError("whisperx가 없어요: pip install -r requirements.txt") from e

    if device == "auto":
        try:
            import torch
            device = "cuda" if torch.cuda.is_available() else "cpu"
        except ImportError:
            device = "cpu"
    if not compute_type:
        compute_type = "float16" if device == "cuda" else "int8"
    print(f"· 모델 {model_name} / {device} / {compute_type}", flush=True)

    audio = whisperx.load_audio(str(audio_path))
    model = whisperx.load_model(model_name, device, compute_type=compute_type, language=language)
    result = model.transcribe(audio, batch_size=batch_size, language=language)
    segments = result["segments"]
    print(f"· 전사 완료: {len(segments)}구간", flush=True)

    if align and segments:
        try:
            align_model, meta = whisperx.load_align_model(language_code=language, device=device)
            aligned = whisperx.align(segments, align_model, meta, audio, device,
                                     return_char_alignments=False)
            segments = aligned["segments"]
            print("· 단어 단위 시간 정렬 완료", flush=True)
        except Exception as e:  # 정렬 모델 다운로드 실패 등: 전사 결과는 그대로 사용
            print(f"! 시간 정렬 건너뜀 ({e.__class__.__name__}: {e})", file=sys.stderr, flush=True)
    return segments


# ---------------------------------------------------------------- main

def parse_time(value: str | None) -> float:
    """'90', '1:30', '00:01:30.5' -> 초."""
    if not value:
        return 0.0
    total = 0.0
    for part in str(value).split(":"):
        total = total * 60 + float(part)
    return total


def shift(segments: list[dict], offset: float) -> list[dict]:
    """--start로 잘라 전사했을 때 원본 영상 기준 시간으로 되돌림."""
    if not offset:
        return segments
    out = []
    for seg in segments:
        seg = dict(seg)
        for k in ("start", "end"):
            if seg.get(k) is not None:
                seg[k] = float(seg[k]) + offset
        if seg.get("words"):
            seg["words"] = [{**w, **{k: float(w[k]) + offset for k in ("start", "end") if k in w}}
                            for w in seg["words"]]
        out.append(seg)
    return out


def safe_stem(name: str) -> str:
    name = re.sub(r'[\\/:*?"<>|\s]+', "_", name).strip("._")
    return name[:80] or "transcript"


def video_id(url: str) -> str | None:
    m = re.search(r"(?:v=|youtu\.be/|shorts/|live/|embed/)([A-Za-z0-9_-]{11})", url)
    return m.group(1) if m else None


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="영상 -> 한국어 타임스탬프 자막(srt/vtt/txt)")
    p.add_argument("input", help="로컬 영상/오디오 파일 경로 또는 URL")
    p.add_argument("-o", "--out-dir", default=None, help="결과 폴더 (기본: 입력 파일 옆, URL이면 ./transcripts)")
    p.add_argument("--name", default=None, help="결과 파일 이름 (확장자 제외)")
    p.add_argument("--model", default="large-v3",
                   help="Whisper 모델: tiny/base/small/medium/large-v3 (기본 large-v3, CPU면 small 추천)")
    p.add_argument("--language", default="ko")
    p.add_argument("--device", default="auto", choices=["auto", "cpu", "cuda"])
    p.add_argument("--compute-type", default=None, help="float16/int8 등 (기본: GPU float16, CPU int8)")
    p.add_argument("--batch-size", type=int, default=8)
    p.add_argument("--no-align", action="store_true", help="단어 단위 정렬 생략 (더 빠름)")
    p.add_argument("--max-chars", type=int, default=0,
                   help="자막 한 줄 최대 글자 수 (정렬 결과로 나눔, 예: 18). 0이면 문장 그대로")
    p.add_argument("--start", default=None,
                   help="이 시점부터만 (예: 00:01:30). 자막 시간은 원본 영상 기준으로 맞춰짐")
    p.add_argument("--duration", default=None, help="이 길이만 (예: 60)")
    p.add_argument("--formats", default="srt,vtt,txt,json", help="저장할 형식 (쉼표 구분)")
    p.add_argument("--keep-audio", action="store_true", help="추출한 wav도 결과 폴더에 저장")
    a = p.parse_args(argv)

    is_url = bool(URL_RE.match(a.input))
    with tempfile.TemporaryDirectory(prefix="transcribe_") as tmp:
        tmpdir = Path(tmp)
        title = ""
        if is_url:
            print("· 다운로드 중...", flush=True)
            try:
                src, title = download(a.input, tmpdir)
            except RuntimeError as e:
                print(f"! {e}\n  네트워크가 막혀 있으면 영상을 직접 받아서 파일 경로로 실행해 주세요:\n"
                      f"    python transcribe.py 받은영상.mp4", file=sys.stderr)
                return 2
            stem = a.name or video_id(a.input) or safe_stem(title)
            out_dir = Path(a.out_dir or "transcripts")
        else:
            src = Path(a.input).expanduser()
            if not src.is_file():
                print(f"! 파일이 없어요: {src}", file=sys.stderr)
                return 2
            stem = a.name or safe_stem(src.stem)
            out_dir = Path(a.out_dir) if a.out_dir else src.parent
            title = src.stem

        print("· 오디오 추출 중 (FFmpeg)...", flush=True)
        try:
            wav = extract_audio(src, tmpdir / "audio.wav", a.start, a.duration)
        except RuntimeError as e:
            print(f"! {e}", file=sys.stderr)
            return 3

        try:
            segments = transcribe(wav, a.model, a.language, a.device, a.compute_type,
                                  a.batch_size, not a.no_align)
        except RuntimeError as e:
            print(f"! {e}", file=sys.stderr)
            return 4

        out_dir.mkdir(parents=True, exist_ok=True)
        if a.keep_audio:
            shutil.copy(wav, out_dir / f"{stem}.wav")

    segments = shift(segments, parse_time(a.start))
    subs = split_long(segments, a.max_chars)
    source = f"https://youtu.be/{video_id(a.input)}" if is_url and video_id(a.input) else (a.input if is_url else "")
    writers = {
        "srt": lambda: to_srt(subs),
        "vtt": lambda: to_vtt(subs),
        "txt": lambda: to_txt(subs, title, source),
        "json": lambda: json.dumps(segments, ensure_ascii=False, indent=1, default=float),
    }
    written = []
    for fmt in [f.strip() for f in a.formats.split(",") if f.strip()]:
        if fmt not in writers:
            print(f"! 모르는 형식 건너뜀: {fmt}", file=sys.stderr)
            continue
        path = out_dir / f"{stem}.{fmt}"
        path.write_text(writers[fmt](), encoding="utf-8")
        written.append(path)
    for path in written:
        print(f"✓ {path}")
    return 0


if __name__ == "__main__":
    if os.name == "nt":
        try:
            sys.stdout.reconfigure(encoding="utf-8")
            sys.stderr.reconfigure(encoding="utf-8")
        except Exception:
            pass
    sys.exit(main())
