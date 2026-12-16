# kimyouna

연예인추천템 쇼츠 제작용 도구 모음입니다.

- `tools/subtitle/` : 윈도우 PC에서 유튜브 원본 자막·영상을 받는 스크립트
- `scripts/setup.sh` : 영상 편집 도구(FFmpeg, WhisperX, HyperFrames) 설치·확인 스크립트

## 영상 도구 설치 (`scripts/setup.sh`)

| 도구 | 하는 일 |
| --- | --- |
| FFmpeg | 영상 자르기·합치기·인코딩 |
| WhisperX | 내레이션 음성에서 단어 단위 타임스탬프 자막 만들기 |
| HyperFrames | HTML로 만든 자막·그래픽을 MP4로 렌더 (HeyGen 오픈소스) |

### 준비물

- Linux 또는 macOS (윈도우는 WSL의 Ubuntu에서 실행)
- Python 3.10 ~ 3.13
- Node.js 22.19 이상
- 디스크 여유 약 8GB (PyTorch가 큽니다)

### 실행

```bash
bash scripts/setup.sh           # 설치하고 버전 확인
bash scripts/setup.sh --check   # 설치 없이 버전만 확인
```

이미 설치된 도구는 건너뛰므로 여러 번 실행해도 됩니다. 마지막에 아래처럼 세 줄이 모두 `[OK]`면 준비 끝입니다.

```
[OK] FFmpeg      : ffmpeg version 6.1.1 ...
[OK] WhisperX    : whisperx 3.8.6 (torch 2.8.0+cu128)
[OK] HyperFrames : hyperframes 0.10.46 (node v22.23.5)
```

설치 위치는 저장소 안이고 git에는 올라가지 않습니다.

- WhisperX: `.venv-video/` (파이썬 가상환경)
- HyperFrames: `.tools/hyperframes/`

### 사용 예

```bash
# 내레이션 → 한국어 자막(srt, 단어 타이밍 포함)
.venv-video/bin/whisperx narration.mp3 --model small --language ko --compute_type int8 --output_format srt

# HyperFrames 프로젝트 만들고 렌더
.tools/hyperframes/node_modules/.bin/hyperframes init my-short
.tools/hyperframes/node_modules/.bin/hyperframes render
```

### 설정 바꾸기 (환경 변수)

| 변수 | 기본값 | 설명 |
| --- | --- | --- |
| `VENV_DIR` | `.venv-video` | WhisperX 가상환경 위치 |
| `NODE_PREFIX` | `.tools/hyperframes` | HyperFrames 설치 위치 |
| `TORCH_INDEX_URL` | PyTorch CPU 전용 주소 | 닿지 않으면 PyPI 기본(GPU 포함) 휠로 자동 설치 |
| `PYTHON` | 자동 선택 | 특정 파이썬 지정 |
| `WHISPERX_SPEC`, `HYPERFRAMES_SPEC` | 최신 버전 | 버전 고정 시 예: `whisperx==3.8.6` |

### 참고

- WhisperX는 처음 실행할 때 음성 모델을 `huggingface.co`에서 받습니다. 인터넷이 막힌 환경에서는 그 주소를 허용해야 합니다.
- HyperFrames 렌더는 헤드리스 크롬을 사용하며, 처음 렌더할 때 자동으로 받습니다.
