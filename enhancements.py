"""Windows ses geliştirmeleri — Loudness Equalization (boost > %100)."""

from __future__ import annotations

import re
import subprocess
import winreg

LOUDNESS_KEY = "{fc52a749-4be9-4510-896e-966ba6525980},3"
ENHANCEMENT_TAB_KEY = "{d04e05a6-594b-4fb6-a80d-01af5eed7d1d},3"
ENHANCEMENT_TAB_VALUE = "{5860E1C5-F95C-4a7a-8EC8-8AEF24F379A1}"

# LEQ açık: son iki byte ff,ff — kapalı: 00,00
LOUDNESS_ON = bytes([0x0B, 0x00, 0x00, 0x00, 0x01, 0x00, 0x00, 0x00, 0xFF, 0xFF, 0x00, 0x00])
LOUDNESS_OFF = bytes([0x0B, 0x00, 0x00, 0x00, 0x01, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00])

RENDER_BASE = r"SOFTWARE\Microsoft\Windows\CurrentVersion\MMDevices\Audio\Render"


def device_id_to_registry_guid(device_id: str) -> str | None:
    """pycaw id → registry GUID ({xxxxxxxx-...})."""
    match = re.search(
        r"\{[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}\}$",
        device_id,
    )
    return match.group(0) if match else None


def _fx_properties_path(device_guid: str) -> str:
    return f"{RENDER_BASE}\\{device_guid}\\FxProperties"


def is_loudness_equalization_enabled(device_guid: str) -> bool:
    path = _fx_properties_path(device_guid)
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, path, 0, winreg.KEY_READ) as key:
            value, _ = winreg.QueryValueEx(key, LOUDNESS_KEY)
            if isinstance(value, bytes) and len(value) >= 10:
                return value[8] == 0xFF and value[9] == 0xFF
    except OSError:
        pass
    return False


def set_loudness_equalization(device_guid: str, enabled: bool) -> tuple[bool, str]:
    """
    Loudness Equalization aç/kapat.
    Döner: (başarılı_mı, mesaj)
    """
    path = _fx_properties_path(device_guid)
    data = LOUDNESS_ON if enabled else LOUDNESS_OFF

    try:
        with winreg.OpenKey(
            winreg.HKEY_LOCAL_MACHINE, path, 0, winreg.KEY_SET_VALUE
        ) as key:
            try:
                winreg.SetValueEx(key, ENHANCEMENT_TAB_KEY, 0, winreg.REG_SZ, ENHANCEMENT_TAB_VALUE)
            except OSError:
                pass
            winreg.SetValueEx(key, LOUDNESS_KEY, 0, winreg.REG_BINARY, data)
    except PermissionError:
        return False, (
            "Loudness Equalization için yönetici yetkisi gerekir. "
            "Uygulamayı yönetici olarak çalıştırın veya Ses → Geliştirmeler'den manuel açın."
        )
    except OSError as exc:
        return False, f"Ses geliştirmesi ayarlanamadı: {exc}"

    restarted = _restart_audio_service()
    if restarted:
        return True, "Loudness Equalization uygulandı (ses servisi yenilendi)."
    return True, (
        "Kayıt defteri güncellendi. Tam etki için ses servisini yeniden başlatın "
        "veya uygulamayı yönetici olarak çalıştırın."
    )


def _restart_audio_service() -> bool:
    try:
        subprocess.run(
            [
                "powershell",
                "-NoProfile",
                "-Command",
                "Restart-Service audiosrv -Force -ErrorAction Stop",
            ],
            capture_output=True,
            timeout=30,
            check=True,
        )
        return True
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired, OSError):
        return False
