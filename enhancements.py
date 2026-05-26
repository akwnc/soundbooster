"""Windows ses geliştirmeleri — Loudness EQ ve tam enhancement paketi."""

from __future__ import annotations

import os
import re
import subprocess
import tempfile
import winreg

LOUDNESS_KEY = "{fc52a749-4be9-4510-896e-966ba6525980},3"
RELEASE_TIME_KEY = "{9c00eeed-edce-4cd8-ae08-cb05e8ef57a0},3"
ENHANCEMENT_TAB_KEY = "{d04e05a6-594b-4fb6-a80d-01af5eed7d1d},3"
ENHANCEMENT_TAB_VALUE = "{5860E1C5-F95C-4a7a-8EC8-8AEF24F379A1}"

LOUDNESS_ON = bytes([0x0B, 0x00, 0x00, 0x00, 0x01, 0x00, 0x00, 0x00, 0xFF, 0xFF, 0x00, 0x00])
LOUDNESS_OFF = bytes([0x0B, 0x00, 0x00, 0x00, 0x01, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00])

RENDER_BASE = r"SOFTWARE\Microsoft\Windows\CurrentVersion\MMDevices\Audio\Render"
EAPO_CONFIG = r"C:\Program Files\EqualizerAPO\config\config.txt"


def device_id_to_registry_guid(device_id: str) -> str | None:
    match = re.search(
        r"\{[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}\}$",
        device_id,
    )
    return match.group(0) if match else None


def _fx_properties_path(device_guid: str) -> str:
    return f"{RENDER_BASE}\\{device_guid}\\FxProperties"


def boost_to_release_time(boost_percent: float) -> int:
    """Boost yükseldikçe daha hızlı LEQ ayarı (2–7)."""
    if boost_percent >= 400:
        return 2
    if boost_percent >= 250:
        return 3
    if boost_percent >= 150:
        return 4
    return 5


def boost_to_preamp_db(boost_percent: float) -> float:
    """%100 → 0 dB, %500 → +20 dB."""
    if boost_percent <= 100:
        return 0.0
    return min(20.0, (boost_percent - 100) / 400 * 20)


def is_equalizer_apo_installed() -> bool:
    return os.path.isfile(EAPO_CONFIG)


def set_equalizer_apo_preamp(boost_percent: float) -> tuple[bool, str]:
    """Equalizer APO kuruluysa Preamp satırını günceller."""
    if not is_equalizer_apo_installed():
        return False, ""

    db = boost_to_preamp_db(boost_percent)
    try:
        with open(EAPO_CONFIG, encoding="utf-8", errors="ignore") as f:
            lines = f.readlines()
    except OSError as exc:
        return False, f"Equalizer APO config okunamadı: {exc}"

    preamp_line = f"Preamp: {db:+.1f} dB\n"
    found = False
    new_lines: list[str] = []
    for line in lines:
        if line.strip().lower().startswith("preamp:"):
            if db > 0.01:
                new_lines.append(preamp_line)
            found = True
        else:
            new_lines.append(line)

    if not found and db > 0.01:
        new_lines.insert(0, preamp_line + "\n")

    try:
        with open(EAPO_CONFIG, "w", encoding="utf-8") as f:
            f.writelines(new_lines)
    except OSError as exc:
        return False, f"Equalizer APO yazılamadı (yönetici?): {exc}"

    return True, f"Equalizer APO Preamp {db:+.1f} dB uygulandı."


def _write_fx_registry(device_guid: str, enabled: bool, release_time: int) -> None:
    path = _fx_properties_path(device_guid)
    release_hex = release_time.to_bytes(1, "little")
    release_val = bytes([0x03, 0x00, 0x00, 0x00, 0x01, 0x00, 0x00, 0x00]) + release_hex + bytes(3)

    with winreg.CreateKey(winreg.HKEY_LOCAL_MACHINE, path) as key:
        winreg.SetValueEx(
            key, "{d04e05a6-594b-4fb6-a80d-01af5eed7d1d},1", 0, winreg.REG_SZ,
            "{62dc1a93-ae24-464c-a43e-452f824c4250}",
        )
        winreg.SetValueEx(
            key, "{d04e05a6-594b-4fb6-a80d-01af5eed7d1d},2", 0, winreg.REG_SZ,
            "{637c490d-eee3-4c0a-973f-371958802da2}",
        )
        winreg.SetValueEx(
            key, ENHANCEMENT_TAB_KEY, 0, winreg.REG_SZ, ENHANCEMENT_TAB_VALUE,
        )
        winreg.SetValueEx(
            key, "{d04e05a6-594b-4fb6-a80d-01af5eed7d1d},5", 0, winreg.REG_SZ,
            "{62dc1a93-ae24-464c-a43e-452f824c4250}",
        )
        winreg.SetValueEx(
            key, "{d04e05a6-594b-4fb6-a80d-01af5eed7d1d},6", 0, winreg.REG_SZ,
            "{637c490d-eee3-4c0a-973f-371958802da2}",
        )
        winreg.SetValueEx(
            key, LOUDNESS_KEY, 0, winreg.REG_BINARY,
            LOUDNESS_ON if enabled else LOUDNESS_OFF,
        )
        winreg.SetValueEx(key, RELEASE_TIME_KEY, 0, winreg.REG_BINARY, release_val)


