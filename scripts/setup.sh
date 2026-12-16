#!/usr/bin/env bash
# 연예인추천템 쇼츠 제작 도구 설치 + 동작 확인
#   - FFmpeg      : 영상 자르기·합치기·인코딩
#   - WhisperX    : 음성 → 단어 단위 타임스탬프 자막
#   - HyperFrames : HTML로 자막·그래픽 영상 렌더 (HeyGen, Node 22.19+)
#
# 사용법:
#   bash scripts/setup.sh           # 설치 후 버전 확인
#   bash scripts/setup.sh --check   # 설치 없이 버전만 확인
#
# 환경 변수:
#   VENV_DIR         WhisperX용 파이썬 가상환경 위치 (기본: .venv-video)
#   NODE_PREFIX      HyperFrames 설치 위치 (기본: .tools/hyperframes)
#   TORCH_INDEX_URL  PyTorch 받을 주소 (기본: CPU 전용 휠, 막혀 있으면 PyPI로 자동 전환)
#   PYTHON           사용할 파이썬 (3.10 ~ 3.13)
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
VENV_DIR="${VENV_DIR:-$ROOT/.venv-video}"
NODE_PREFIX="${NODE_PREFIX:-$ROOT/.tools/hyperframes}"
TORCH_INDEX_URL="${TORCH_INDEX_URL:-https://download.pytorch.org/whl/cpu}"
WHISPERX_SPEC="${WHISPERX_SPEC:-whisperx}"
HYPERFRAMES_SPEC="${HYPERFRAMES_SPEC:-hyperframes}"

CHECK_ONLY=0
[[ "${1:-}" == "--check" ]] && CHECK_ONLY=1

log()  { printf '\n\033[1;34m==> %s\033[0m\n' "$*"; }
ok()   { printf '\033[1;32m[OK]\033[0m %s\n' "$*"; }
fail() { printf '\033[1;31m[실패]\033[0m %s\n' "$*"; }

SUDO=""
if [[ $EUID -ne 0 ]] && command -v sudo >/dev/null 2>&1; then SUDO="sudo"; fi

# ---------- FFmpeg ----------
install_ffmpeg() {
  if command -v ffmpeg >/dev/null 2>&1; then return; fi
  log "FFmpeg 설치"
  if command -v apt-get >/dev/null 2>&1; then
    $SUDO apt-get update -y && $SUDO apt-get install -y ffmpeg
  elif command -v brew >/dev/null 2>&1; then
    brew install ffmpeg
  elif command -v dnf >/dev/null 2>&1; then
    $SUDO dnf install -y ffmpeg
  else
    fail "패키지 관리자를 찾지 못했습니다. FFmpeg를 직접 설치해 주세요: https://ffmpeg.org/download.html"
    return 1
  fi
}

# ---------- WhisperX ----------
pick_python() {
  local candidates=("${PYTHON:-}" python3.12 python3.11 python3.13 python3.10 python3)
  for p in "${candidates[@]}"; do
    [[ -z "$p" ]] && continue
    command -v "$p" >/dev/null 2>&1 || continue
    if "$p" -c 'import sys; sys.exit(0 if (3,10) <= sys.version_info[:2] <= (3,13) else 1)'; then
      echo "$p"; return 0
    fi
  done
  return 1
}

install_whisperx() {
  if [[ -x "$VENV_DIR/bin/whisperx" ]]; then return; fi
  log "WhisperX 설치 (PyTorch 포함, 수 GB라 몇 분 걸립니다)"
  local py
  py="$(pick_python)" || { fail "파이썬 3.10~3.13이 필요합니다."; return 1; }
  "$py" -m venv "$VENV_DIR"
  local pip="$VENV_DIR/bin/pip"
  "$pip" install -q --upgrade pip

  # GPU가 없는 PC·클라우드는 CPU 전용 PyTorch가 훨씬 작습니다.
  # 그 주소에 닿지 못하면 PyPI 기본 휠로 설치합니다.
  if [[ "$(uname -s)" == "Linux" ]] && curl -sfI --max-time 10 "$TORCH_INDEX_URL/" >/dev/null 2>&1; then
    "$pip" install "$WHISPERX_SPEC" --extra-index-url "$TORCH_INDEX_URL"
  else
    "$pip" install "$WHISPERX_SPEC"
  fi
}

# ---------- HyperFrames ----------
install_hyperframes() {
  if [[ -x "$NODE_PREFIX/node_modules/.bin/hyperframes" ]]; then return; fi
  log "HyperFrames 설치"
  command -v node >/dev/null 2>&1 || { fail "Node.js 22.19 이상이 필요합니다: https://nodejs.org"; return 1; }
  node -e 'const [a,b]=process.versions.node.split(".").map(Number); process.exit(a>22||(a===22&&b>=19)?0:1)' \
    || { fail "Node.js 22.19 이상이 필요합니다 (현재 $(node --version))."; return 1; }
  mkdir -p "$NODE_PREFIX"
  npm install --prefix "$NODE_PREFIX" --no-fund --no-audit "$HYPERFRAMES_SPEC"
}

# ---------- 확인 ----------
verify() {
  log "도구 버전 확인"
  local status=0

  if command -v ffmpeg >/dev/null 2>&1; then
    ok "FFmpeg      : $(ffmpeg -hide_banner -version | head -n1)"
  else
    fail "FFmpeg 없음"; status=1
  fi

  if [[ -x "$VENV_DIR/bin/python" ]] && v="$("$VENV_DIR/bin/python" -c '
import importlib.metadata as m, whisperx, torch
print("whisperx", m.version("whisperx"), "(torch " + torch.__version__ + ")")' 2>/dev/null)"; then
    ok "WhisperX    : $v"
  else
    fail "WhisperX 없음 또는 불러오기 실패 ($VENV_DIR)"; status=1
  fi

  local hf="$NODE_PREFIX/node_modules/.bin/hyperframes"
  if [[ -x "$hf" ]] && v="$("$hf" --version 2>/dev/null | tail -n1)"; then
    ok "HyperFrames : hyperframes $v (node $(node --version))"
  else
    fail "HyperFrames 없음 ($NODE_PREFIX)"; status=1
  fi

  if [[ $status -eq 0 ]]; then
    printf '\n모두 준비됐습니다. 실행 방법:\n'
    printf '  %s/bin/whisperx 영상.mp4 --model small --language ko --compute_type int8\n' "${VENV_DIR#$ROOT/}"
    printf '  %s/node_modules/.bin/hyperframes --help\n' "${NODE_PREFIX#$ROOT/}"
  fi
  return $status
}

if [[ $CHECK_ONLY -eq 0 ]]; then
  install_ffmpeg
  install_whisperx
  install_hyperframes
fi
verify
