# Sound Booster

Windows için modern bir masaüstü ses yükseltici uygulaması. Python ve CustomTkinter ile yazılmıştır.

## Özellikler

- **Ses seviyesi** — Sistem master sesini %0–%100 arasında ayarlar
- **Boost gücü** — %100–%500 arası güçlendirme (düşük ses + yüksek boost = daha yüksek etkin çıkış)
- **Hızlı ön ayarlar** — Normal, Sinema, Maksimum
- **Sessiz / yenile** — Anlık kontrol ve görev çubuğu ile senkronizasyon
- **Koyu modern arayüz** — CustomTkinter tabanlı

## Gereksinimler

- Windows 10/11
- Python 3.10+

## Kurulum

```bash
cd soundbooster
pip install -r requirements.txt
```

## Çalıştırma

```bash
py main.py
```

## EXE oluşturma

```bash
build.bat
```

veya:

```bash
py -m pip install pyinstaller
py -m PyInstaller soundbooster.spec --noconfirm --clean
```

**Klasör sürümü** (`build.bat` — önerilen, daha hızlı açılır):

```
dist\SoundBooster\SoundBooster.exe
```

`dist\SoundBooster` klasörünün tamamını kopyalayın.

**Tek dosya** (`build_onefile.bat`):

```
dist\SoundBooster.exe
```

Python kurulu olmadan çalışır (yalnızca Windows 10/11).

## Boost nasıl çalışır?

| Boost | Mod |
|-------|-----|
| %100  | Normal Windows ses kontrolü |
| %110+ | **Ultra Boost** — WASAPI loopback ile dijital güçlendirme (%500'e kadar) |
| %150+ | Ek olarak Loudness Equalization denenir |

**Hedef ses** = taban × boost / 100 (ör. taban %80 + boost %300 → **%240**)

1. Müzik veya video **çalarken** boost'u %110 üzerine çıkarın.
2. İlk kullanımda Windows yönetici izni isteyebilir (LEQ için).
3. Equalizer APO kuruluysa ek Preamp gain uygulanır.

## Proje yapısı

```
soundbooster/
├── main.py              # Giriş noktası
├── app.py               # Arayüz
├── audio_controller.py  # pycaw ses API
├── requirements.txt
└── README.md
```

## Lisans

MIT — Kişisel kullanım için özgürce kullanın.
