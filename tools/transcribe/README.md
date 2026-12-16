# 자막 추출·전사 파이프라인 (WhisperX)

쇼츠 소싱용으로 영상의 말소리를 한국어 자막으로 바꿉니다.
유튜브 자막이 없는 영상, 인스타·틱톡에서 받은 영상, 직접 찍은 영상에 씁니다.

```
영상(파일 또는 링크) → FFmpeg 오디오 추출(16kHz 모노) → WhisperX 한국어 전사 → 단어 단위 시간 정렬 → .srt / .vtt / .txt / .json
```

링크 다운로드(yt-dlp)가 막혀도 **영상 파일만 있으면 그대로 동작**합니다.

## 가장 쉬운 사용법 (윈도우)

1. 처음 한 번만 설치 (아래 "설치")
2. `전사하기.bat` 위로 영상 파일을 **끌어다 놓기**
   (또는 더블클릭 후 유튜브 링크를 붙여넣고 Enter)
3. 영상 파일 옆에 `영상이름.srt`, `.vtt`, `.txt`가 생깁니다.
   `.txt`는 기존 "자막받기"와 같은 `[00:12] 문장` 형식이라 채팅에 바로 붙여넣으면 됩니다.

`전사하기.bat`은 쇼츠 화면용으로 자막 한 줄을 18자 이하로 나눕니다(`--max-chars 18`).

## 설치

필요한 것: Python 3.10~3.13, FFmpeg

```bat
winget install Gyan.FFmpeg
pip install -r requirements.txt
```

NVIDIA 그래픽카드가 있으면 훨씬 빠릅니다. 이때는 위 명령 **전에** CUDA용 torch를 먼저 설치하세요.

```bat
pip install torch==2.8.0 torchaudio==2.8.0 torchvision==0.23.0 --index-url https://download.pytorch.org/whl/cu128
```

처음 실행할 때 Whisper 모델과 한국어 정렬 모델(`kresnik/wav2vec2-large-xlsr-korean`)을
Hugging Face에서 자동으로 받습니다(수 GB, 한 번만).

## 명령어로 쓰기

```bash
python transcribe.py 영상.mp4                       # 영상 옆에 결과 저장
python transcribe.py "https://youtu.be/XXXXXXXXXXX"  # 링크 → ./transcripts/영상ID.*
python transcribe.py 영상.mp4 --model small          # CPU만 있을 때 (빠름, 정확도 조금 낮음)
python transcribe.py 영상.mp4 --start 00:01:30 --duration 60   # 1분 30초부터 60초만
python transcribe.py 영상.mp4 --max-chars 18 -o 결과폴더
```

| 옵션 | 설명 | 기본값 |
|---|---|---|
| `--model` | `tiny` `base` `small` `medium` `large-v3` | `large-v3` |
| `--device` | `auto` `cpu` `cuda` | `auto` (GPU 있으면 GPU) |
| `--no-align` | 단어 단위 시간 정렬 생략 (더 빠름, 시간 조금 덜 정확) | 정렬함 |
| `--max-chars N` | 자막 한 줄을 N자 이하로 나눔 (정렬 결과 사용) | 0 = 문장 그대로 |
| `--start`, `--duration` | 일부 구간만 전사. 자막 시간은 **원본 영상 기준**으로 맞춰짐 | 전체 |
| `-o`, `--name` | 결과 폴더, 파일 이름 | 입력 파일 옆 |
| `--formats` | 저장 형식 | `srt,vtt,txt,json` |
| `--keep-audio` | 추출한 wav도 저장 | 저장 안 함 |

CPU만 있는 PC에서 `large-v3`는 1분 영상에 몇 분 걸릴 수 있어요. 급하면 `--model small`을 쓰세요.

## 링크가 막힐 때

다운로드에 실패하면 이렇게 안내하고 끝납니다(종료 코드 2).

```
! 다운로드 실패: ...
  네트워크가 막혀 있으면 영상을 직접 받아서 파일 경로로 실행해 주세요:
    python transcribe.py 받은영상.mp4
```

영상을 브라우저나 "자막받기"의 `full` 명령으로 받은 뒤 파일로 넣으면 됩니다.
`yt-dlp`/`ffmpeg`가 PATH에 없어도 "자막받기"가 설치한 `%USERPROFILE%\yt-sub` 안의 것을 찾아 씁니다.

## 종료 코드

`0` 성공 · `2` 입력 없음/다운로드 실패 · `3` 오디오 추출 실패(오디오 트랙 없음 등) · `4` WhisperX 미설치

## 테스트

```bash
python -m unittest discover -s tests
```

자막 형식(srt/vtt/txt), 긴 자막 나누기, 구간 시간 보정을 확인합니다(모델 없이 실행).
