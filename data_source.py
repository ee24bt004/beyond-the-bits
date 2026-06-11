"""
data_source.py
==============
Beyond Bits | Electronics Club SOI '26 | IIT Dharwad

PURPOSE:
    1. Generate or accept input text data
    2. Apply the SAME fixed Huffman table used in the Verilog RTL
    3. Produce:
         - bitstream.txt        → feed into pwl_gen.py → LTSpice
         - bitstream_rtl.txt    → feed into Verilog testbench
         - source_stats.txt     → compression analysis for report
         - huffman_encoded.bin  → binary file of compressed data

FIXED HUFFMAN TABLE (must match huffman_encoder.v exactly):
    space→00, e→010, t→011, a→1000, o→1001, i→1010, n→1011,
    s→11000, h→11001, r→11010, d→11011, l→111000, c→111001,
    u→111010, m→111011, w→1111000, f→1111001, g→1111010, y→1111011,
    p→11111000, b→11111001, v→111110100, k→111110101,
    j→1111101100, x→11111011010, q→111110110110, z→1111101101110

Usage:
    python data_source.py                        # uses built-in sample text
    python data_source.py --text "hello world"   # encode custom string
    python data_source.py --file input.txt        # encode from file
    python data_source.py --random 100            # generate 100-char random English text
"""

import argparse
import os
import random
import json
from collections import Counter
from datetime import datetime

# ─────────────────────────────────────────────────────────────
# Fixed Huffman Table — must exactly mirror huffman_encoder.v
# ─────────────────────────────────────────────────────────────
HUFFMAN_TABLE = {
    ' ': '00',
    'e': '010',
    't': '011',
    'a': '1000',
    'o': '1001',
    'i': '1010',
    'n': '1011',
    's': '11000',
    'h': '11001',
    'r': '11010',
    'd': '11011',
    'l': '111000',
    'c': '111001',
    'u': '111010',
    'm': '111011',
    'w': '1111000',
    'f': '1111001',
    'g': '1111010',
    'y': '1111011',
    'p': '11111000',
    'b': '11111001',
    'v': '111110100',
    'k': '111110101',
    'j': '1111101100',
    'x': '11111011010',
    'q': '111110110110',
    'z': '1111101101110',
}

# Fallback: unsupported chars → raw 8-bit ASCII (matches Verilog fallback)
def char_to_bits(ch: str) -> str:
    ch = ch.lower()
    if ch in HUFFMAN_TABLE:
        return HUFFMAN_TABLE[ch]
    else:
        # 8-bit raw ASCII fallback
        return format(ord(ch), '08b')

# ─────────────────────────────────────────────────────────────
# Sample text (used when no input given)
# ─────────────────────────────────────────────────────────────
SAMPLE_TEXT = "the quick brown fox jumps over the lazy dog"

# ─────────────────────────────────────────────────────────────
# Random English text generator
# Uses weighted letter frequencies for realistic output
# ─────────────────────────────────────────────────────────────
ENGLISH_FREQ = {
    ' ': 0.1831, 'e': 0.1027, 't': 0.0751, 'a': 0.0653,
    'o': 0.0616, 'i': 0.0567, 'n': 0.0572, 's': 0.0533,
    'h': 0.0498, 'r': 0.0499, 'd': 0.0328, 'l': 0.0329,
    'c': 0.0224, 'u': 0.0228, 'm': 0.0203, 'w': 0.0171,
    'f': 0.0173, 'g': 0.0162, 'y': 0.0143, 'p': 0.0151,
    'b': 0.0117, 'v': 0.0079, 'k': 0.0049, 'j': 0.0010,
    'x': 0.0014, 'q': 0.0009, 'z': 0.0006,
}

def generate_random_text(length: int) -> str:
    chars  = list(ENGLISH_FREQ.keys())
    weights = list(ENGLISH_FREQ.values())
    result = random.choices(chars, weights=weights, k=length)
    # avoid double spaces
    text = ''.join(result)
    while '  ' in text:
        text = text.replace('  ', ' ')
    return text.strip()