def _generate_reg_file(device_guid: str, enabled: bool, release_time: int) -> str:
    release_hex = f"{release_time:02x}"
    loudness_hex = "ff,ff" if enabled else "00,00"
    fx_path = f"HKLM\\{RENDER_BASE}\\{device_guid}\\FxProperties"
    return (
        "Windows Registry Editor Version 5.00\n\n"
        f"[{fx_path}]\n"
        f'"{ENHANCEMENT_TAB_KEY}"="{ENHANCEMENT_TAB_VALUE}"\n'
        '"{d04e05a6-594b-4fb6-a80d-01af5eed7d1d},1"="{62dc1a93-ae24-464c-a43e-452f824c4250}"\n'
        '"{d04e05a6-594b-4fb6-a80d-01af5eed7d1d},2"="{637c490d-eee3-4c0a-973f-371958802da2}"\n'
        '"{d04e05a6-594b-4fb6-a80d-01af5eed7d1d},5"="{62dc1a93-ae24-464c-a43e-452f824c4250}"\n'
        '"{d04e05a6-594b-4fb6-a80d-01af5eed7d1d},6"="{637c490d-eee3-4c0a-973f-371958802da2}"\n'
        f'"{LOUDNESS_KEY}"=hex:0b,00,00,00,01,00,00,00,{loudness_hex},00,00\n'
        f'"{RELEASE_TIME_KEY}"=hex:03,00,00,00,01,00,00,00,{release_hex},00,00,00\n'
    )


def _import_reg_elevated(reg_content: str) -> tuple[bool, str]:
    """regedit /s ile yönetici olarak içe aktar."""
    fd, path = tempfile.mkstemp(suffix=".reg", prefix="soundbooster_")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(reg_content)
        ps = (
            f'$p = Start-Process regedit.exe -ArgumentList "/s","{path}" '
            '-Verb RunAs -PassThru -Wait; exit $p.ExitCode'
        )
        result = subprocess.run(
            ["powershell", "-NoProfile", "-Command", ps],
            capture_output=True,
            text=True,
            timeout=120,
        )
        if result.returncode != 0:
            return False, "Kayıt defteri içe aktarımı iptal edildi veya başarısız (yönetici gerekir)."
        return True, "Ses geliştirmeleri içe aktarıldı."
    finally:
        try:
            os.unlink(path)
        except OSError:
            pass


def _restart_audio_service() -> bool:
    try:
        subprocess.run(
            [
                "powershell", "-NoProfile", "-Command",
                "Restart-Service audiosrv -Force -ErrorAction Stop",
            ],
            capture_output=True,
            timeout=30,
            check=True,
        )
        return True
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired, OSError):
        return False


def set_loudness_equalization(
    device_guid: str, enabled: bool, boost_percent: float = 200.0
) -> tuple[bool, str]:
    release_time = boost_to_release_time(boost_percent)

    try:
        _write_fx_registry(device_guid, enabled, release_time)
        restarted = _restart_audio_service()
        if restarted:
            return True, "Loudness Equalization etkin (ses servisi yenilendi)."
        return True, "LEQ ayarlandı — tam etki için uygulamayı yönetici olarak çalıştırın."
    except PermissionError:
        pass
    except OSError:
        pass

    reg = _generate_reg_file(device_guid, enabled, release_time)
    ok, msg = _import_reg_elevated(reg)
    if not ok:
        return False, msg + " Uygulamayı sağ tık → Yönetici olarak çalıştır."

    if _restart_audio_service():
        return True, "Loudness Equalization etkinleştirildi."
    return True, "LEQ kaydedildi. Ses servisini yeniden başlatın veya yeniden başlatın."
