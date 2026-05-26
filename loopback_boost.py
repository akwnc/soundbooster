"""WASAPI loopback ile %100 üzeri dijital ses güçlendirme."""

from __future__ import annotations

import threading
import time

import numpy as np

try:
    import pyaudiowpatch as pyaudio
except ImportError as exc:
    raise ImportError(
        "PyAudioWPatch gerekli: pip install PyAudioWPatch numpy"
    ) from exc

MAX_GAIN = 2.5


class LoopbackBoostEngine:
    """Sistem sesini loopback ile yakalayıp gain uygulayarak çalar."""

    def __init__(self) -> None:
        self._thread: threading.Thread | None = None
        self._stop = threading.Event()
        self._gain = 1.0
        self._gain_lock = threading.Lock()
        self._running = False
        self._error: str | None = None
        self._pyaudio: pyaudio.PyAudio | None = None

    @property
    def is_running(self) -> bool:
        return self._running

    @property
    def last_error(self) -> str | None:
        return self._error

    def set_gain(self, gain: float) -> None:
        with self._gain_lock:
            self._gain = max(1.0, min(MAX_GAIN, gain))

    def get_gain(self) -> float:
        with self._gain_lock:
            return self._gain

    @staticmethod
    def _find_loopback_pair(p: pyaudio.PyAudio, device_name_hint: str) -> tuple[int, int, int]:
        """Çıkış cihazı ile eşleşen loopback çiftini bulur."""
        try:
            out = p.get_default_wasapi_device(d_out=True)
            lb = p.get_wasapi_loopback_analogue_by_dict(out)
            return (
                int(lb["index"]),
                int(out["index"]),
                int(lb["defaultSampleRate"]),
            )
        except Exception:
            pass

        try:
            lb = p.get_default_wasapi_loopback()
            out = p.get_default_wasapi_device(d_out=True)
            return (
                int(lb["index"]),
                int(out["index"]),
                int(lb["defaultSampleRate"]),
            )
        except Exception:
            pass

        hint = device_name_hint.lower()
        loopback_idx: int | None = None
        output_idx: int | None = None
        sample_rate = 48000

        for i in range(p.get_device_count()):
            info = p.get_device_info_by_index(i)
            name = info["name"].lower()
            if info.get("isLoopbackDevice") and hint in name:
                loopback_idx = i
                sample_rate = int(info["defaultSampleRate"])
            elif (
                info["maxOutputChannels"] > 0
                and "[loopback]" not in name
                and hint in name
            ):
                output_idx = i

        if loopback_idx is None:
            for i in range(p.get_device_count()):
                info = p.get_device_info_by_index(i)
                if info.get("isLoopbackDevice"):
                    loopback_idx = i
                    sample_rate = int(info["defaultSampleRate"])
                    break

        if output_idx is None:
            output_idx = int(p.get_default_output_device_info()["index"])

        if loopback_idx is None:
            raise RuntimeError(
                "Loopback cihazı bulunamadı. Varsayılan hoparlörü kontrol edin."
            )

        return loopback_idx, output_idx, sample_rate

    @staticmethod
    def _apply_gain(samples: np.ndarray, gain: float) -> np.ndarray:
        if samples.size == 0:
            return samples
        boosted = samples.astype(np.float32) * gain
        peak = float(np.max(np.abs(boosted)))
        if peak < 1.0:
            return samples
        if peak > 30000.0:
            boosted *= 30000.0 / peak
        return np.clip(boosted, -32767, 32767).astype(np.int16)

    def _run_loop(self, device_name: str) -> None:
        p = pyaudio.PyAudio()
        self._pyaudio = p
        stream_in = None
        stream_out = None

        try:
            lb_idx, out_idx, rate = self._find_loopback_pair(p, device_name)
            lb_info = p.get_device_info_by_index(lb_idx)
            channels = max(1, min(2, int(lb_info["maxInputChannels"]) or 2))

            stream_in = p.open(
                format=pyaudio.paInt16,
                channels=channels,
                rate=rate,
                input=True,
                input_device_index=lb_idx,
                frames_per_buffer=2048,
            )
            stream_out = p.open(
                format=pyaudio.paInt16,
                channels=channels,
                rate=rate,
                output=True,
                output_device_index=out_idx,
                frames_per_buffer=2048,
            )

            self._running = True
            self._error = None

            while not self._stop.is_set():
                try:
                    raw = stream_in.read(2048, exception_on_overflow=False)
                except OSError:
                    time.sleep(0.01)
                    continue

                samples = np.frombuffer(raw, dtype=np.int16)
                if samples.size == 0:
                    continue

                gain = self.get_gain()
                if gain <= 1.001:
                    out = samples
                else:
                    out = self._apply_gain(samples, gain)

                try:
                    stream_out.write(out.tobytes())
                except OSError:
                    break

        except Exception as exc:
            self._error = str(exc)
        finally:
            self._running = False
            for stream in (stream_in, stream_out):
                if stream:
                    try:
                        stream.stop_stream()
                        stream.close()
                    except Exception:
                        pass
            try:
                p.terminate()
            except Exception:
                pass
            self._pyaudio = None

    def start(self, device_name: str, gain: float) -> bool:
        self.stop()
        self.set_gain(gain)
        self._stop.clear()
        self._error = None
        self._thread = threading.Thread(
            target=self._run_loop,
            args=(device_name,),
            daemon=True,
            name="LoopbackBoost",
        )
        self._thread.start()
        return True

    def stop(self) -> None:
        self._stop.set()
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=2.0)
        self._thread = None
        self._running = False
