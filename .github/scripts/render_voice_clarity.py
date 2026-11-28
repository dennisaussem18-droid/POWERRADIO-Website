"""Render a newly spoken, slower sample from Rue Morgue for listening review."""
import ctypes
import ctypes.util
import errno
import hashlib
import io
import json
import os
from pathlib import Path
import re
import socket
import subprocess
import wave

ROOT = Path(__file__).resolve().parents[2]
WORK = ROOT / ".tmp" / "voice-clarity"
OUT = ROOT / "radio" / "hoerproben"
WORK.mkdir(parents=True, exist_ok=True)
OUT.mkdir(parents=True, exist_ok=True)
MODEL = WORK / "de_DE-thorsten-high.onnx"
CONFIG = Path(str(MODEL) + ".json")
EXPECTED = {
    MODEL: "256505fe58fb8b9d6ed78b83f6b8a9d2",
    CONFIG: "e81686e00a9d825e2488ead660bec6fd",
}
for path, digest in EXPECTED.items():
    if hashlib.md5(path.read_bytes()).hexdigest() != digest:
        raise RuntimeError(f"Unexpected voice download: {path.name}")

# Inference is offline, including native libraries, before ONNX is imported.
os.environ["HF_HUB_DISABLE_TELEMETRY"] = "1"
os.environ["DO_NOT_TRACK"] = "1"
os.environ["OMP_NUM_THREADS"] = "2"
lib_path = ctypes.util.find_library("seccomp")
if not lib_path:
    raise RuntimeError("libseccomp is required for offline inference")
lib = ctypes.CDLL(lib_path, use_errno=True)
lib.seccomp_init.argtypes = [ctypes.c_uint32]
lib.seccomp_init.restype = ctypes.c_void_p
lib.seccomp_syscall_resolve_name.argtypes = [ctypes.c_char_p]
lib.seccomp_syscall_resolve_name.restype = ctypes.c_int
lib.seccomp_rule_add.argtypes = [
    ctypes.c_void_p, ctypes.c_uint32, ctypes.c_int, ctypes.c_uint
]
lib.seccomp_rule_add.restype = ctypes.c_int
lib.seccomp_load.argtypes = [ctypes.c_void_p]
lib.seccomp_load.restype = ctypes.c_int
lib.seccomp_release.argtypes = [ctypes.c_void_p]
ctx = lib.seccomp_init(0x7FFF0000)
if not ctx:
    raise RuntimeError("Could not create inference network filter")
try:
    for syscall in (b"socket", b"connect", b"sendto", b"sendmsg", b"sendmmsg"):
        number = lib.seccomp_syscall_resolve_name(syscall)
        if number >= 0:
            result = lib.seccomp_rule_add(ctx, 0x00050000 | errno.EPERM, number, 0)
            if result < 0:
                raise RuntimeError("Could not configure inference network filter")
    if lib.seccomp_load(ctx) < 0:
        raise RuntimeError("Could not enable inference network filter")
finally:
    lib.seccomp_release(ctx)
try:
    socket.socket(socket.AF_INET, socket.SOCK_STREAM)
except PermissionError:
    pass
else:
    raise RuntimeError("Inference network filter did not block sockets")

import onnxruntime
from piper import PiperVoice, SynthesisConfig

