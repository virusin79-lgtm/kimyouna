# ElevenLabs 한국어 내레이션

대본 텍스트(.txt, UTF-8)를 ElevenLabs 목소리로 읽어 mp3 로 저장합니다.

## 실행

```
python tools/narration/eleven_tts.py 대본.txt -o 내레이션.mp3
python tools/narration/eleven_tts.py --text "이거 진짜 연예인들이 쓰는 거래요" -o sample.mp3
python tools/narration/eleven_tts.py --list-voices      # 목소리 ID 찾기
python tools/narration/eleven_tts.py 대본.txt --dry-run  # API 호출 없이 나뉜 조각 확인
```

Windows 에서는 대본 .txt 파일을 `내레이션만들기.bat` 위로 끌어다 놓으면 같은 폴더에 mp3 가 생깁니다.

## API 키 (코드·채팅에 절대 적지 않기)

- **Claude 클라우드 환경**: 환경 설정의 Network secrets 에 호스트 `api.elevenlabs.io`, 헤더 `xi-api-key` 로 키를 저장하면 요청에 자동으로 붙습니다. 키 없이 그대로 실행하면 됩니다.
- **내 PC**: 환경 변수 `ELEVENLABS_API_KEY` 에 키를 넣어 둡니다. (명령 프롬프트: `setx ELEVENLABS_API_KEY 키값` 후 창을 새로 열기)

## 옵션

| 옵션 | 기본값 | 설명 |
|---|---|---|
| `--voice` | `ELEVENLABS_VOICE_ID` 또는 Jessica(채널 기본) | 목소리 ID |
| `--model` | `eleven_v3` (무료 요금제에서도 가장 자연스러움) | `eleven_multilingual_v2` 도 가능. `eleven_v3`, `eleven_v4` 는 한국어 `language_code=ko` 를 함께 보냄 |
| `--speed` | 1.35 (채널 기본) | 최종 속도 0.7~2.0. ElevenLabs는 1.2배까지라 넘는 부분은 ffmpeg로 빠르게 함 |
| `--max-pause` | 0.12 | 문장 사이 쉼 최대 초. 0이면 줄이지 않음 (ffmpeg 필요) |
| `--stability` / `--similarity` / `--style` | 0.5 / 0.75 / 0 | 목소리 설정 |
| `--format` | `mp3_44100_128` | 출력 형식 |

긴 대본은 2,000자 이하로 문장 단위로 나눠 만든 뒤 앞뒤 문맥을 넘겨 자연스럽게 이어 붙입니다(ffmpeg 가 있으면 ffmpeg 사용).
