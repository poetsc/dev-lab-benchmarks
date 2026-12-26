# dev-lab-benchmarks

公开开源实测脚本合集（MIT）：归档音频 DSP、简历 PDF ATS 体检、局域网探测等零依赖可复现基准，作为国内外技术社区 100% 合规的 GitHub 引流中转资产。

> 全局约定和分工见 `~/workspace/knowledge-base/global/AGENTS.md`。

## 怎么跑

```bash
python3 audio-yin-dsp/yin_vocal_bench.py
python3 resume-ats-pdf/ats_audit.py --help
python3 lan-arp-ssdp/lan_probe.py --help
```

## 结构

- `audio-yin-dsp/`：146 行零依赖人声 YIN DSP + 1.0.2 八度清洗实测脚本
- `resume-ats-pdf/`：116 行 Poppler `pdftotext` 简历 PDF 乱码与双栏沟槽检测器
- `lan-arp-ssdp/`：主动 ARP 唤醒 + SSDP 多播 + LAA 随机 MAC 识别脚本

## 项目规矩

- 所有入库脚本必须**零敏感信息、零私网硬编码、可一键运行验证**，每次新跑出硬核技术实测脚本均可追加子目录并在 `README.md` 补一行。