onnxruntime.disable_telemetry_events()
voice = PiperVoice.load(MODEL)
options = onnxruntime.SessionOptions()
options.intra_op_num_threads = 2
options.inter_op_num_threads = 1
options.add_session_config_entry("session.intra_op.allow_spinning", "0")
options.add_session_config_entry("session.inter_op.allow_spinning", "0")
voice.session = onnxruntime.InferenceSession(
    str(MODEL), sess_options=options, providers=["CPUExecutionProvider"]
)
settings = dict(length_scale=1.30, noise_scale=0.35, noise_w_scale=0.40)
synthesis = SynthesisConfig(**settings)
passage = (
    "Die eigentümlichen geistigen Eigenschaften, die man analytische zu nennen pflegt, "
    "sind ihrer Natur nach der Analyse schwer zugänglich. "
    "Wir würdigen sie nur nach ihren Wirkungen. "
    "Was wir unter anderen Dingen von ihnen wissen, das ist, "
    "dass sie demjenigen, der sie in ungewöhnlich hohem Grade besitzt, "
    "eine Quelle höchster Genüsse sind. "
    "Wie der starke Mann sich seiner körperlichen Kraft freut und besonderes Vergnügen "
    "an allen Übungen findet, die seine Muskeln in Tätigkeit setzen, "
    "so erfreut sich der Analytiker jener geistigen Fähigkeit, "
    "die das Verworrene zu lösen vermag; "
    "auch die trivialsten Beschäftigungen haben Reiz für ihn, "
    "sobald sie ihm nur Gelegenheit geben, sein Talent zu entfalten."
)
units = [
    ("Die eigentümlichen geistigen Eigenschaften, die man analytische zu nennen pflegt, "
     "sind ihrer Natur nach der Analyse schwer zugänglich.", 450),
    ("Wir würdigen sie nur nach ihren Wirkungen.", 450),
    ("Was wir unter anderen Dingen von ihnen wissen, das ist,", 180),
    ("dass sie demjenigen, der sie in ungewöhnlich hohem Grade besitzt, "
     "eine Quelle höchster Genüsse sind.", 650),
    ("Wie der starke Mann sich seiner körperlichen Kraft freut und besonderes Vergnügen "
     "an allen Übungen findet, die seine Muskeln in Tätigkeit setzen,", 180),
    ("so erfreut sich der Analytiker jener geistigen Fähigkeit, "
     "die das Verworrene zu lösen vermag;", 300),
    ("auch die trivialsten Beschäftigungen haben Reiz für ihn, "
     "sobald sie ihm nur Gelegenheit geben, sein Talent zu entfalten.", 600),
]
assert " ".join(text for text, _ in units) == passage, "Sample text must be complete"
pcm_parts = []
rate = None
unit_info = []
for index, (text, pause_ms) in enumerate(units):
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as writer:
        voice.synthesize_wav(text, writer, syn_config=synthesis)
    buffer.seek(0)
    with wave.open(buffer, "rb") as reader:
        current_rate = reader.getframerate()
        assert reader.getnchannels() == 1 and reader.getsampwidth() == 2
        rate = rate or current_rate
        assert rate == current_rate
        frames = reader.readframes(reader.getnframes())
        speech_seconds = reader.getnframes() / rate
    if speech_seconds < 1:
        raise RuntimeError(f"Empty or implausibly short unit {index + 1}")
    pcm_parts.append(frames)
    pcm_parts.append(bytes(round(rate * pause_ms / 1000) * 2))
    unit_info.append({
        "text": text, "seconds": round(speech_seconds, 3), "pause_ms": pause_ms
    })
    print(f"Spoken unit {index + 1}/{len(units)}: {speech_seconds:.1f}s", flush=True)
wav = WORK / "maennerstimme-deutlicher.wav"
with wave.open(str(wav), "wb") as writer:
    writer.setnchannels(1)
    writer.setsampwidth(2)
    writer.setframerate(rate)
    writer.writeframes(bytes(round(rate * .2) * 2) + b"".join(pcm_parts))
mp3 = OUT / "POWER_RADIO_Maennerstimme_Deutlicher.mp3"
subprocess.run([
    "ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-y",
    "-i", str(wav), "-af", "loudnorm=I=-18:TP=-2:LRA=8",
    "-ar", "44100", "-ac", "1", "-codec:a", "libmp3lame", "-b:a", "128k",
    "-metadata", "title=Rue Morgue - Maennerstimme langsamer",
    "-metadata", "artist=POWER RADIO", str(mp3),
], check=True)
probe = json.loads(subprocess.check_output([
    "ffprobe", "-v", "error", "-show_format", "-show_streams",
    "-of", "json", str(mp3)
], text=True))
duration = float(probe["format"]["duration"])
word_count = len(re.findall(r"\b[\w]+(?:-[\w]+)*\b", passage))
wpm = word_count / duration * 60
if not (35 <= duration <= 120 and 90 <= wpm <= 170):
    raise RuntimeError(f"Sample timing needs review: {duration:.1f}s, {wpm:.1f} words/min")
subprocess.run([
    "ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error",
    "-xerror", "-i", str(mp3), "-f", "null", "-"
], check=True)
metadata = {
    "purpose": "Hoerprobe zur Beurteilung der Maennerstimme; keine neue Vollfassung",
    "voice": "de_DE-thorsten-high",
    "engine": "piper-tts==1.8.0",
    "synthesis": settings,
    "relative_speech_speed_vs_length_scale_1": 1 / settings["length_scale"],
    "duration_seconds": round(duration, 3),
    "word_count": word_count,
    "words_per_minute_including_pauses": round(wpm, 1),
    "text": passage,
    "orthography_normalized": {"daß": "dass"},
    "units": unit_info,
    "sha256": hashlib.sha256(mp3.read_bytes()).hexdigest(),
    "human_listening_review": "Offen",
    "automatic_checks": ["text coverage", "duration", "full MP3 decode"],
    "source": "Edgar Allan Poe: Der Doppelmord in der Rue Morgue. Uebersetzung: Gisela Etzel.",
    "voice_source": "https://huggingface.co/rhasspy/piper-voices/tree/main/de/de_DE/thorsten/high",
}
(OUT / "Maennerstimme_Deutlicher_Einstellungen.json").write_text(
    json.dumps(metadata, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
)
print(json.dumps({
    "file": str(mp3.relative_to(ROOT)),
    "duration_seconds": round(duration, 2),
    "words_per_minute": round(wpm, 1),
    "bytes": mp3.stat().st_size,
}, ensure_ascii=False), flush=True)
