# dev-lab-benchmarks

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

**Zero-dependency, reproducible Python 3 engineering benchmarks** distilled from real production bugs across vocal audio DSP, resume PDF parsing, and macOS/iOS local-network discovery.

Every script in this repository runs with standard Python 3 (zero `pip install` bloat) and reproduces real failure modes we hit while building native macOS/iOS utilities and web developer tools.

> **Companion Tools Built From These Labs (Free Tiers Available, Zero Tracking):**
> - **Audio & macOS/iOS Native Utilities** — [ShelfGlow (3D Bookshelf & Reading Tracker)](https://mac.iktu.cn/shelfglow/) · [PitchArc (Vocal Pitch & Ear Coach)](https://mac.iktu.cn/pitcharc/) · [Census (LAN Device Scanner)](https://mac.iktu.cn/census/) · [Plugged (Android-to-Mac Transfer)](https://mac.iktu.cn/plugged/) · [StillRoom (Procedural Ambient Audio)](https://mac.iktu.cn/stillroom/) · [Full Mac/iOS Catalog →](https://mac.iktu.cn/)
> - **Resume ATS & Formatting** — [PrismResume Free Rule Checker (EN)](https://prismresume.com/check) · [棱镜简历免登录体检与单栏排版 (CN)](https://prismresume.cn/paste) · [19 Free MIT Word Templates](https://github.com/poetsc/ats-resume-templates)
> - **Mermaid & Diagram Export** — [Diagramate 图搭子](https://diagramate.com/) · [Academic Mermaid Templates](https://github.com/poetsc/academic-mermaid-templates)

---

## Included Benchmarks

| Lab | Script | Dependencies | What It Reproduces & Measures |
|---|---|---|---|
| **1. Vocal Pitch DSP (YIN vs FFT)** | [`audio-yin-dsp/yin_vocal_bench.py`](audio-yin-dsp/yin_vocal_bench.py) | Python 3 stdlib only | 2048-pt FFT octave-locking (`+1127¢`), 25 Hz desk rumble collapsing unfiltered YIN (`+1358¢` → `+5.8¢` via 48–2600 Hz Butterworth bandpass), CMNDF vs raw `d(tau)` interpolation bias, and bracketed octave-glitch cleaning that preserves sustained high-octave leaps (`0.0¢` error) |
| **2. Resume PDF ATS Parser Auditor** | [`resume-ats-pdf/ats_audit.py`](resume-ats-pdf/ats_audit.py) | Python 3 stdlib + Poppler `pdftotext` | Zero-text-layer raster/outlined PDFs, `U+FFFD` replacement characters & PUA icon-font glyph leaks, keyword loss, and two-column reading-order / horizontal-gutter collisions |
| **3. LAN Active ARP + SSDP Probe** | [`lan-arp-ssdp/lan_probe.py`](lan-arp-ssdp/lan_probe.py) | Python 3 stdlib + macOS/Linux `arp` | Why passive `arp -a` misses sleeping Wi-Fi phones, active mDNS/lockdownd wake + SSDP multicast probing, and IEEE Locally Administered Address (LAA) randomized MAC flagging |
| **4. ImageIO + SceneKit Cover Memory** | [`imageio-thumbnail-memory/cover_memory_bench.swift`](imageio-thumbnail-memory/cover_memory_bench.swift) | macOS Swift (ImageIO + SceneKit) | 28 × `1800×1200` JPEGs (`1.23 MiB` on disk → `230.71 MiB` naive decode vs `10.50 MiB` / `-95.45%` via `CGImageSourceCreateThumbnailAtIndex` 384px in `54.5 ms`), `NSCache` eviction trap when `SCNMaterial` retains full-res textures, row-padding cost & EXIF rotation |
| **5. Resume-to-JD BM25 & Evidence Density** | [`jd-keyword-bm25/resume_jd_bench.py`](jd-keyword-bm25/resume_jd_bench.py) | Python 3 stdlib only | Reproduces why AI-stuffed skill dumps score highest on naive full-doc BM25 (`15.33`) yet collapse to last place (`6.10`) on experience-only BM25 with `25.5%` fluff and `0/4` anchored bullets—vs `12.28` Exp-Only BM25 & `4/4` anchored metrics for context-anchored engineering resumes |

---

## Quick Start

### 1. Vocal Pitch DSP Benchmark (`audio-yin-dsp`)

```bash
python3 audio-yin-dsp/yin_vocal_bench.py
```

Verified output (`48 kHz`, `2048 samples`, Python 3.12):

```text
Case                                         |        DFT2048 |      YIN(noBP) |      YIN(CMNDF) |      YIN(raw d)
----------------------------------------------------------------------------------------------------------------
C1: Baritone A2 110.0Hz (2.4x 2nd harm)      |  210.9(+1127c) |  110.0(   +0c) | 110.01(  +0.1c) | 110.01(  +0.1c)
C2: Tenor C3 130.8Hz + 25Hz desk rumble      |  257.8(+1175c) |  286.6(+1358c) | 131.45(  +8.4c) | 131.25(  +5.8c)
C3: Tenor C3 130.8Hz + 50Hz mains hum        |  257.8(+1175c) |  131.6(  +10c) | 131.65( +11.1c) | 131.49(  +9.0c)
C4: Soprano A4 440Hz + 30Hz pop + 7.2k hiss  |  445.3(  +21c) |  449.6(  +37c) | 441.94(  +7.6c) | 441.62(  +6.4c)

Case 5 (50fps: 1-frame A4 glitch @20 + 1.2s sustained A4 leap @60..119):
  Naive folder    -> @20: MIDI 57.0 (fixed), @80: MIDI 57.0 (CRUSHED -1200c)
  Bracketed 1.0.2 -> @20: MIDI 57.0 (fixed), @80: MIDI 69.0 (PRESERVED 0.0c)
```

### 2. Resume PDF ATS Auditor (`resume-ats-pdf`)

Requires Poppler (`brew install poppler` on macOS, `apt install poppler-utils` on Ubuntu/Debian):

```bash
python3 resume-ats-pdf/ats_audit.py my_resume.pdf \
  --keywords Python,PostgreSQL,Redis,Kubernetes,gRPC \
  --anchors EXPERIENCE:SKILLS
```

### 3. LAN Active ARP + SSDP Discovery (`lan-arp-ssdp`)

```bash
# Auto-detect local /24 subnet or pass --subnet explicitly
python3 lan-arp-ssdp/lan_probe.py --subnet 192.168.1
```

### 4. ImageIO + SceneKit Cover Texture Memory (`imageio-thumbnail-memory`)

```bash
swift imageio-thumbnail-memory/cover_memory_bench.swift
```

Verified output (`28 × 1800×1200` JPEGs, `1.23 MiB` on disk, macOS Swift):

```text
Stage / Strategy                               |  Bitmap RAM |  vs Naive |  Decode ms
----------------------------------------------------------------------------------------
1. Naive full decode (all 28 face-out)         |  230.71 MiB |  baseline |   129.5 ms
2. Decode-then-resize (steady / +1-img peak)   |   10.50 MiB |    95.45% |   271.7 ms
3. ImageIO direct 384px (ShelfGlow idle 28)    |   10.50 MiB |    95.45% |    54.5 ms
4. Pull 1 book out (1 full + 27 thumbs)        |   18.36 MiB |    92.04% |          -
5. Trap: NSCache.removeAllObjects() alone      |   18.36 MiB |    92.04% | STILL HELD
6. Put book back (swap SCNMaterial -> thumb)   |   10.50 MiB |    95.45% |   RELEASED
7. Mixed shelf (8 face-out + 20 spine-out)     |    3.00 MiB |    98.70% |  0B spines
```

---

## 中文简介

本仓库持续归档我们在开发原生 macOS/iOS 应用与求职效率工具过程中整理出的**零依赖、可直接在终端一键复现的工程实测脚本**：

- **`audio-yin-dsp/yin_vocal_bench.py`**：146 行纯 Python 3 实测 2048 点 FFT、无带通 YIN、CMNDF 插值与 `48–2600 Hz` 级联 Butterworth 带通 + 原始 `d(tau)` 插值在 4 组恶劣人声场景下的音分误差，并复现双侧稳定邻域八度跳变清洗逻辑（来源：[音弧 PitchArc](https://mac.iktu.cn/pitcharc/) 1.0.2 排障工单）。
- **`resume-ats-pdf/ats_audit.py`**：116 行零 Python 第三方依赖脚本，基于 Poppler `pdftotext` 一键检测简历 PDF 是否缺失文本层、含 `U+FFFD`/PUA 乱码字形、关键词丢失或双栏宽沟槽错行（来源：[棱镜简历](https://prismresume.cn/paste) / [PrismResume](https://prismresume.com/check)）。
- **`lan-arp-ssdp/lan_probe.py`**：基于 UDP 5353 / TCP 62078 主动唤醒 + SSDP 多播探测 + `arp -an` 联合扫描局域网设备，并自动识别手机/手表随机 LAA MAC 地址（来源：[网内点名 Census](https://mac.iktu.cn/census/)）。
- **`imageio-thumbnail-memory/cover_memory_bench.swift`**：原生 macOS Swift 实测 28 张 `1800×1200` 高清封面从全尺寸解码 `230.71 MiB` 降到 `ImageIO` 384px 直出 `10.50 MiB`（`-95.45%`、`54.5 ms`），并复现 `SCNMaterial` 强引用导致 `NSCache` 淘汰失效的陷阱（来源：[拾光书架 ShelfGlow](https://mac.iktu.cn/shelfglow/) 1.0.1 内存优化工单）。

## License

MIT — free to fork, adapt, and cite in benchmarks or blog posts.