# ─────────────────────────────────────────────────────────────
# Core encoder
# ─────────────────────────────────────────────────────────────
def encode_text(text: str) -> dict:
    """
    Encode text using fixed Huffman table.
    Returns a dict with all encoding details.
    """
    text_lower = text.lower()
    bitstream  = ''
    char_map   = []   # list of (char, code) for each character

    unsupported = set()
    for ch in text_lower:
        code = char_to_bits(ch)
        bitstream += code
        char_map.append((ch, code))
        if ch not in HUFFMAN_TABLE and ch.isprintable():
            unsupported.add(ch)

    original_bits  = len(text) * 8
    compressed_bits = len(bitstream)
    compression_ratio = original_bits / compressed_bits if compressed_bits > 0 else 0
    space_saving = (1 - compressed_bits / original_bits) * 100 if original_bits > 0 else 0

    # Per-character frequency and contribution
    freq = Counter(text_lower)
    char_stats = []
    for ch in sorted(HUFFMAN_TABLE.keys()):
        if freq[ch] > 0:
            code      = HUFFMAN_TABLE.get(ch, format(ord(ch), '08b'))
            raw_bits  = freq[ch] * 8
            huff_bits = freq[ch] * len(code)
            char_stats.append({
                'char'      : repr(ch),
                'count'     : freq[ch],
                'code'      : code,
                'code_len'  : len(code),
                'raw_bits'  : raw_bits,
                'huff_bits' : huff_bits,
                'saving'    : raw_bits - huff_bits,
            })

    return {
        'original_text'    : text,
        'text_lower'       : text_lower,
        'char_map'         : char_map,
        'bitstream'        : bitstream,
        'original_bits'    : original_bits,
        'compressed_bits'  : compressed_bits,
        'compression_ratio': compression_ratio,
        'space_saving_pct' : space_saving,
        'char_stats'       : char_stats,
        'unsupported_chars': unsupported,
        'num_chars'        : len(text),
    }


# ─────────────────────────────────────────────────────────────
# Compare with RLE and LZW (for report — Enhancement 2)
# ─────────────────────────────────────────────────────────────
def rle_encode(text: str) -> str:
    """Run-Length Encoding on raw ASCII binary string."""
    bits = ''.join(format(ord(c), '08b') for c in text.lower())
    if not bits:
        return ''
    encoded = ''
    count = 1
    for i in range(1, len(bits)):
        if bits[i] == bits[i-1]:
            count += 1
        else:
            # encode as: value(1 bit) + count(4 bits, max 15)
            while count > 0:
                run = min(count, 15)
                encoded += bits[i-1] + format(run, '04b')
                count -= run
            count = 1
    # last run
    while count > 0:
        run = min(count, 15)
        encoded += bits[-1] + format(run, '04b')
        count -= run
    return encoded


def lzw_encode(text: str) -> list[int]:
    """LZW encoding, returns list of output codes."""
    text = text.lower()
    # Init dictionary with single chars
    dict_size = 256
    dictionary = {chr(i): i for i in range(dict_size)}
    result = []
    w = ''
    for ch in text:
        wc = w + ch
        if wc in dictionary:
            w = wc
        else:
            result.append(dictionary[w])
            dictionary[wc] = dict_size
            dict_size += 1
            w = ch
    if w:
        result.append(dictionary[w])
    return result


def compare_compression_methods(text: str) -> dict:
    """Compare Huffman, RLE, and LZW compression ratios on the same text."""
    original_bits = len(text) * 8

    # Huffman
    enc = encode_text(text)
    huff_bits = enc['compressed_bits']

    # RLE
    rle_out  = rle_encode(text)
    rle_bits = len(rle_out)

    # LZW (each code needs ~12 bits for typical small inputs)
    lzw_codes = lzw_encode(text)
    lzw_bits  = len(lzw_codes) * 12  # approx 12-bit codes

    return {
        'original_bits'  : original_bits,
        'huffman_bits'   : huff_bits,
        'rle_bits'       : rle_bits,
        'lzw_bits'       : lzw_bits,
        'huffman_ratio'  : original_bits / huff_bits  if huff_bits  > 0 else 0,
        'rle_ratio'      : original_bits / rle_bits   if rle_bits   > 0 else 0,
        'lzw_ratio'      : original_bits / lzw_bits   if lzw_bits   > 0 else 0,
    }


