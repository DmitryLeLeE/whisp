# Changelog / История изменений

## 1.3.0

**English**
- Added **tinyasr** (`dkaraush/tinyasr`, INT4 Zipformer, CPU-only) as a second speech recognition engine alongside `faster-whisper`. Select it in the GUI ("Engine") or pass `--engine tinyasr` on the command line.
- Tiny model packs (~30–38 MB per language group, e.g. `en-ru-uk.tzf.gz`), built-in Silero VAD, punctuation, word timestamps, and automatic language detection via `tinylid`.
- `tinyasr.dll` is now compiled from Rust in GitHub Actions and bundled into both `WhisperSRT-Windows.zip` and `WhisperSRT.exe`.
- Note: `tinyasr` does not support Whisper's built-in `--task translate`; use NLLB-200 machine translation (`--translate-to`) instead.

**Русский**
- Добавлен **tinyasr** (`dkaraush/tinyasr`, INT4 Zipformer, только CPU) как второй движок распознавания речи рядом с `faster-whisper`. Выбирается в окне («Движок») или флагом `--engine tinyasr` в консоли.
- Компактные языковые пакеты (~30–38 МБ на группу языков, например `en-ru-uk.tzf.gz`), встроенный Silero VAD, пунктуация, тайминги по словам и автоопределение языка через `tinylid`.
- `tinyasr.dll` теперь собирается из Rust в GitHub Actions и включается в `WhisperSRT-Windows.zip` и `WhisperSRT.exe`.
- Примечание: `tinyasr` не поддерживает встроенный `--task translate` от Whisper; для перевода используйте машинный перевод NLLB-200 (`--translate-to`).

## 1.2.2

**English**
- Fixed: recognition failed on every file with the error "open() got an unexpected keyword argument 'metadata_errors'". The build picked up PyAV 19, which no longer accepts an argument that faster-whisper still passes. The program now works with both old and new PyAV, and the version is limited to `av<19` in `requirements.txt`.
- The self-test now decodes a real audio file through PyAV, so this kind of breakage is caught before a release.

**Русский**
- Исправлено: распознавание падало на любом файле с ошибкой «open() got an unexpected keyword argument 'metadata_errors'». В сборку попал PyAV 19, который больше не принимает аргумент, всё ещё передаваемый faster-whisper. Теперь программа работает и со старым, и с новым PyAV, а в `requirements.txt` версия ограничена `av<19`.
- Самопроверка теперь декодирует настоящий звуковой файл через PyAV, поэтому такие поломки ловятся до релиза.

## 1.2.1

**English**
- New download: `WhisperSRT.exe`, a single file with all libraries inside (nothing to unpack). It starts more slowly than the folder version because it unpacks itself into a temporary folder on every start. The `WhisperSRT-Windows.zip` folder is still available.
- The exe now shows its version, name and author in the file properties (Details tab). The program icon is embedded in the exe, and the build checks that it is there.
- `build.bat onefile` builds the single file yourself.

**Русский**
- Новая загрузка: `WhisperSRT.exe` — один файл со всеми библиотеками внутри (распаковывать не нужно). Он стартует медленнее папочной версии, потому что при каждом запуске распаковывается во временную папку. Папка `WhisperSRT-Windows.zip` по-прежнему доступна.
- В свойствах exe (вкладка «Подробно») теперь видны версия, название и автор. Иконка программы встроена в exe, а сборка проверяет, что она на месте.
- `build.bat onefile` собирает один файл самостоятельно.

## 1.2.0

**English**
- Machine translation of subtitles (NLLB-200 via CTranslate2) into 18 languages. Save the translation, the original, or bilingual subtitles. In the command line: `--translate-to` and `--variants`. The model weights are CC-BY-NC-4.0 (non-commercial use only).
- English and Russian interface, switchable on the fly; `--lang` for the command line (messages and `--help`). The README and the release notes are now in both languages.
- "Cancel now" button: interrupts the current file at once, no partial result is written.
- Sound, taskbar flash and Windows notification when the work is finished (can be turned off).
- Program icon.
- The build prints the size of its folders, and the self-test checks the translator stack, the icon and the translation tables.

**Русский**
- Машинный перевод субтитров (NLLB-200 через CTranslate2) на 18 языков. Можно сохранить перевод, оригинал или двуязычные субтитры. В консоли: `--translate-to` и `--variants`. Веса модели распространяются под CC-BY-NC-4.0 (только некоммерческое использование).
- Интерфейс на русском и английском, язык переключается на лету; `--lang` для консоли (сообщения и `--help`). README и описания релизов теперь на двух языках.
- Кнопка «Отменить сейчас»: текущий файл прерывается сразу, частичный результат не записывается.
- Сигнал, мигание кнопки на панели задач и уведомление Windows по окончании работы (можно отключить).
- Иконка программы.
- Сборка выводит размеры своих папок, а самопроверка проверяет переводчик, иконку и таблицы переводов.

## 1.1.0 (русский)

Интерфейс
- Список файлов с длительностью, выбранной аудиодорожкой и состоянием каждого файла. Файлы можно перетаскивать в окно.
- Выбор аудиодорожки из списка (язык, название, кодек) отдельно для каждого файла.
- Современное оформление, тёмная и светлая темы. По умолчанию тема берётся из настроек Windows.
- Два индикатора прогресса: по текущему файлу и по всей очереди, оценка оставшегося времени.
- Настройки запоминаются между запусками (`%APPDATA%\WhisperSRT\settings.json`).
- Кнопка «Открыть папку».

Функции
- Форматы вывода: SRT, VTT, TXT, JSON, ASS. Можно выбрать несколько сразу.
- Разбиение длинных реплик: максимум символов в строке, число строк и длительность реплики.
- Режим «Перевод на английский» в окне программы.
- Скачивание моделей с индикатором загрузки, отдельная кнопка «Скачать» и своя папка для моделей.
- В консольной утилите новые параметры `--formats`, `--max-line-chars`, `--max-lines`, `--max-duration`, `--model-dir`.

Сборка
- В собранном приложении есть режим `--selftest`, его запускает CI перед упаковкой архива.

## 1.0.0 (русский)

- Первый релиз: окно программы и консольная утилита, VAD-фильтр, выбор аудиодорожки, CUDA и CPU.
- Автоматический переход на CPU, если не хватает библиотек CUDA.
