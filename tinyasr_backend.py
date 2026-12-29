# -*- coding: utf-8 -*-
"""Optional tinyasr backend (INT4 Zipformer via C API / ctypes, CPU-only)."""
from __future__ import annotations

import array
import ctypes
import ctypes.util
import gzip
import json
import logging
import os
import sys
import threading
import urllib.request
import wave
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

from hub import Cancelled
from i18n import t

LOG = logging.getLogger("whisper_universal")

TINYASR_MODEL_NAME = "tinyasr-int4"
TINYASR_BASE_URL = "https://raw.githubusercontent.com/dkaraush/tinyasr/main/models/"
VAD_FILE = "silero_vad.onnx.gz"
LID_FILE = "tinylid.bin.gz"
PARA_FILE = "tinypar.tpar.gz"

SENTENCE_END = (".", "!", "?", "…", "。", "！", "？")

# Language code -> model archive filename in dkaraush/tinyasr/models/
LANGUAGE_PACKS: dict[str, str] = {
    "am": "am.tzf.gz",
    "ar": "ar.tzf.gz",
    "az": "tr-az.tzf.gz",
    "ba": "tt-ba.tzf.gz",
    "be": "be.tzf.gz",
    "bg": "bg-sr-hr-bs-sl-mk.tzf.gz",
    "bn": "bn.tzf.gz",
    "bs": "bg-sr-hr-bs-sl-mk.tzf.gz",
    "cs": "pl-cs-sk.tzf.gz",
    "da": "nl-sv-no-da-is-af.tzf.gz",
    "de": "fr-de.tzf.gz",
    "el": "el.tzf.gz",
    "en": "en-ru-uk.tzf.gz",
    "es": "en-es-it-pt.tzf.gz",
    "et": "hu-fi-et.tzf.gz",
    "fa": "fa.tzf.gz",
    "fi": "hu-fi-et.tzf.gz",
    "fr": "fr-de.tzf.gz",
    "gu": "gu-bn-pa-si-or-as.tzf.gz",
    "he": "he.tzf.gz",
    "hi": "hi-mr-ur.tzf.gz",
    "hr": "bg-sr-hr-bs-sl-mk.tzf.gz",
    "hu": "hu-fi-et.tzf.gz",
    "hy": "ka-hy.tzf.gz",
    "id": "id-ms.tzf.gz",
    "is": "nl-sv-no-da-is-af.tzf.gz",
    "it": "en-es-it-pt.tzf.gz",
    "ja": "ja.tzf.gz",
    "ka": "ka-hy.tzf.gz",
    "kk": "kk-ky.tzf.gz",
    "km": "en-km.tzf.gz",
    "kn": "ta-te-kn-ml.tzf.gz",
    "ko": "ko.tzf.gz",
    "ku": "ku.tzf.gz",
    "ky": "kk-ky.tzf.gz",
    "lo": "th-lo.tzf.gz",
    "lt": "lt-lv.tzf.gz",
    "lv": "lt-lv.tzf.gz",
    "mk": "bg-sr-hr-bs-sl-mk.tzf.gz",
    "ml": "ta-te-kn-ml.tzf.gz",
    "mn": "mn.tzf.gz",
    "mr": "hi-mr-ur.tzf.gz",
    "ms": "id-ms.tzf.gz",
    "my": "my.tzf.gz",
    "nl": "nl-sv-no-da-is-af.tzf.gz",
    "no": "nl-sv-no-da-is-af.tzf.gz",
    "or": "gu-bn-pa-si-or-as.tzf.gz",
    "pa": "gu-bn-pa-si-or-as.tzf.gz",
    "pl": "pl-cs-sk.tzf.gz",
    "pt": "en-es-it-pt.tzf.gz",
    "ro": "ro-sq.tzf.gz",
    "ru": "en-ru-uk.tzf.gz",
    "si": "gu-bn-pa-si-or-as.tzf.gz",
    "sk": "pl-cs-sk.tzf.gz",
    "sl": "bg-sr-hr-bs-sl-mk.tzf.gz",
    "sq": "ro-sq.tzf.gz",
    "sr": "bg-sr-hr-bs-sl-mk.tzf.gz",
    "sv": "nl-sv-no-da-is-af.tzf.gz",
    "ta": "ta-te-kn-ml.tzf.gz",
    "te": "ta-te-kn-ml.tzf.gz",
    "tg": "tg.tzf.gz",
    "th": "th-lo.tzf.gz",
    "tk": "tk.tzf.gz",
    "tr": "tr-az.tzf.gz",
    "tt": "tt-ba.tzf.gz",
    "uk": "en-ru-uk.tzf.gz",
    "ur": "hi-mr-ur.tzf.gz",
    "uz": "uz.tzf.gz",
    "vi": "vi.tzf.gz",
    "yue": "yue.tzf.gz",
    "zh": "zh.tzf.gz",
}

