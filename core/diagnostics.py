"""Microphone helpers: list devices and measure whether the mic hears anything."""

from array import array

import speech_recognition as sr


class MicrophoneError(Exception):
    """Microphone problem. The message is safe to show to the user."""


def list_microphones():
    """Return a list of (index, name) for all input devices."""
    try:
        names = sr.Microphone.list_microphone_names()
    except (AttributeError, OSError):
        raise MicrophoneError(
            "PyAudio is not installed or no audio device was found. "
            "Run: pip install pyaudio"
        )
    return list(enumerate(names))


HEADSET_WORDS = ("headset", "hands-free", "handsfree", "bluetooth", "airpods", "buds", "neckband", "earphone")
SKIP_WORDS = ("sound mapper", "primary sound", "stereo mix", "what u hear", "loopback", "virtual")


def list_input_devices():
    """Real input devices only, as dicts with index, name and kind ('system' or 'headset').

    Windows lists every device once per audio driver (MME, DirectSound, WASAPI...)
    plus speakers and virtual devices. We keep one entry per real input, using
    the MME index and the full name from the other drivers (MME cuts names short).
    A new PyAudio instance is created each time, so a device connected after the
    app started shows up when this is called again.
    """
    try:
        import pyaudio
    except ImportError:
        raise MicrophoneError("PyAudio is not installed. Run: pip install pyaudio")

    pa = pyaudio.PyAudio()
    try:
        apis = {i: pa.get_host_api_info_by_index(i)["name"] for i in range(pa.get_host_api_count())}
        found = []
        for i in range(pa.get_device_count()):
            info = pa.get_device_info_by_index(i)
            if info.get("maxInputChannels", 0) > 0:
                found.append((i, info["name"], apis.get(info["hostApi"], "")))
    finally:
        pa.terminate()

    primary = [d for d in found if "MME" in d[2]] or [d for d in found if d[2] == (found[0][2] if found else "")]
    devices = []
    for index, name, api in primary:
        full = next((n for _, n, a in found if a != api and len(n) > len(name) and n.startswith(name)), name)
        lower = full.lower()
        if any(word in lower for word in SKIP_WORDS):
            continue
        kind = "headset" if any(word in lower for word in HEADSET_WORDS) else "system"
        devices.append({"index": index, "name": full, "kind": kind})
    if not devices:
        raise MicrophoneError("No microphone found. Connect a microphone or Bluetooth headset and press Refresh.")
    devices.sort(key=lambda d: d["kind"] != "system")  # built-in microphones first
    return devices


def test_microphone(device_index=None, seconds=3):
    """Record a few seconds and return (level_percent, message)."""
    try:
        with sr.Microphone(device_index=device_index) as source:
            audio = sr.Recognizer().record(source, duration=seconds)
    except (AttributeError, OSError) as exc:
        raise MicrophoneError(
            f"Could not open this microphone ({exc}). Pick another device, or "
            "allow microphone access in Windows Settings > Privacy & security > Microphone."
        )

    raw = audio.get_raw_data()
    samples = array("h")
    samples.frombytes(raw[: len(raw) // 2 * 2])
    peak = max((abs(s) for s in samples), default=0)
    level = round(peak / 32768 * 100, 1)

    if level < 1:
        message = (f"Microphone level {level}%: no sound at all. The mic may be muted, "
                   "blocked by Windows privacy settings, or the wrong device is selected.")
    elif level < 5:
        message = (f"Microphone level {level}%: very quiet. Speak closer, raise the "
                   "input volume in Windows sound settings, or pick another device.")
    else:
        message = f"Microphone level {level}%: working. Your voice is being captured."
    return level, message
