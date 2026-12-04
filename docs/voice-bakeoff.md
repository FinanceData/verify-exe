# 데모 영상 내레이션 음성 선정 (2026-11-25)

처음 영상은 Windows 기본 TTS(SAPI Heami)로 만들었는데 "너무 기계음"이라는 피드백을 받았습니다.
그래서 Liner Gateway(`/v1/audio/speech`)에 있는 TTS 모델들을 같은 대본으로 비교했습니다. 사람이 다 들어 볼 수 없으니 평가는 두 가지로 자동화했습니다.

- **정확도** — ElevenLabs Scribe(`/v1/audio/transcriptions`)로 다시 받아써서 대본과 대조(한글 음절 일치율)
- **자연스러움** — `google/gemini-3.1-pro-preview` 에 음성을 직접 들려주고 "한국어 성우 오디션 심사위원" 기준으로
  사람 같음·원어민 억양·억양과 속도를 1~10점으로 채점. 순서를 섞어 3회 평균

## 1차·2차 (대본: 문제 정의 장면 3문장)

| 순위 | 모델 · 목소리 | 평균 | 사람 같음 | 억양(원어민) | 억양·속도 |
| --- | --- | --- | --- | --- | --- |
| 1 | qwen/qwen3-tts-1.7b · sohee | 7.6 | 6.7 | 9.3 | 6.7 |
| 2 | google/gemini-3.8-flash-tts · Charon | 7.2 | 7.0 | 8.3 | 6.3 |
| 3 | openai/gpt-audio · marin | 7.0 | 6.3 | 9.0 | 5.7 |
| 3 | elevenlabs/eleven-v3 · jessica | 7.0 | 6.3 | 8.3 | 6.3 |
| … | microsoft/mai-voice-2.1 · ko-KR 4종 | 4.9~6.7 | | | |

GPT-Audio(marin)는 첫 단어("저는")를 빼고 읽어서 대본 충실도에서 탈락했습니다.

## 3차 결승 (대본: 해결 방식 장면 5문장, 지시문 유무)

| 모델 · 목소리 | 평균 | 억양·속도 | 받아쓰기 일치 |
| --- | --- | --- | --- |
| **gemini-3.8-flash-tts · Charon + 지시문** | **7.3** | **7.0** | 1.00 |
| gemini-3.8-flash-tts · Charon | 5.6 | 4.7 | 1.00 |
| qwen3-tts · sohee | 5.1 | 4.0 | 1.00 |
| qwen3-tts · sohee + 지시문 | 3.9 | 2.7 | 1.00 |

지시문: "따뜻하고 자신감 있는 한국인 제품 발표자처럼, 핵심어는 살짝 힘주고, 문장 끝은 차분하게, 실제 사람처럼 자연스러운 호흡과 높낮이로 읽어 주세요."

## 적용한 것

- **선정: `google/gemini-3.8-flash-tts` · `Charon` + 지시문** ([demo/voice.py](../demo/voice.py) 기본값)
- **장면 단위 합성**: 문장마다 따로 만들지 않고 장면 문단 전체를 한 번에 읽혀 문장 사이 억양을 이었습니다.
  자막 경계는 소리의 쉼(ffmpeg `silencedetect`)을 음절 수 비례 위치에 맞춰 고르는 동적 계획법으로 찾습니다.
- **받아쓰기 검증**: 장면마다 Scribe 로 다시 받아써 대본과 어긋나면(일치율 0.88 미만) 다시 합성합니다. 최종 9개 장면 모두 0.86~1.00
  (0.86인 첫 장면은 "VERIFY.exe"를 영문으로 받아쓴 차이).
- **배경음**: Liner Gateway 의 `google/lyria-3-clip-preview` 로 만든 23초 클립을 크로스페이드로 이어 붙이고,
  말할 때 내려가도록(sidechain) 섞은 뒤 -16 LUFS 로 맞췄습니다. 배경음은 음성보다 약 11 dB 낮습니다.

다른 목소리로 바꾸려면: `VOICE_MODEL=... VOICE=... VOICE_STYLE=... uv run python demo/narration.py` 후 `uv run --group media python demo/render.py`.