DEFAULT_PACK = "en-ru-uk.tzf.gz"


class TinyASRUnavailableError(RuntimeError):
    """Raised when tinyasr.dll cannot be found or loaded."""


@dataclass
class WordTiming:
    word: str
    start: float
    end: float


@dataclass
class TinyASRSegment:
    start: float
    end: float
    text: str
    words: list[WordTiming] = field(default_factory=list)


def tinyasr_cache_dir(model_dir: Path | None = None) -> Path:
    base = Path(model_dir) if model_dir else Path.home() / ".cache" / "whispersrt"
    return base / "tinyasr"


def _unpacked_name(gz_name: str) -> str:
    return gz_name[:-3] if gz_name.endswith(".gz") else gz_name


def pack_for_language(language: str | None) -> str:
    if not language or language.strip().lower() == "auto":
        return DEFAULT_PACK
    code = language.strip().lower().split("-", 1)[0]
    if code not in LANGUAGE_PACKS:
        raise ValueError(t("err.tinyasr_unsupported_lang", lang=language))
    return LANGUAGE_PACKS[code]


def find_dll_path() -> Path | None:
    env_path = os.environ.get("TINYASR_DLL", "").strip()
    if env_path:
        candidate = Path(env_path)
        if candidate.is_file():
            return candidate

    candidates: list[Path] = []
    if getattr(sys, "frozen", False):
        meipass = Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent))
        candidates.extend([
            meipass / "tinyasr_bin" / "tinyasr.dll",
            meipass / "tinyasr.dll",
        ])
    here = Path(__file__).resolve().parent
    candidates.extend([
        here / "tinyasr_bin" / "tinyasr.dll",
        here / "tinyasr.dll",
    ])
    for candidate in candidates:
        if candidate.is_file():
            return candidate

    found = ctypes.util.find_library("tinyasr")
    return Path(found) if found else None


def is_dll_available() -> bool:
    return find_dll_path() is not None


def _download_and_unpack(
    gz_name: str,
    target_dir: Path,
    progress: Callable[[int, int], None] | None = None,
) -> Path:
    target_dir.mkdir(parents=True, exist_ok=True)
    final_path = target_dir / _unpacked_name(gz_name)
    if final_path.is_file() and final_path.stat().st_size > 0:
        if progress:
            progress(1, 1)
        return final_path

    url = TINYASR_BASE_URL + gz_name
    tmp_gz = target_dir / (gz_name + ".tmp")
    tmp_out = target_dir / (_unpacked_name(gz_name) + ".tmp")
    LOG.info(t("log.downloading", name=_unpacked_name(gz_name), repo=url))
    try:
        request = urllib.request.Request(url, headers={"User-Agent": "WhisperSRT"})
        with urllib.request.urlopen(request, timeout=60) as response:
            total = int(response.headers.get("Content-Length") or 0)
            done = 0
            with tmp_gz.open("wb") as handle:
                while True:
                    chunk = response.read(256 * 1024)
                    if not chunk:
                        break
                    handle.write(chunk)
                    done += len(chunk)
                    if progress:
                        progress(done, total)
        with gzip.open(tmp_gz, "rb") as src, tmp_out.open("wb") as dst:
            while True:
                chunk = src.read(512 * 1024)
                if not chunk:
                    break
                dst.write(chunk)
        tmp_out.replace(final_path)
    finally:
        tmp_gz.unlink(missing_ok=True)
        tmp_out.unlink(missing_ok=True)
    LOG.info(t("log.downloaded", name=_unpacked_name(gz_name)))
    return final_path


