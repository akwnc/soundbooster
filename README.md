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
python main.py
```

## Boost nasıl çalışır?

1. **Taban ses** — Hedef sesin tabanı (Windows %0–100)
2. **Boost gücü** — Çarpan: `etkin = taban × boost / 100` (max %100)

| Taban | Boost | Sistem sesi |
|-------|-------|-------------|
| %40   | %250  | %100        |
| %30   | %250  | %75         |
| %100  | %500  | %100 (değişmez) |

**Zaten %100'deyseniz:** Taban sesi %30–50'ye indirin, boost'u %200+ yapın.

**%150+ boost:** Loudness Equalization otomatik denenir (yönetici önerilir).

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
