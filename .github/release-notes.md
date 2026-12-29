## Install / Как установить

**English**

Choose one of the two files below, in Assets. It is the same program, and you do not need to install Python or FFmpeg.

- **`WhisperSRT.exe`**: a single file, nothing to unpack. It unpacks itself into a temporary folder on every start, so it starts more slowly.
- **`WhisperSRT-Windows.zip`**: a folder. Unpack it into any folder (do not run the `.exe` from inside the archive) and run **`WhisperSRT\WhisperSRT.exe`**. It starts faster.

On the first run the selected model is downloaded from Hugging Face and cached; after that the program works offline. Machine translation downloads the NLLB-200 model (about 620 MB) the first time it is used. Its weights are CC-BY-NC-4.0: non-commercial use only.

NVIDIA GPU: CUDA 12 (cuBLAS) and cuDNN 9 are needed and are not included. If they are missing, “Automatic” mode switches to CPU by itself.

**Русский**

Выберите один из двух файлов ниже, в разделе Assets. Программа одна и та же, Python и FFmpeg ставить не нужно.

- **`WhisperSRT.exe`**: один файл, распаковывать нечего. При каждом запуске он распаковывается во временную папку, поэтому стартует медленнее.
- **`WhisperSRT-Windows.zip`**: папка. Распакуйте её в любое место (не запускайте `.exe` прямо из архива) и запустите **`WhisperSRT\WhisperSRT.exe`**. Стартует быстрее.

При первом запуске выбранная модель скачивается с Hugging Face и сохраняется в кэш, дальше программа работает без интернета. Для машинного перевода при первом использовании скачивается модель NLLB-200 (около 620 МБ). Её веса распространяются под CC-BY-NC-4.0: только некоммерческое использование.

Видеокарта NVIDIA: нужны CUDA 12 (cuBLAS) и cuDNN 9, они в архив не входят. Если их нет, режим «Автоматически» сам переключится на CPU.

## What's changed / Что изменилось


**English**
- Added **tinyasr** (`dkaraush/tinyasr`, INT4 Zipformer, CPU-only) as a second speech recognition engine alongside `faster-whisper` (`--engine tinyasr` in CLI or the **Engine** selector in the GUI).
- Compact downloadable language packs (~30–38 MB each, e.g. `en-ru-uk.tzf.gz`), built-in Silero VAD, punctuation, word timestamps, and automatic language detection via `tinylid`.
- `tinyasr.dll` is compiled in GitHub Actions and bundled into both `WhisperSRT-Windows.zip` and `WhisperSRT.exe`.
- Note: `tinyasr` does not support Whisper's built-in English translation (`--task translate`); use NLLB-200 machine translation (`--translate-to`) instead.

**Русский**
- Добавлен **tinyasr** (`dkaraush/tinyasr`, INT4 Zipformer, только CPU) как второй движок распознавания речи рядом с `faster-whisper` (`--engine tinyasr` в консоли или переключатель **«Движок»** в окне).
- Компактные языковые пакеты (~30–38 МБ, например `en-ru-uk.tzf.gz`), встроенный Silero VAD, пунктуация, тайминги по словам и автоопределение языка через `tinylid`.
- `tinyasr.dll` собирается в GitHub Actions и входит в `WhisperSRT-Windows.zip` и `WhisperSRT.exe`.
- Примечание: `tinyasr` не поддерживает встроенный перевод речи средствами Whisper (`--task translate`); для перевода используйте машинный перевод NLLB-200 (`--translate-to`).
