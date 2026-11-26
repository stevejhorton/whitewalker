# Tiny 2.1 - Linux / macOS port

Port of WollyMonjac's Tiny 2.1 (https://github.com/WollyMonjac/Tiny-2.1), a
367K-parameter character-level question-answering transformer. The network code
is unchanged; only the build and the file handling were touched. See `tiny_port.patch`.

## Build and run
    make            # needs a C compiler (gcc or clang) and libm
    ./tiny          # TINY.BIN is found in the current directory or next to ./tiny
    ./tiny 0        # creativity 0 (always the surest answer) ... 9 (wild); default 5
    ./tiny -m other.bin
    ./tiny 0 < questions.txt > answers.txt
    make test       # 43 questions must match golden_ref.txt exactly

This build is plain-text mode only (the DOS full-screen UI, sound and robot voice
are Turbo C specific and are not included).

## Changes from the DOS source ("PORT:" in tiny.c)
- `-m FILE` option; if TINY.BIN is not in the current directory, look beside the program.
- Little-endian guard (TINY.BIN stores 16-bit numbers and floats little-endian).
- Clearer error when the model cannot be opened.
- `-ffp-contract=off` in the Makefile so float results do not depend on fused multiply-add.
- Unused-variable warning silenced. The DOS code path is intact, so the same file still builds with Turbo C.

## Tested
- Linux x86-64: gcc 13 and clang at -O0, -O2, -O3, plus -ffast-math: identical output on 43 questions.
- AddressSanitizer + UBSan: clean.
- All 43 sample answers are correct (the README sample questions, plus caps lock, typo and "hey tiny" cases).
- Speed: about 40 answers in 0.35 s including model load.

## Not tested
- macOS and ARM hardware (the Makefile should work with Apple clang as is).
- Bit-for-bit equality with the original DOS TINY.EXE, which cannot run here.

## Licences
Code: MIT (LICENSE). TINY.BIN was trained partly on ODbL and CC BY-SA 3.0 data; see DATA_LICENSES.md.

## Neural monitor (v2)
Run `./tiny` in a 256-colour terminal (80x24 or bigger) for the colour screen: chat history,
per-layer activity bars, and a per-letter confidence strip. `-p` forces plain text, `NO_COLOR=1`
drops colour, `-m file.bin` loads another model (e.g. one made with tinytrain.py).