# ─────────────────────────────────────────────────────────────
# Output writers
# ─────────────────────────────────────────────────────────────
def write_bitstream(bitstream: str, path: str):
    with open(path, 'w') as f:
        f.write(bitstream)
    print(f"  [✓] Bitstream written     : {path}  ({len(bitstream)} bits)")


def write_bitstream_rtl(bitstream: str, path: str):
    """Write bitstream one bit per line — for Verilog testbench $readmemb"""
    with open(path, 'w') as f:
        for bit in bitstream:
            f.write(bit + '\n')
    print(f"  [✓] RTL bitstream written : {path}  ({len(bitstream)} lines)")


def write_binary_file(bitstream: str, path: str):
    """Pack bits into actual bytes and write binary file."""
    # Pad to multiple of 8
    padded = bitstream + '0' * ((8 - len(bitstream) % 8) % 8)
    byte_array = bytearray()
    for i in range(0, len(padded), 8):
        byte_array.append(int(padded[i:i+8], 2))
    with open(path, 'wb') as f:
        f.write(bytes(byte_array))
    print(f"  [✓] Binary file written   : {path}  ({len(byte_array)} bytes)")


def write_stats_report(result: dict, cmp: dict, output_dir: str):
    """Write a human-readable stats report for the technical report."""
    path = os.path.join(output_dir, 'source_stats.txt')
    lines = []
    lines.append("=" * 60)
    lines.append("  DATA SOURCE — COMPRESSION STATISTICS REPORT")
    lines.append(f"  Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    lines.append("=" * 60)
    lines.append("")
    lines.append(f"  Input text    : \"{result['original_text']}\"")
    lines.append(f"  Characters    : {result['num_chars']}")
    lines.append(f"  Original size : {result['original_bits']} bits  ({result['num_chars']} bytes)")
    lines.append(f"  Huffman size  : {result['compressed_bits']} bits")
    lines.append(f"  Compression   : {result['compression_ratio']:.3f}x")
    lines.append(f"  Space saving  : {result['space_saving_pct']:.1f}%")

    if result['unsupported_chars']:
        lines.append(f"\n  WARNING: Unsupported chars (raw 8-bit fallback): {result['unsupported_chars']}")

    lines.append("")
    lines.append("-" * 60)
    lines.append("  PER-CHARACTER ENCODING")
    lines.append("-" * 60)
    lines.append(f"  {'Char':<6} {'Count':<7} {'Code':<16} {'Len':<5} {'Raw':<6} {'Huff':<6} {'Saved'}")
    lines.append(f"  {'----':<6} {'-----':<7} {'----':<16} {'---':<5} {'---':<6} {'----':<6} {'-----'}")
    for s in sorted(result['char_stats'], key=lambda x: -x['count']):
        lines.append(
            f"  {s['char']:<6} {s['count']:<7} {s['code']:<16} "
            f"{s['code_len']:<5} {s['raw_bits']:<6} {s['huff_bits']:<6} {s['saving']}"
        )

    lines.append("")
    lines.append("-" * 60)
    lines.append("  COMPRESSION METHOD COMPARISON  (Enhancement 2)")
    lines.append("-" * 60)
    lines.append(f"  {'Method':<12} {'Output bits':<14} {'Ratio':<10} {'Winner?'}")
    lines.append(f"  {'------':<12} {'-----------':<14} {'-----':<10} {'-------'}")

    methods = [
        ('Huffman',  cmp['huffman_bits'], cmp['huffman_ratio']),
        ('RLE',      cmp['rle_bits'],     cmp['rle_ratio']),
        ('LZW',      cmp['lzw_bits'],     cmp['lzw_ratio']),
    ]
    best_ratio = max(m[2] for m in methods)
    for name, bits, ratio in methods:
        winner = '← BEST' if ratio == best_ratio else ''
        lines.append(f"  {name:<12} {bits:<14} {ratio:<10.3f} {winner}")

    lines.append("")
    lines.append("  JUSTIFICATION:")
    lines.append("  - RLE performs poorly on natural text (few long runs of same bit)")
    lines.append("  - LZW achieves highest ratio but requires complex dictionary in RTL")
    lines.append("  - Huffman is the optimal balance: good compression + simple ROM-based RTL")
    lines.append("  → SELECTED: Huffman (fixed table, RTL-implementable as lookup ROM)")
    lines.append("")
    lines.append("=" * 60)

    with open(path, 'w') as f:
        f.write('\n'.join(lines))
    print(f"  [✓] Stats report written  : {path}")
    # Also print to console
    print('\n' + '\n'.join(lines))


def write_char_map_json(result: dict, path: str):
    """Write per-character encoding map as JSON (useful for reconstruct.py)."""
    data = {
        'huffman_table' : HUFFMAN_TABLE,
        'input_text'    : result['original_text'],
        'num_chars'     : result['num_chars'],
        'bitstream_len' : result['compressed_bits'],
        'compression_ratio': result['compression_ratio'],
        'encoding_map'  : [{'char': ch, 'code': code} for ch, code in result['char_map']],
    }
    with open(path, 'w') as f:
        json.dump(data, f, indent=2)
    print(f"  [✓] Char map JSON written : {path}")


# ─────────────────────────────────────────────────────────────
# Main
# ─────────────────────────────────────────────────────────────
def main():
    parser = argparse.ArgumentParser(
        description='Data source generator — Beyond Bits SOI 26')
    group = parser.add_mutually_exclusive_group()
    group.add_argument('--text',   type=str, help='Encode this string directly')
    group.add_argument('--file',   type=str, help='Read input text from file')
    group.add_argument('--random', type=int, help='Generate N chars of random English text')
    parser.add_argument('--outdir', type=str, default='output',
                        help='Output directory (default: output/)')
    args = parser.parse_args()

    # ── Get input text ──────────────────────────────────────
    if args.text:
        text = args.text
        print(f"[INPUT] Custom text: \"{text}\"")
    elif args.file:
        if not os.path.exists(args.file):
            print(f"[ERROR] File not found: {args.file}")
            return
        with open(args.file, 'r') as f:
            text = f.read().strip()
        print(f"[INPUT] From file: {args.file}  ({len(text)} chars)")
    elif args.random:
        text = generate_random_text(args.random)
        print(f"[INPUT] Random text ({args.random} chars): \"{text}\"")
    else:
        text = SAMPLE_TEXT
        print(f"[INPUT] Sample text: \"{text}\"")

    # ── Create output directory ──────────────────────────────
    os.makedirs(args.outdir, exist_ok=True)
    print(f"\n[OUTPUT DIR] {os.path.abspath(args.outdir)}\n")

    # ── Encode ───────────────────────────────────────────────
    result = encode_text(text)
    cmp    = compare_compression_methods(text)

    # ── Write outputs ────────────────────────────────────────
    print("[WRITING FILES]")
    write_bitstream(
        result['bitstream'],
        os.path.join(args.outdir, 'bitstream.txt'))

    write_bitstream_rtl(
        result['bitstream'],
        os.path.join(args.outdir, 'bitstream_rtl.txt'))

    write_binary_file(
        result['bitstream'],
        os.path.join(args.outdir, 'huffman_encoded.bin'))

    write_char_map_json(
        result,
        os.path.join(args.outdir, 'encoding_map.json'))

    write_stats_report(result, cmp, args.outdir)

    # ── Save original text for reference ────────────────────
    with open(os.path.join(args.outdir, 'original_text.txt'), 'w') as f:
        f.write(text)

    print(f"\n[NEXT STEP]")
    print(f"  Run pwl_gen.py to convert bitstream to LTSpice PWL:")
    print(f"  python pwl_gen.py --input {args.outdir}/bitstream.txt --output {args.outdir}/data_pwl.txt")


if __name__ == '__main__':
    main()