def find_cached_tinyasr(language: str | None = None, model_dir: Path | None = None) -> Path | None:
    cache = tinyasr_cache_dir(model_dir)
    pack = DEFAULT_PACK if (not language or language.strip().lower() == "auto") else LANGUAGE_PACKS.get(language.strip().lower().split("-", 1)[0])
    if not pack:
        return None
    required = [cache / _unpacked_name(VAD_FILE), cache / _unpacked_name(pack)]
    if not language or language.strip().lower() == "auto":
        required.append(cache / _unpacked_name(LID_FILE))
    return cache if all(p.is_file() and p.stat().st_size > 0 for p in required) else None


def download_tinyasr_models(
    language: str | None = None,
    model_dir: Path | None = None,
    progress: Callable[[int, int], None] | None = None,
) -> Path:
    cache = tinyasr_cache_dir(model_dir)
    _download_and_unpack(VAD_FILE, cache, progress)
    if not language or language.strip().lower() == "auto":
        _download_and_unpack(LID_FILE, cache, progress)
    pack = pack_for_language(language)
    _download_and_unpack(pack, cache, progress)
    return cache


def load_wav_float32_mono_16k(path: Path) -> array.array:
    """Reads a 16 kHz mono 16-bit PCM WAV into a float32 array in [-1, 1]."""
    with wave.open(str(path), "rb") as wav:
        if wav.getnchannels() != 1 or wav.getframerate() != 16000 or wav.getsampwidth() != 2:
            raise RuntimeError(
                f"Expected 16 kHz mono PCM16 WAV, got {wav.getnchannels()}ch {wav.getframerate()}Hz {wav.getsampwidth() * 8}bit"
            )
        raw = wav.readframes(wav.getnframes())
    pcm16 = array.array("h")
    pcm16.frombytes(raw)
    inv = 1.0 / 32768.0
    return array.array("f", (sample * inv for sample in pcm16))


def _load_library() -> ctypes.CDLL:
    dll_path = find_dll_path()
    if dll_path is None:
        raise TinyASRUnavailableError(t("err.tinyasr_dll_missing"))
    lib = ctypes.CDLL(str(dll_path))

    lib.tinyasr_version.restype = ctypes.c_uint32
    lib.tinyasr_version.argtypes = []

    lib.tinyasr_load_file.restype = ctypes.c_void_p
    lib.tinyasr_load_file.argtypes = [ctypes.c_char_p, ctypes.c_char_p, ctypes.c_char_p, ctypes.c_size_t]

    lib.tinyasr_set_threads.restype = None
    lib.tinyasr_set_threads.argtypes = [ctypes.c_void_p, ctypes.c_uint32]

    lib.tinyasr_free.restype = None
    lib.tinyasr_free.argtypes = [ctypes.c_void_p]

    lib.tinyasr_lang_count.restype = ctypes.c_uint32
    lib.tinyasr_lang_count.argtypes = [ctypes.c_void_p]

    lib.tinyasr_lang.restype = ctypes.c_char_p
    lib.tinyasr_lang.argtypes = [ctypes.c_void_p, ctypes.c_uint32]

    lib.tinyasr_file_new.restype = ctypes.c_void_p
    lib.tinyasr_file_new.argtypes = [
        ctypes.c_void_p, ctypes.c_char_p, ctypes.c_uint32, ctypes.c_char_p, ctypes.c_size_t,
    ]

    lib.tinyasr_file_push.restype = None
    lib.tinyasr_file_push.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_float), ctypes.c_size_t]

    lib.tinyasr_file_finish.restype = None
    lib.tinyasr_file_finish.argtypes = [ctypes.c_void_p]

    lib.tinyasr_file_next.restype = ctypes.c_char_p
    lib.tinyasr_file_next.argtypes = [ctypes.c_void_p]

    lib.tinyasr_file_progress.restype = ctypes.c_float
    lib.tinyasr_file_progress.argtypes = [ctypes.c_void_p]

    lib.tinyasr_file_position.restype = ctypes.c_float
    lib.tinyasr_file_position.argtypes = [ctypes.c_void_p]

    lib.tinyasr_file_free.restype = None
    lib.tinyasr_file_free.argtypes = [ctypes.c_void_p]

    lib.tinylid_load.restype = ctypes.c_void_p
    lib.tinylid_load.argtypes = [ctypes.c_void_p, ctypes.c_size_t]

    lib.tinylid_set_vad.restype = ctypes.c_int32
    lib.tinylid_set_vad.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t]

    lib.tinylid_detect.restype = ctypes.c_int32
    lib.tinylid_detect.argtypes = [
        ctypes.c_void_p, ctypes.POINTER(ctypes.c_float), ctypes.c_size_t,
        ctypes.c_char_p, ctypes.c_char_p, ctypes.c_size_t, ctypes.POINTER(ctypes.c_float),
    ]

    lib.tinylid_free.restype = None
    lib.tinylid_free.argtypes = [ctypes.c_void_p]

    return lib


