"""Windows ses kontrolü — master volume, loopback ultra boost, LEQ."""

from __future__ import annotations

import threading
import time
from dataclasses import dataclass
from typing import Callable

try:
    from pycaw.callbacks import AudioEndpointVolumeCallback
    from pycaw.pycaw import AudioUtilities
except ImportError as exc:
    raise ImportError(
        "pycaw kurulu değil. Çalıştırın: pip install pycaw comtypes"
    ) from exc

from enhancements import (
    boost_to_preamp_db,
    device_id_to_registry_guid,
    is_equalizer_apo_installed,
    set_equalizer_apo_preamp,
    set_loudness_equalization,
)
from loopback_boost import LoopbackBoostEngine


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
    LEQ_BOOST_THRESHOLD = 150
    ULTRA_BOOST_THRESHOLD = 110  # %100 üzeri dijital güçlendirme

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
        self._ultra_boost_active = False
        self._saved_scalar_before_ultra: float | None = None
        self._loopback = LoopbackBoostEngine()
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

    @property
    def ultra_boost_active(self) -> bool:
        return self._ultra_boost_active

    def get_device_id(self) -> str | None:
        if self._device:
            return self._device.id
        return None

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
    def compute_effective_percent(volume_percent: float, boost_percent: float) -> float:
        """Hedef çıkış — boost > %100 iken %100'ü aşabilir."""
        vol = max(0.0, min(100.0, volume_percent)) / 100.0
        boost = max(100.0, boost_percent) / 100.0
        return round(min(500.0, vol * boost * 100.0), 1)

    @staticmethod
    def compute_loopback_gain(volume_percent: float, boost_percent: float) -> float:
        """
        %100 üzeri ek dijital kazanç (taban sesten bağımsız).
        %500 → ~2.5x (sürücü çökmesini önlemek için sınırlı).
        """
        if boost_percent <= 100:
            return 1.0
        extra = (boost_percent - 100.0) / 100.0
        return min(2.5, 1.0 + extra * 0.375)

    def _scalar_to_db(self, scalar: float) -> float:
        min_db, max_db, _ = self._get_volume_range_db()
        scalar = max(0.0, min(1.0, scalar))
        return min_db + scalar * (max_db - min_db)

    def _set_master_scalar(self, scalar: float) -> None:
        iface = self._volume_interface
        if not iface:
            return
        scalar = max(0.0, min(1.0, scalar))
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

    def _stop_ultra_boost(self, restore_volume: float | None = None) -> None:
        self._loopback.stop()
        self._ultra_boost_active = False
        if restore_volume is not None:
            self._set_master_scalar(restore_volume / 100.0)
        elif self._saved_scalar_before_ultra is not None:
            self._set_master_scalar(self._saved_scalar_before_ultra)
        self._saved_scalar_before_ultra = None

    def _start_ultra_boost(
        self, volume_percent: float, boost_percent: float
    ) -> None:
        gain = self.compute_loopback_gain(volume_percent, boost_percent)
        if gain <= 1.01:
            self._stop_ultra_boost(volume_percent)
            return

        device_name = self.get_default_device_name()
        iface = self._volume_interface

        if not self._ultra_boost_active and iface:
            try:
                self._saved_scalar_before_ultra = iface.GetMasterVolumeLevelScalar()
            except Exception:
                self._saved_scalar_before_ultra = volume_percent / 100.0

        # Taban sesi koru — loopback başarısız olsa bile ses kaybolmasın
        base_scalar = max(0.35, min(1.0, volume_percent / 100.0))
        self._set_master_scalar(base_scalar)

        if not self._loopback.is_running:
            self._loopback.start(device_name, gain)
            self._wait_loopback_ready()
        else:
            self._loopback.set_gain(gain)

        if not self._loopback.is_running:
            fallback = min(1.0, (volume_percent / 100.0) * (boost_percent / 100.0))
            self._set_master_scalar(fallback)
            self._ultra_boost_active = False
            err = self._loopback.last_error or "Loopback başlatılamadı"
            self._last_enhancement_message = (
                f"Ultra boost devre dışı ({err}). Sistem sesi %{int(fallback * 100)}."
            )
            return

        self._ultra_boost_active = True
        err = self._loopback.last_error
        if err:
            self._last_enhancement_message = f"Ultra boost uyarı: {err}"
        else:
            extra_pct = int(round((gain - 1.0) * 100))
            self._last_enhancement_message = (
                f"Ultra boost aktif — taban %{int(volume_percent)} + "
                f"ek ~%{extra_pct} dijital güçlendirme"
            )

    def _wait_loopback_ready(self, timeout: float = 0.6) -> None:
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if self._loopback.is_running:
                return
            if self._loopback.last_error:
                return
            time.sleep(0.05)

    def _apply_enhancements(self, boost_percent: float, keep_message: str = "") -> None:
        messages: list[str] = []
        if keep_message:
            messages.append(keep_message)

        if is_equalizer_apo_installed():
            _ok, msg = set_equalizer_apo_preamp(boost_percent)
            if msg:
                messages.append(msg)

        want_leq = boost_percent >= self.LEQ_BOOST_THRESHOLD
        if want_leq != self._leq_enabled:
            device_id = self.get_device_id()
            guid = device_id_to_registry_guid(device_id) if device_id else None
            if guid:
                ok, msg = set_loudness_equalization(guid, want_leq, boost_percent)
                if ok:
                    self._leq_enabled = want_leq
                if msg:
                    messages.append(msg)

        if messages:
            self._last_enhancement_message = " · ".join(messages)

    def apply_volume_and_boost(
        self, volume_percent: float, boost_percent: float
    ) -> float:
        self._last_enhancement_message = ""
        effective = self.compute_effective_percent(volume_percent, boost_percent)

        if boost_percent >= self.ULTRA_BOOST_THRESHOLD:
            self._start_ultra_boost(volume_percent, boost_percent)
            ultra_msg = self._last_enhancement_message
            self._apply_enhancements(boost_percent, keep_message=ultra_msg)
            return effective / 100.0

        self._stop_ultra_boost(volume_percent)
        scalar = min(1.0, self.compute_loopback_gain(volume_percent, 100.0))
        self._set_master_scalar(scalar)

        if boost_percent < self.LEQ_BOOST_THRESHOLD and self._leq_enabled:
            device_id = self.get_device_id()
            guid = device_id_to_registry_guid(device_id) if device_id else None
            if guid:
                set_loudness_equalization(guid, False, boost_percent)
                self._leq_enabled = False

        return scalar

    def set_boost_only(self, volume_percent: float, boost_percent: float) -> float:
        return self.apply_volume_and_boost(volume_percent, boost_percent)

    def get_effective_percent(self, volume_percent: float, boost_percent: float) -> float:
        return self.compute_effective_percent(volume_percent, boost_percent)

    def shutdown(self) -> None:
        self._stop_ultra_boost()
        self.set_external_change_handler(None)
