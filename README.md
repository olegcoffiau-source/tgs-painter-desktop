# TGS Painter — Desktop (Windows `.exe`)

A native Windows desktop port of the TGS Painter Telegram bot.
Same color / gradient / text-emoji logic, a modern Fluent-style Qt 6 interface,
no Tkinter, no Electron, no web view.

## Features

- **Solid-color recolor** of TGS sticker packs and premium emoji packs,
  reusing the exact `remap_color_to_target` HLS algorithm from the original bot.
- **Premium gradient paint** — 6 presets (Sunset, Ocean, Aurora, Berry, Gold, Neon)
  with full keyframe-based vector + color animation identical to the bot.
- **Text premium emoji** — generate premium emoji with your own text (up to 8 chars)
  via the same fontTools → SVG → Lottie pipeline as the bot.
- **Local mode** — recolor or text-render individual `.tgs` files on disk
  without touching Telegram.
- **Telegram upload** — create new sticker / emoji packs directly in Telegram
  via the user’s bot token.
- **First-launch wizard** that asks for bot token + Telegram user id, validates
  them through Telegram API, and stores them locally using AES-GCM
  encryption (fallback: XOR+SHA-256 HMAC if `cryptography` is unavailable).
- **Theming**: dark / light, custom accent color, toggleable animations,
  low-end-hardware mode.
- **Tech stack**: Python 3.11 + PySide6 (Qt 6) + `aiogram` + `fontTools` +
  `svgpathtools` + `cryptography`, packaged as a single Windows PE `.exe`
  via PyInstaller `--onefile`.

## Layout

```
app/
├── core/                    # pure-logic modules ported verbatim from the bot
│   ├── colors.py            # hex parsing, HLS color remap
│   ├── lottie_utils.py      # Lottie node classification helpers
│   ├── recolor.py           # solid-color Lottie tree recolor
│   ├── gradient.py          # gradient keyframes, vector keyframes
│   ├── text_emoji.py        # fontTools + svgpathtools → Lottie shapes
│   ├── tgs.py               # top-level recolor_tgs_bytes / replace_text_tgs_bytes
│   ├── pack.py              # naming / url helpers
│   └── constants.py         # PRESET_COLORS, GRADIENT_PRESETS, TEXT_PACKS, ...
├── telegram_service.py      # async aiogram wrapper
├── workers.py               # Qt workers that run async jobs off-UI thread
├── config.py                # AES-GCM encrypted local config (token + user id)
├── gui/
│   ├── theme.py             # dark/light palettes + QSS
│   ├── widgets.py           # Card, GradientPreview, SwatchButton, FadeStack
│   ├── onboarding.py        # first-run wizard (token + user id)
│   ├── main_window.py       # side-nav main window
│   └── pages/
│       ├── home.py
│       ├── palette.py
│       ├── gradient.py
│       ├── text.py
│       └── settings.py
├── main.py                  # entry point
└── __main__.py              # `python -m app` support
```

## Running from source

```
python -m pip install -r requirements.txt
python -m app
```

## Building a Windows `.exe` (Wine-based, from Linux)

See `build_exe.sh`. The script bootstraps a Windows Python 3.11 installation
inside a Wine prefix and produces `dist/TGSPainter.exe` as a single self-contained
binary.

```
./build_exe.sh
```

## First launch

A wizard asks for:

- **Bot Token** — from [@BotFather](https://t.me/BotFather)
- **Telegram user id** — e.g. from [@userinfobot](https://t.me/userinfobot)

Both can be changed any time in **Settings**. You can also skip onboarding
and use the app in **offline mode** (local `.tgs` recolor / text only).

## Note on fonts

For the text-emoji feature, place Montserrat (or compatible) `.ttf` files in
`fonts/` next to the executable. The app will search several standard paths
automatically (`C:\Windows\Fonts\arialbd.ttf`, DejaVu, Noto, Liberation as
fallbacks).
