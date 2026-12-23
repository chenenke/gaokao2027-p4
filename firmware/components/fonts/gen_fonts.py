#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Generate LVGL 9 CJK fonts for the Gaokao 2027 P4 firmware.

Requires: npx lv_font_conv 1.5.x, Windows fonts simhei.ttf + segoeui.ttf + seguisym.ttf
(or set GAOKAO_FONT_CJK / GAOKAO_FONT_LATIN / GAOKAO_FONT_SYMBOL to open-licensed TTFs).
Run: python firmware/components/fonts/gen_fonts.py

Character coverage is harvested from bank/*.json, content/*.json, firmware C
sources and UI_TEXT, then split across fonts by actual cmap support:
  simhei.ttf    - Hanzi, ASCII, common punctuation, most math symbols
  segoeui.ttf   - IPA phonetics, super/subscripts (absent from SimHei)
  seguisym.ttf  - check mark and remaining math symbols (absent from both)

IMPORTANT: lv_font_conv silently drops glyphs missing from a --font, and when
multiple --font/--symbols pairs share characters, the later pair overwrites the
earlier one. Therefore every character must be assigned to exactly ONE font.
"""
import glob
import json
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
OUT = os.path.dirname(os.path.abspath(__file__))
FONTS_DIR = os.environ.get("GAOKAO_FONT_DIR", r"C:\Windows\Fonts")
SIMHEI = os.environ.get("GAOKAO_FONT_CJK", os.path.join(FONTS_DIR, "simhei.ttf"))
SEGOEUI = os.environ.get("GAOKAO_FONT_LATIN", os.path.join(FONTS_DIR, "segoeui.ttf"))
SEGUISYM = os.environ.get("GAOKAO_FONT_SYMBOL", os.path.join(FONTS_DIR, "seguisym.ttf"))
FONT_ORDER = [SIMHEI, SEGOEUI, SEGUISYM]

UI_TEXT = (
    "2027高考倒计时距离天时分秒今日精读第会了已掌握掌握进度"
    "换一张下一张上一张重新加载设置返回保存清除记录重启"
    "内容来源网络连接中离线内置题库同步成功失败"
    "英语语文地理数学物理化学单词短语名句默写文言实词虚词"
    "文化常识成语辨析作文素材公式定律定理方程规律"
    "音标提示巧记科目全部完成今日任务加油冲刺金榜题名"
    "WiFi名称密码内容网址服务器地址手动校时确定取消"
    "点击屏幕按钮翻页原文释义例句注意易错考点"
    "加载中请稍候无网络使用内置题库当前时间日期"
    "等待网络校时时间已由网络校准点输入框可弹出屏幕键盘完成后按勾保存"
    "✓待勾盘"
)


def gb2312_level1():
    chars = []
    for hi in range(0xB0, 0xD8):
        for lo in range(0xA1, 0xFF):
            try:
                chars.append(bytes([hi, lo]).decode("gb2312"))
            except UnicodeDecodeError:
                pass
    return "".join(chars)


def bank_chars():
    out = []
    for p in glob.glob(os.path.join(ROOT, "bank", "*.json")) + glob.glob(os.path.join(ROOT, "content", "*.json")):
        with open(p, encoding="utf-8") as f:
            out.append(json.dumps(json.load(f), ensure_ascii=False))
    return "".join(out)


def source_chars():
    """All non-ASCII characters appearing in firmware sources (covers UI labels)."""
    out = []
    for p in glob.glob(os.path.join(ROOT, "firmware", "main", "*")):
        if os.path.splitext(p)[1] not in (".c", ".h"):
            continue
        if "content_builtin" in p:
            continue
        with open(p, encoding="utf-8", errors="replace") as f:
            out.append(f.read())
    return "".join(c for c in "".join(out) if ord(c) > 0x7F)


def find_font_conv_cli():
    cache = os.path.join(os.environ.get("LOCALAPPDATA", ""), "npm-cache", "_npx")
    hits = glob.glob(os.path.join(cache, "*", "node_modules", "lv_font_conv", "lv_font_conv.js"))
    if hits:
        return hits[0]
    raise RuntimeError("lv_font_conv not found; run `npx --yes lv_font_conv --version` once")


def find_opentype_js():
    cache = os.path.join(os.environ.get("LOCALAPPDATA", ""), "npm-cache", "_npx")
    hits = glob.glob(os.path.join(cache, "*", "node_modules", "lv_font_conv", "node_modules", "opentype.js", "package.json"))
    if hits:
        return os.path.dirname(hits[0])
    raise RuntimeError("opentype.js not found alongside lv_font_conv")


NODE_ASSIGN = r"""
const opentype = require(process.argv[1]);
const fonts = JSON.parse(process.argv[2]);
const chars = JSON.parse(process.argv[3]);
const loaded = fonts.map(p => opentype.loadSync(p));
const out = {};
const missing = [];
for (const c of chars) {
  let idx = -1;
  for (let i = 0; i < loaded.length; i++) {
    if (loaded[i].charToGlyphIndex(c) > 0) { idx = i; break; }
  }
  if (idx < 0) { missing.push(c); continue; }
  out[fonts[idx]] = (out[fonts[idx]] || '') + c;
}
console.log(JSON.stringify({assigned: out, missing: missing.join('')}));
"""


def assign_fonts(chars):
    """Assign each character to exactly one font that actually has its glyph."""
    r = subprocess.run(
        ["node", "-e", NODE_ASSIGN, find_opentype_js(), json.dumps(FONT_ORDER), json.dumps(sorted(chars))],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE,
    )
    if r.returncode != 0:
        print(r.stderr.decode("utf-8", "replace"))
        sys.exit(r.returncode)
    data = json.loads(r.stdout.decode("utf-8"))
    if data["missing"]:
        print("WARNING: no font covers", repr(data["missing"]), file=sys.stderr)
    return [(p, data["assigned"].get(p, "")) for p in FONT_ORDER if data["assigned"].get(p)]


def build(size, name, symbols, out_file, bpp=4):
    cli = find_font_conv_cli()
    pairs = assign_fonts(symbols)
    cmd = [
        "node", cli,
        "--size", str(size), "--bpp", str(bpp),
        "--format", "lvgl", "--lv-font-name", name, "--no-kerning",
    ]
    for font_path, syms in pairs:
        cmd += ["--font", font_path, "--symbols", syms]
    cmd += ["-o", out_file]
    print("generating", out_file, "size", size, "glyphs", len(set(symbols)),
          "fonts", [(os.path.basename(p), len(s)) for p, s in pairs], flush=True)
    r = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    output = r.stdout.decode("utf-8", "replace")
    if r.returncode != 0:
        print(output[-3000:])
        sys.exit(r.returncode)
    print("  ->", os.path.getsize(out_file), "bytes", flush=True)


def main():
    ascii_range = "".join(chr(c) for c in range(0x20, 0x7F))
    punct = "，。、；：？！「」『』（）《》【】—…·～￥％°′″"
    math_ipa = (
        "∑∫√±×÷≈≠≤≥→⇒⇔∞∈∩∪∅∂∆ΔππαβγδθλμρστφωΩ"
        "²³⁴ⁿ⁻⁺₀₁₂₃₄₅₆₇₈₉ₐₑₖₙₚₛₜₓ₊₋₌₍₎ᴬᴺ"
        "əˈæɒʃŋθðʒɑɔʊɪɛɜːˌ"
        "①②③④⑤⑥⑦⑧⑨⑩⑪⑫✓⇌∓"
    )
    base = bank_chars() + source_chars() + UI_TEXT + ascii_range + punct + math_ipa
    if os.environ.get("FULL_GB2312") == "1":
        base += gb2312_level1()
    all_chars = "".join(sorted(set(base)))
    all_chars = "".join(c for c in all_chars if c not in "\r\n\t")
    build(20, "lv_font_cjk_20", all_chars, os.path.join(OUT, "lv_font_cjk_20.c"))
    build(28, "lv_font_cjk_28", all_chars, os.path.join(OUT, "lv_font_cjk_28.c"))

    big_chars = "".join(sorted(set("0123456789:天时分秒距高考还有今日精读会了✓" + ascii_range[:16])))
    build(56, "lv_font_big_56", big_chars, os.path.join(OUT, "lv_font_big_56.c"))
    build(80, "lv_font_big_80", "0123456789", os.path.join(OUT, "lv_font_big_80.c"))


if __name__ == "__main__":
    main()
