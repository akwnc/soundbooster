"""Windows ses kontrolü — pycaw ile master volume, boost ve geliştirmeler."""

from __future__ import annotations

import threading
from dataclasses import dataclass
from typing import Callable

try:
    from pycaw.callbacks import AudioEndpointVolumeCallback
    from pycaw.pycaw import AudioUtilities
except ImportError as exc:
    raise ImportError(
        "pycaw kurulu değil. Çalıştırın: pip install pycaw comtypes"
    ) from exc

from enhancements import device_id_to_registry_guid, set_loudness_equalization


@dataclass
class AudioDevice:
    id: str
    name: str


class _VolumeCallback(AudioEndpointVolumeCallback):
    def __init__(self, on_change: Callable[[], None]) -> None:
        super().__init__()
        self._on_change = on_change

    def on_notify(
        self,
        new_volume: float,
        new_mute: int,
        event_context,
        channels: int,
        channel_volumes: list[float],
    ) -> None:
        try:
            self._on_change()
        except Exception:
            pass


class AudioController:
    MIN_VOLUME = 0
    MAX_VOLUME = 100
    MIN_BOOST = 100
    MAX_BOOST = 500
    LEQ_BOOST_THRESHOLD = 150  # Bu üstünde Loudness EQ dene

    def __init__(self) -> None:
        self._device = None
        self._volume_interface = None
        self._callback: _VolumeCallback | None = None
        self._callback_registered = False
        self._lock = threading.Lock()
        self._on_external_change: Callable[[], None] | None = None
        self._applying = False
        self._leq_enabled = False
        self._last_enhancement_message = ""
        self._refresh_endpoint()

    def _refresh_endpoint(self) -> None:
        with self._lock:
            self._unregister_callback()
            self._device = AudioUtilities.GetSpeakers()
            self._volume_interface = (
                self._device.EndpointVolume if self._device else None
            )

    def _unregister_callback(self) -> None:
        if (
            self._callback_registered
            and self._volume_interface
            and self._callback
        ):
            try:
                self._volume_interface.UnregisterControlChangeNotify(
                    self._callback
                )
            except Exception:
                pass
            self._callback_registered = False

    def set_external_change_handler(self, handler: Callable[[], None] | None) -> None:
        self._on_external_change = handler
        if handler:
            self._register_callback()
        else:
            self._unregister_callback()

    def _register_callback(self) -> None:
        if self._callback_registered or not self._volume_interface:
            return
        self._callback = _VolumeCallback(self._notify_external)
        try:
            self._volume_interface.RegisterControlChangeNotify(self._callback)
            self._callback_registered = True
        except Exception:
            self._callback_registered = False

    def _notify_external(self) -> None:
        if self._applying:
            return
        if self._on_external_change:
            self._on_external_change()

    @property
    def is_applying(self) -> bool:
        return self._applying

    @property
    def last_enhancement_message(self) -> str:
        return self._last_enhancement_message

    def get_device_id(self) -> str | None:
        if self._device:
            return self._device.id
        return None

    @staticmethod
    def list_output_devices() -> list[AudioDevice]:
        devices: list[AudioDevice] = []
        try:
            from pycaw.constants import EDataFlow

            all_devices = AudioUtilities.GetAllDevices(
                data_flow=EDataFlow.eRender.value
            )
        except Exception:
            return devices

        for dev in all_devices:
            if getattr(dev, "state", None) != 1:
                continue
            name = dev.FriendlyName or "Bilinmeyen cihaz"
            dev_id = getattr(dev, "id", None) or name
            devices.append(AudioDevice(id=str(dev_id), name=str(name)))
        return devices

    def get_default_device_name(self) -> str:
        try:
            device = AudioUtilities.GetSpeakers()
            return (device.FriendlyName if device else None) or "Varsayılan"
        except Exception:
            return "Varsayılan"

    def _get_volume_range_db(self) -> tuple[float, float, float]:
        iface = self._volume_interface
        if not iface:
            return -65.0, 0.0, 0.5
        try:
            return iface.GetVolumeRange()
        except Exception:
            return -65.0, 0.0, 0.5

    def get_volume_percent(self) -> float:
        """Sistemdeki anlık ses (dB aralığından hesaplanır)."""
        iface = self._volume_interface
        if not iface:
            return 0.0
        try:
            min_db, max_db, _ = self._get_volume_range_db()
            current_db = iface.GetMasterVolumeLevel()
            if max_db <= min_db:
                return round(iface.GetMasterVolumeLevelScalar() * 100, 1)
            ratio = (current_db - min_db) / (max_db - min_db)
            return round(max(0.0, min(1.0, ratio)) * 100, 1)
        except Exception:
            try:
                return round(iface.GetMasterVolumeLevelScalar() * 100, 1)
            except Exception:
                return 0.0

    def get_mute(self) -> bool:
        iface = self._volume_interface
        if not iface:
            return False
        try:
            return bool(iface.GetMute())
        except Exception:
            return False

    def set_mute(self, muted: bool) -> None:
        iface = self._volume_interface
        if not iface:
            return
        try:
            self._applying = True
            iface.SetMute(1 if muted else 0, None)
        except Exception:
            pass
        finally:
            self._applying = False

    @staticmethod
    def compute_effective_scalar(volume_percent: float, boost_percent: float) -> float:
        vol = max(0.0, min(100.0, volume_percent)) / 100.0
        boost = max(100.0, boost_percent) / 100.0
        return min(1.0, vol * boost)

    def _scalar_to_db(self, scalar: float) -> float:
        min_db, max_db, _ = self._get_volume_range_db()
        scalar = max(0.0, min(1.0, scalar))
        return min_db + scalar * (max_db - min_db)

    def _apply_master_db(self, volume_percent: float, boost_percent: float) -> float:
        scalar = self.compute_effective_scalar(volume_percent, boost_percent)
        iface = self._volume_interface
        if not iface:
            return scalar

        target_db = self._scalar_to_db(scalar)
        try:
            self._applying = True
            iface.SetMasterVolumeLevel(target_db, None)
        except Exception:
            try:
                iface.SetMasterVolumeLevelScalar(scalar, None)
            except Exception:
                pass
        finally:
            self._applying = False
        return scalar

    def _boost_audio_sessions(self, boost_percent: float) -> None:
        """Uygulama oturumlarının sesini de boost ile günceller."""
        if boost_percent <= 100:
            return
        multiplier = boost_percent / 100.0
        try:
            sessions = AudioUtilities.GetAllSessions()
        except Exception:
            return

        for session in sessions:
            if session.ProcessId == 0:
                continue
            try:
                vol_ctrl = session.SimpleAudioVolume
                current = vol_ctrl.GetMasterVolume()
                new_vol = min(1.0, current * multiplier)
                if new_vol > current + 0.01:
                    vol_ctrl.SetMasterVolume(new_vol, None)
            except Exception:
                continue

    def _apply_loudness_equalization(self, boost_percent: float) -> None:
        want_leq = boost_percent >= self.LEQ_BOOST_THRESHOLD
        if want_leq == self._leq_enabled:
            return

        device_id = self.get_device_id()
        if not device_id:
            return
        guid = device_id_to_registry_guid(device_id)
        if not guid:
            self._last_enhancement_message = "Cihaz GUID bulunamadı."
            return

        ok, msg = set_loudness_equalization(guid, want_leq)
        self._last_enhancement_message = msg
        if ok:
            self._leq_enabled = want_leq
            if want_leq:
                self._refresh_endpoint()

    def apply_volume_and_boost(
        self, volume_percent: float, boost_percent: float
    ) -> float:
        scalar = self._apply_master_db(volume_percent, boost_percent)
        self._boost_audio_sessions(boost_percent)
        self._apply_loudness_equalization(boost_percent)
        return scalar

    def set_boost_only(self, volume_percent: float, boost_percent: float) -> float:
        return self.apply_volume_and_boost(volume_percent, boost_percent)

    def get_effective_percent(self, volume_percent: float, boost_percent: float) -> float:
        return round(
            self.compute_effective_scalar(volume_percent, boost_percent) * 100, 1
        )
