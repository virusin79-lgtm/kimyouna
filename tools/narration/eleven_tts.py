#!/usr/bin/env python3
"""대본 텍스트로 ElevenLabs 한국어 내레이션 mp3를 만듭니다.

사용 예:
    python tools/narration/eleven_tts.py 대본.txt -o 내레이션.mp3
    python tools/narration/eleven_tts.py --text "안녕하세요" -o sample.mp3
    python tools/narration/eleven_tts.py --list-voices

API 키:
    - 클라우드 환경: Network secrets 에 api.elevenlabs.io / xi-api-key 로 넣어 두면
      프록시가 헤더를 붙여 주므로 키 없이 실행됩니다.
    - 내 PC: 환경 변수 ELEVENLABS_API_KEY 에 키를 넣고 실행합니다.
    키를 이 파일이나 저장소에 적지 마세요.

표준 라이브러리만 씁니다. 긴 대본은 문장 단위로 나눠 만든 뒤 이어 붙입니다
(ffmpeg 가 있으면 ffmpeg 로, 없으면 mp3 바이트를 그대로 이어 붙임).
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request

API = os.environ.get("ELEVENLABS_API_BASE", "https://api.elevenlabs.io/v1")
DEFAULT_MODEL = "eleven_v3"
# 채널 기본 목소리: Jessica(밝고 발랄한 여성, 2026-12-16 사용자 선택). --voice 또는 ELEVENLABS_VOICE_ID 로 바꿀 수 있습니다.
DEFAULT_VOICE = "cgSgspJ2msm6clMCkdW9"
# language_code 를 받는 모델 (multilingual_v2 / flash 는 무시하거나 거부함)
LANG_MODELS = ("eleven_v3", "eleven_v4")
CHUNK_CHARS = 2000
# 채널 기본 속도(2026-12-16 사용자: 1.3배보다 아주 조금 빠르게 → 1.35배, 쉼은 짧게).
DEFAULT_SPEED = 1.35
DEFAULT_MAX_PAUSE = 0.12
ENGINE_MAX_SPEED = 1.2  # ElevenLabs 가 받는 최대 속도. 나머지는 ffmpeg atempo 로 올림
# eleven_v3 는 voice_settings.speed 를 무시함(2026-12-16 실측) → 속도는 전부 ffmpeg 로
NO_SPEED_MODELS = ("eleven_v3",)


def headers(json_body=True):
    h = {"Accept": "audio/mpeg" if json_body else "application/json"}
    if json_body:
        h["Content-Type"] = "application/json"
    key = os.environ.get("ELEVENLABS_API_KEY", "").strip()
    if key:
        h["xi-api-key"] = key
    return h


def request(url, body=None, accept_json=False, retries=3):
    data = json.dumps(body).encode("utf-8") if body is not None else None
    h = headers(json_body=body is not None)
    if accept_json:
        h["Accept"] = "application/json"
    for attempt in range(retries):
        req = urllib.request.Request(url, data=data, headers=h, method="POST" if data else "GET")
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            msg = e.read().decode("utf-8", "replace")[:500]
            if e.code in (429, 500, 502, 503) and attempt < retries - 1:
                time.sleep(2 * (attempt + 1))
                continue
            if e.code == 401:
                msg += "\n→ API 키가 없거나 틀렸습니다. ELEVENLABS_API_KEY 또는 환경의 Network secret 을 확인하세요."
            sys.exit(f"ElevenLabs 오류 {e.code}: {msg}")
        except urllib.error.URLError as e:
            if attempt < retries - 1:
                time.sleep(2 * (attempt + 1))
                continue
            sys.exit(f"ElevenLabs 연결 실패: {e.reason}")


def split_text(text, limit=CHUNK_CHARS):
    """문장 경계(. ! ? … 줄바꿈)에서 limit 이하 조각으로 나눕니다."""
    text = re.sub(r"[ \t]+", " ", text.strip())
    sentences = [s.strip() for s in re.split(r"(?<=[.!?…。！？])\s+|\n+", text) if s.strip()]
    chunks, cur = [], ""
    for s in sentences:
        while len(s) > limit:  # 아주 긴 문장은 강제로 자름
            if cur:
                chunks.append(cur)
                cur = ""
            chunks.append(s[:limit])
            s = s[limit:]
        if cur and len(cur) + 1 + len(s) > limit:
            chunks.append(cur)
            cur = s
        else:
            cur = f"{cur} {s}".strip()
    if cur:
        chunks.append(cur)
    return chunks


def build_body(text, args, prev_text=None, next_text=None):
    body = {
        "text": text,
        "model_id": args.model,
        "voice_settings": {
            "stability": args.stability,
            "similarity_boost": args.similarity,
            "style": args.style,
            "use_speaker_boost": True,
            "speed": engine_speed(args.speed, args.model),
        },
    }
    if args.model.startswith(LANG_MODELS):
        body["language_code"] = "ko"
    if args.seed is not None:
        body["seed"] = args.seed
    if prev_text:
        body["previous_text"] = prev_text[-500:]
    if next_text:
        body["next_text"] = next_text[:500]
    return body


def engine_speed(speed, model=""):
    if model.startswith(NO_SPEED_MODELS):
        return 1.0
    return max(0.7, min(ENGINE_MAX_SPEED, speed))


def post_process(path, speed, max_pause, model=""):
    """ElevenLabs 상한(1.2배)을 넘는 속도와 문장 사이 쉼 줄이기를 ffmpeg 로 처리합니다."""
    tempo = speed / engine_speed(speed, model)
    filters = []
    if max_pause and max_pause > 0:
        filters.append("silenceremove=stop_periods=-1:stop_duration=%.2f:stop_threshold=-40dB" % max_pause)
    if abs(tempo - 1.0) > 0.01:
        filters.append("atempo=%.4f" % tempo)
    if not filters:
        return
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        print("주의: ffmpeg 가 없어 %.2f배까지만 빨라지고 쉼 줄이기를 건너뜁니다" % engine_speed(speed, model))
        return
    tmp = path + ".tmp.mp3"
    subprocess.run([ffmpeg, "-y", "-loglevel", "error", "-i", path, "-af", ",".join(filters),
                    "-c:a", "libmp3lame", "-b:a", "128k", tmp], check=True)
    os.replace(tmp, path)


def join_mp3(parts, out):
    if len(parts) == 1:
        shutil.copyfile(parts[0], out)
        return
    ffmpeg = shutil.which("ffmpeg")
    if ffmpeg:
        with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False, encoding="utf-8") as f:
            for p in parts:
                f.write("file '%s'\n" % os.path.abspath(p).replace("'", "'\\''"))
            lst = f.name
        try:
            subprocess.run([ffmpeg, "-y", "-loglevel", "error", "-f", "concat", "-safe", "0",
                            "-i", lst, "-c", "copy", out], check=True)
        finally:
            os.unlink(lst)
    else:
        with open(out, "wb") as w:
            for p in parts:
                with open(p, "rb") as r:
                    w.write(r.read())


def list_voices():
    data = json.loads(request(f"{API}/voices", accept_json=True))
    for v in data.get("voices", []):
        labels = v.get("labels") or {}
        desc = ", ".join(str(x) for x in (labels.get("gender"), labels.get("age"), labels.get("accent")) if x)
        print(f"{v['voice_id']}\t{v.get('name', '')}\t{desc}")


def main():
    ap = argparse.ArgumentParser(description="대본 → ElevenLabs 한국어 내레이션 mp3")
    ap.add_argument("script", nargs="?", help="대본 텍스트 파일 (UTF-8)")
    ap.add_argument("--text", help="파일 대신 바로 넣을 문장")
    ap.add_argument("-o", "--out", default="narration.mp3", help="저장할 mp3 경로")
    ap.add_argument("--voice", default=os.environ.get("ELEVENLABS_VOICE_ID", DEFAULT_VOICE))
    ap.add_argument("--model", default=os.environ.get("ELEVENLABS_MODEL", DEFAULT_MODEL),
                    help="eleven_v3(기본) / eleven_multilingual_v2 / eleven_v4 / eleven_flash_v2_5")
    ap.add_argument("--format", default="mp3_44100_128", help="output_format")
    ap.add_argument("--speed", type=float, default=DEFAULT_SPEED,
                    help="최종 속도 0.7~2.0 (기본 1.35). 1.2 넘는 부분은 ffmpeg 로 빠르게 함")
    ap.add_argument("--max-pause", type=float, default=DEFAULT_MAX_PAUSE,
                    help="문장 사이 쉼 최대 초 (기본 0.12, 0이면 그대로)")
    ap.add_argument("--stability", type=float, default=0.5)
    ap.add_argument("--similarity", type=float, default=0.75)
    ap.add_argument("--style", type=float, default=0.0)
    ap.add_argument("--seed", type=int)
    ap.add_argument("--list-voices", action="store_true", help="쓸 수 있는 목소리 목록 출력")
    ap.add_argument("--dry-run", action="store_true", help="API 호출 없이 나눈 조각만 보여 줌")
    args = ap.parse_args()

    if args.list_voices:
        list_voices()
        return

    if args.text:
        text = args.text
    elif args.script:
        with open(args.script, encoding="utf-8-sig") as f:
            text = f.read()
    else:
        ap.error("대본 파일 또는 --text 가 필요합니다")

    chunks = split_text(text)
    if not chunks:
        sys.exit("대본이 비어 있습니다")
    print(f"{len(text)}자 → {len(chunks)}조각, 모델 {args.model}, 목소리 {args.voice}, 속도 {args.speed}배")
    if args.dry_run:
        for i, c in enumerate(chunks, 1):
            print(f"--- {i} ({len(c)}자)\n{c}")
        return

    url = f"{API}/text-to-speech/{args.voice}?output_format={args.format}"
    tmpdir = tempfile.mkdtemp(prefix="eleven_")
    parts = []
    try:
        for i, chunk in enumerate(chunks):
            prev_text = chunks[i - 1] if i > 0 else None
            next_text = chunks[i + 1] if i + 1 < len(chunks) else None
            audio = request(url, build_body(chunk, args, prev_text, next_text))
            p = os.path.join(tmpdir, f"{i:03d}.mp3")
            with open(p, "wb") as f:
                f.write(audio)
            parts.append(p)
            print(f"  {i + 1}/{len(chunks)} 완료 ({len(audio) // 1024} KB)")
        os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
        join_mp3(parts, args.out)
        post_process(args.out, args.speed, args.max_pause, args.model)
    finally:
        shutil.rmtree(tmpdir, ignore_errors=True)
    print(f"저장: {args.out}")


if __name__ == "__main__":
    main()