def group_words_into_segments(
    words: list[WordTiming],
    max_pause: float = 0.75,
    max_chars: int = 120,
    max_duration: float = 10.0,
) -> list[TinyASRSegment]:
    """Groups word timings returned by tinyasr into readable subtitle segments."""
    segments: list[TinyASRSegment] = []
    current: list[WordTiming] = []
    current_len = 0

    def flush() -> None:
        nonlocal current, current_len
        if not current:
            return
        text = " ".join(w.word for w in current).strip()
        if text:
            segments.append(TinyASRSegment(
                start=current[0].start,
                end=max(current[-1].end, current[0].start),
                text=text,
                words=list(current),
            ))
        current = []
        current_len = 0

    for item in words:
        token = item.word.strip()
        if not token:
            continue
        if current:
            gap = item.start - current[-1].end
            span = item.end - current[0].start
            if gap >= max_pause or current_len + 1 + len(token) > max_chars or span > max_duration:
                flush()
        current.append(WordTiming(token, item.start, item.end))
        current_len += (1 if current_len else 0) + len(token)
        if token.endswith(SENTENCE_END) and current_len >= 24:
            flush()
    flush()
    return segments


class TinyASRModel:
    """Wrapper around libtinyasr/tinyasr.dll with a cached model handle per language pack."""

    def __init__(self, cache_dir: Path | None = None, cpu_threads: int | None = None) -> None:
        self.lib = _load_library()
        self.cache_dir = cache_dir
        self.cpu_threads = cpu_threads or min(8, os.cpu_count() or 4)
        self._handles: dict[str, int] = {}
        self._lid_handle: int | None = None

    def _get_vad_path(self) -> Path:
        return _download_and_unpack(VAD_FILE, tinyasr_cache_dir(self.cache_dir))

    def _get_lid_handle(self) -> int:
        if self._lid_handle:
            return self._lid_handle
        cache = tinyasr_cache_dir(self.cache_dir)
        lid_path = _download_and_unpack(LID_FILE, cache)
        vad_path = self._get_vad_path()
        lid_bytes = lid_path.read_bytes()
        vad_bytes = vad_path.read_bytes()
        handle = self.lib.tinylid_load(lid_bytes, len(lid_bytes))
        if not handle:
            raise RuntimeError("tinylid_load failed")
        self.lib.tinylid_set_vad(handle, vad_bytes, len(vad_bytes))
        self._lid_handle = handle
        return handle

    def _get_pack_handle(self, pack_file: str) -> int:
        if pack_file in self._handles:
            return self._handles[pack_file]
        cache = tinyasr_cache_dir(self.cache_dir)
        model_path = _download_and_unpack(pack_file, cache)
        vad_path = self._get_vad_path()
        err = ctypes.create_string_buffer(512)
        handle = self.lib.tinyasr_load_file(
            os.fsencode(str(model_path)),
            os.fsencode(str(vad_path)),
            err,
            len(err),
        )
        if not handle:
            reason = err.value.decode("utf-8", errors="replace")
            raise RuntimeError(f"tinyasr_load_file failed ({pack_file}): {reason}")
        self.lib.tinyasr_set_threads(handle, self.cpu_threads)
        self._handles[pack_file] = handle
        return handle

    def detect_language(self, samples: array.array, candidates: str | None = None) -> str:
        lid = self._get_lid_handle()
        window = min(len(samples), 60 * 16000)
        buf = (ctypes.c_float * window).from_buffer(samples)
        cand = candidates.encode("utf-8") if candidates else None
        out = ctypes.create_string_buffer(32)
        prob = ctypes.c_float(0.0)
        rc = self.lib.tinylid_detect(lid, buf, window, cand, out, len(out), ctypes.byref(prob))
        if rc != 1:
            return "en"
        detected = out.value.decode("utf-8", errors="replace").strip()
        return detected or "en"

    def transcribe(
        self,
        audio_path: Path,
        language: str | None = None,
        beam_size: int = 0,
        cancel_event: threading.Event | None = None,
        progress_callback: Callable[[float, float], None] | None = None,
    ) -> tuple[list[TinyASRSegment], float, str]:
        samples = load_wav_float32_mono_16k(audio_path)
        duration = len(samples) / 16000.0
        if not samples:
            return [], 0.0, (language or "en")

        if not language or language.strip().lower() == "auto":
            candidates = ",".join(sorted(LANGUAGE_PACKS))
            chosen_lang = self.detect_language(samples, candidates)
        else:
            chosen_lang = language.strip().lower()

        pack_file = pack_for_language(chosen_lang)
        model_handle = self._get_pack_handle(pack_file)

        err = ctypes.create_string_buffer(512)
        beam = max(0, int(beam_size))
        file_handle = self.lib.tinyasr_file_new(
            model_handle, chosen_lang.encode("utf-8"), beam, err, len(err)
        )
        if not file_handle:
            reason = err.value.decode("utf-8", errors="replace")
            raise RuntimeError(f"tinyasr_file_new failed ({chosen_lang}): {reason}")

        words: list[WordTiming] = []
        chunk_size = 16000 * 5  # 5 seconds per chunk
        try:
            total = len(samples)
            for offset in range(0, total, chunk_size):
                if cancel_event is not None and cancel_event.is_set():
                    raise Cancelled()
                length = min(chunk_size, total - offset)
                chunk = samples[offset:offset + length]
                buf = (ctypes.c_float * length).from_buffer(chunk)
                self.lib.tinyasr_file_push(file_handle, buf, length)
                while True:
                    raw = self.lib.tinyasr_file_next(file_handle)
                    if not raw:
                        break
                    for entry in json.loads(raw.decode("utf-8")):
                        words.append(WordTiming(
                            word=str(entry.get("text", "")),
                            start=float(entry.get("start", 0.0)),
                            end=float(entry.get("end", 0.0)),
                        ))
                if progress_callback is not None and duration > 0:
                    pos = float(self.lib.tinyasr_file_position(file_handle))
                    progress_callback(max(0.0, min(duration, pos)), duration)

            self.lib.tinyasr_file_finish(file_handle)
            while True:
                if cancel_event is not None and cancel_event.is_set():
                    raise Cancelled()
                raw = self.lib.tinyasr_file_next(file_handle)
                if not raw:
                    break
                for entry in json.loads(raw.decode("utf-8")):
                    words.append(WordTiming(
                        word=str(entry.get("text", "")),
                        start=float(entry.get("start", 0.0)),
                        end=float(entry.get("end", 0.0)),
                    ))
        finally:
            self.lib.tinyasr_file_free(file_handle)

        segments = group_words_into_segments(words)
        return segments, duration, chosen_lang

    def close(self) -> None:
        if self._lid_handle:
            self.lib.tinylid_free(self._lid_handle)
            self._lid_handle = None
        for handle in self._handles.values():
            self.lib.tinyasr_free(handle)
        self._handles.clear()
