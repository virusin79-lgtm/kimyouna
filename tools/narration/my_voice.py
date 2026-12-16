#!/usr/bin/env python3
"""휴대폰으로 직접 녹음한 내 목소리를 쇼츠 내레이션 mp3로 다듬습니다.

하는 일 (순서대로):
  1. 앞뒤 빈 소리 자르기
  2. 웅웅거리는 저음·바람 소리 줄이기 + 배경 잡음 약하게 줄이기 (숨소리는 남김)
  3. 숨소리도 없는 빈 쉼만 최대 0.12초로 줄이기
  4. 1.2배 빠르게 (목소리 높이는 그대로) + 가벼운 소리 보정
  5. 소리 크기를 쇼츠 기준(-15 LUFS)으로 맞추기
  6. (선택) 배경음악을 아주 작게(-32 LUFS) 깔기

사용 예:
    python tools/narration/my_voice.py 녹음.m4a
    python tools/narration/my_voice.py 녹음.m4a -o 내레이션.mp3 --speed 1.3
    python tools/narration/my_voice.py 녹음.m4a --bgm 선택_ModernKPop_Kulakovka.mp3

휴대폰 녹음 파일(m4a, mp3, wav, 동영상 mp4 등) 모두 됩니다. ffmpeg 가 필요합니다.
표준 라이브러리만 씁니다. ElevenLabs 같은 외부 서비스를 쓰지 않으므로
결과물은 본인 목소리 그대로라 수익 영상에 자유롭게 쓸 수 있습니다.
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys

# 채널 기본값 (2026-12-16 사용자 확정: 원래 음높이, 1.2배, 숨소리 살리기, 가벼운 보정)
DEFAULT_SPEED = 1.2
DEFAULT_MAX_PAUSE = 0.12
VOICE_LUFS = -15.0
BGM_LUFS = -32.0


def find_ffmpeg():
    exe = shutil.which("ffmpeg")
    if not exe:
        # Windows 사용자 PC: 자막받기 도구가 ffmpeg 를 %USERPROFILE%\yt-sub 에 둠
        cand = os.path.join(os.path.expanduser("~"), "yt-sub", "ffmpeg.exe")
        if os.path.exists(cand):
            exe = cand
    if not exe:
        sys.exit("ffmpeg 가 없습니다. 영상 도구 설치 스크립트로 설치하거나 %USERPROFILE%\\yt-sub 에 넣어 주세요.")
    return exe


def atempo_chain(speed):
    """atempo 는 한 번에 0.5~2.0 만 받으므로 나눠서 겁니다."""
    parts = []
    s = speed
    while s > 2.0:
        parts.append(2.0)
        s /= 2.0
    while s < 0.5:
        parts.append(0.5)
        s /= 0.5
    parts.append(s)
    return ["atempo=%.4f" % p for p in parts if abs(p - 1.0) > 1e-3]


def cleanup_filters(args):
    f = [
        # 휴대폰 녹음은 스테레오/48k 가 섞여 있으니 먼저 맞춤
        "aformat=channel_layouts=mono",
        "aresample=48000",
        # 웅웅거림·바람·책상 울림 같은 낮은 소리 제거
        "highpass=f=80",
        # 앞부분 빈 소리 자르기
        "silenceremove=start_periods=1:start_duration=0.05:start_threshold=%ddB" % args.threshold,
    ]
    if args.denoise > 0:
        # 배경 잡음 줄이기. tn=1: 녹음하는 동안 잡음 크기를 계속 따라감
        f.append("afftdn=nr=%d:nf=-40:tn=1" % args.denoise)
    if args.max_pause > 0:
        f.append("silenceremove=stop_periods=-1:stop_duration=%.2f:stop_threshold=%ddB"
                 % (args.max_pause, args.threshold))
    # 뒷부분 빈 소리 자르기 (뒤집어서 앞을 자른 뒤 다시 뒤집기)
    f += ["areverse",
          "silenceremove=start_periods=1:start_duration=0.05:start_threshold=%ddB" % args.threshold,
          "areverse"]
    if args.pitch:
        # 음높이만 올리기/내리기: 재생 속도를 바꿔 음을 옮긴 뒤 atempo 로 길이를 되돌림
        r = 2 ** (args.pitch / 12.0)
        f += ["asetrate=%d" % round(48000 * r), "aresample=48000"]
        f += atempo_chain(args.speed / r)
    else:
        f += atempo_chain(args.speed)
    if not args.no_polish:
        # 가벼운 보정: 답답한 저음 조금 줄이고, 또렷함·맑은 고음 살짝, 소리 크기 고르게
        f += ["equalizer=f=250:t=q:w=1:g=-1.5", "equalizer=f=3500:t=q:w=1.5:g=1.5",
              "highshelf=f=10000:g=2",
              "acompressor=threshold=-22dB:ratio=2:attack=10:release=150:makeup=1"]
    return f


def measure_loudness(ffmpeg, src, pre_filters, target):
    """loudnorm 1차 측정 (2단계로 하면 더 정확하고 자연스러움)."""
    af = ",".join(pre_filters + ["loudnorm=I=%.1f:TP=-1.5:LRA=11:print_format=json" % target])
    r = subprocess.run([ffmpeg, "-hide_banner", "-nostats", "-i", src, "-af", af, "-f", "null", "-"],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    m = re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", r.stderr, re.S)
    if not m:
        return None
    return json.loads(m.group(0))


def loudnorm_filter(target, stats):
    base = "loudnorm=I=%.1f:TP=-1.5:LRA=11" % target
    if not stats:
        return base
    return base + (":measured_I=%s:measured_TP=%s:measured_LRA=%s:measured_thresh=%s:offset=%s:linear=true"
                   % (stats["input_i"], stats["input_tp"], stats["input_lra"],
                      stats["input_thresh"], stats["target_offset"]))


def duration(ffmpeg, path):
    r = subprocess.run([ffmpeg, "-hide_banner", "-i", path], capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    m = re.search(r"Duration: (\d+):(\d+):([\d.]+)", r.stderr)
    return int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3)) if m else None


def main():
    p = argparse.ArgumentParser(description="직접 녹음한 내 목소리를 쇼츠 내레이션으로 다듬기")
    p.add_argument("input", help="녹음 파일 (m4a, mp3, wav, mp4 …)")
    p.add_argument("-o", "--output", help="저장할 mp3 (기본: 원본이름_내레이션.mp3)")
    p.add_argument("--speed", type=float, default=DEFAULT_SPEED, help="빠르기 (기본 1.2배, 1이면 그대로)")
    p.add_argument("--max-pause", type=float, default=DEFAULT_MAX_PAUSE,
                   help="문장 사이 쉼 최대 초 (기본 0.12, 0이면 줄이지 않음)")
    p.add_argument("--pitch", type=float, default=0,
                   help="목소리 음높이를 반음 단위로 올리기/내리기 (예: 2 = 반음 두 개 높게, 기본 0)")
    p.add_argument("--no-polish", action="store_true", help="가벼운 소리 보정(EQ·컴프레서) 끄기")
    p.add_argument("--denoise", type=int, default=6,
                   help="잡음 줄이기 세기 0~30 (기본 6 = 숨소리·목소리 결 살림, 0이면 끔. 너무 세면 목소리가 뭉개짐)")
    p.add_argument("--threshold", type=int, default=-58,
                   help="이 크기(dB)보다 작으면 '빈 소리'로 봄 (기본 -58 = 숨소리는 남김. 숨소리까지 지우려면 -45)")
    p.add_argument("--loudness", type=float, default=VOICE_LUFS, help="목소리 크기 LUFS (기본 -15)")
    p.add_argument("--bgm", help="밑에 깔 배경음악 파일 (선택)")
    p.add_argument("--bgm-loudness", type=float, default=BGM_LUFS, help="배경음악 크기 LUFS (기본 -32)")
    args = p.parse_args()

    if not os.path.exists(args.input):
        sys.exit("파일이 없습니다: %s" % args.input)
    if not 0.5 <= args.speed <= 3.0:
        sys.exit("--speed 는 0.5~3.0 사이로 주세요")
    ffmpeg = find_ffmpeg()
    out = args.output or os.path.splitext(args.input)[0] + "_내레이션.mp3"

    pre = cleanup_filters(args)
    stats = measure_loudness(ffmpeg, args.input, pre, args.loudness)
    voice_chain = ",".join(pre + [loudnorm_filter(args.loudness, stats), "aresample=44100"])

    cmd = [ffmpeg, "-y", "-hide_banner", "-loglevel", "error", "-i", args.input]
    if args.bgm:
        if not os.path.exists(args.bgm):
            sys.exit("배경음악 파일이 없습니다: %s" % args.bgm)
        bstats = measure_loudness(ffmpeg, args.bgm, [], args.bgm_loudness)
        cmd += ["-stream_loop", "-1", "-i", args.bgm]
        fc = ("[0:a]%s,aformat=channel_layouts=stereo[v];"
              "[1:a]aformat=channel_layouts=stereo,%s,aresample=44100[m];"
              "[m][v]amix=inputs=2:duration=shortest:normalize=0,alimiter=limit=0.89[out]"
              ) % (voice_chain, loudnorm_filter(args.bgm_loudness, bstats))
        cmd += ["-filter_complex", fc, "-map", "[out]"]
    else:
        cmd += ["-af", voice_chain]
    cmd += ["-c:a", "libmp3lame", "-b:a", "192k", out]
    r = subprocess.run(cmd)
    if r.returncode != 0:
        sys.exit("ffmpeg 처리 실패")

    before, after = duration(ffmpeg, args.input), duration(ffmpeg, out)
    if before and after:
        print("완성: %s  (%.1f초 → %.1f초)" % (out, before, after))
    else:
        print("완성: %s" % out)


if __name__ == "__main__":
    main()
