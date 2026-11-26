/* TINY.C - a small question answering neural network for DOS.  Version 2.1
   Written for Turbo C 2.0.  Compile with the LARGE memory model
   (Options, Compiler, Model, Large) and keep TINY.BIN next to the EXE.

   In DOS it shows a full-screen interface with PC-speaker sound and a
   robot voice.  With input redirected (TINY < QUESTIONS.TXT) or with /P
   it uses plain text.  Plain ANSI C apart from the DOS screen and sound
   parts, so it also builds with a modern compiler (plain mode) for tests.

   The network reads and writes one letter at a time.  Its size is read
   from the header of TINY.BIN, so a bigger or smaller network only needs
   a new TINY.BIN (up to MAXD wide, MAXHID middle, MAXL layers). */

#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <math.h>
#include <time.h>
#include <stdarg.h>
#ifndef __TURBOC__
#include <unistd.h>
#endif

/* Portable build notes (Linux, macOS, other POSIX systems):
     cc -O2 -std=c99 -ffp-contract=off -o tiny tiny.c -lm
   Changes from the original DOS source are marked "PORT:". The network
   code is unchanged. -ffp-contract=off keeps float results identical across
   compilers and CPUs (no fused multiply-add). */

/* PORT v3: window (CTX) and symbol set (VOCAB) now come from the model file
   (TNY3 header; old TNY2 files mean CTX 128 / VOCAB 97 / printable ASCII).
   Symbols: 0 pad, 1 separator/newline, then either printable ASCII ' '..'~'
   (VOCAB 97, ascii mode) or the 256 byte values (VOCAB 258, byte mode). */
#ifdef __TURBOC__
#define VOCAB    97
#define CTX      128
#define MAXCTX   128
#define MAXVOCAB 97
#else
#define MAXCTX   4096
#define MAXVOCAB 258
static int VOCAB = 97, CTX = 128, byte_mode = 0;
#endif
#ifdef __TURBOC__
#define MAXQ 72                 /* longest question, in letters */
#define QLIMIT 72
#else
#define MAXQ MAXCTX             /* PORT v3: buffer size; the real limit follows the window */
static int qlimit = 72;
#define QLIMIT qlimit
#endif
#define MAXD   128
#define MAXHID 512
#define MAXL   8

/* A table of weights: one byte per number, one scale per row. */
typedef struct {
    float *scale;
    signed char *w;
    int rows, cols;
} Table;

static int D, L, H, HD, HID;
static float att_div;                         /* sqrt(HD) */
static Table emb, pos;
static Table wq[MAXL], wk[MAXL], wv[MAXL], wo[MAXL], f1[MAXL], f2[MAXL];
static float *g1[MAXL], *g2[MAXL], *gf;

static const char *model_path = "TINY.BIN";   /* PORT: -m FILE overrides */
static void (*on_fail)(void);                 /* restores the screen  */
static void (*on_load)(int done, int total);  /* loading progress     */
static int tables_done, tables_total;

static void fail(const char *msg)
{
    if (on_fail)
        on_fail();
    printf("\nTINY: %s\n", msg);
    exit(1);
}

static void *get_memory(unsigned n)
{
    void *p = malloc(n);
    if (p == NULL)
        fail("not enough memory. TINY needs about 540 KB free (type MEM).\n"
             "Run TINY.EXE from the DOS prompt, not inside Turbo C.");
    return p;
}

static void damaged(void)
{
    fail("TINY.BIN is too short or damaged.");
}

/* PORT v3: the model is read either from a file or from bytes built into the
   program (make embed), through one tiny reader. */
static FILE *rfp;
static const unsigned char *rmem;
static unsigned long rlen, rpos;
static int rd(void *dst, unsigned n)
{
    if (rmem) {
        if (rpos + n > rlen) return 0;
        memcpy(dst, rmem + rpos, n);
        rpos += n;
        return 1;
    }
    return fread(dst, 1, n, rfp) == n;
}
static int rd_end(void)
{
    unsigned char c;
    return rmem ? rpos == rlen : fread(&c, 1, 1, rfp) == 0;
}

static void load_table(Table *t, int rows, int cols)
{
    int r;
    t->rows = rows;
    t->cols = cols;
#ifdef __TURBOC__
    if ((long)rows * cols > 65000L)
        fail("a table in TINY.BIN is too big for DOS.");
#endif
    t->scale = (float *)get_memory((unsigned)rows * sizeof(float));
    t->w = (signed char *)get_memory((unsigned)rows * (unsigned)cols);
    for (r = 0; r < rows; r++)
        if (!rd(&t->scale[r], 4) || !rd(t->w + (unsigned)r * cols, (unsigned)cols))
            damaged();
    tables_done++;
    if (on_load)
        on_load(tables_done, tables_total);
}

static float *load_gains(void)
{
    float *g = (float *)get_memory((unsigned)D * sizeof(float));
    if (!rd(g, 4u * (unsigned)D))
        damaged();
    return g;
}

static int read16(void)
{
    unsigned char b[2];
    if (!rd(b, 2))
        damaged();
    return (short)(b[0] | (b[1] << 8));
}

#ifdef EMBED_MODEL
#include "model_data.h"          /* make embed: model_data[], model_data_len */
static int embedded_ok;          /* 1: use built-in weights unless -m is given */
#endif

static void load_model(const char *name)
{
    char magic[4];
    int l, v3;

    if (sizeof(char *) != 4 && sizeof(int) == 2)
        fail("please compile with the Large memory model.");
    if (sizeof(float) != 4)
        fail("this compiler has an unusual float size.");
    {   /* PORT: TINY.BIN stores 16-bit numbers and floats little-endian */
        unsigned short probe = 1;
        if (*(unsigned char *)&probe != 1)
            fail("TINY.BIN is little-endian; this machine is big-endian.");
    }
#ifdef EMBED_MODEL
    if (embedded_ok) {
        rmem = model_data; rlen = model_data_len; rpos = 0;
    } else
#endif
    {
        rmem = NULL;
        rfp = fopen(name, "rb");
        if (rfp == NULL) {
#ifndef __TURBOC__
            printf("\nTINY: cannot open %s\n", name);          /* PORT */
#endif
            fail("cannot open TINY.BIN. Keep it next to the program, or use -m FILE.");
        }
    }
    if (!rd(magic, 4))
        damaged();
    v3 = memcmp(magic, "TNY3", 4) == 0;
    if (!v3 && memcmp(magic, "TNY2", 4) != 0)
        fail("TINY.BIN is not a TNY2/TNY3 network file.");
    D = read16(); L = read16(); H = read16(); HID = read16();
#ifndef __TURBOC__
    CTX = 128; VOCAB = 97; byte_mode = 0;
    if (v3) {
        CTX = read16(); VOCAB = read16(); byte_mode = read16();
        if (CTX < 8 || CTX > MAXCTX || (VOCAB != 97 && VOCAB != 258) || (VOCAB == 258) != (byte_mode == 1))
            fail("TINY.BIN has a window or symbol set this program cannot handle.");
    }
#else
    if (v3) fail("TNY3 files need the non-DOS build.");
#endif
    if (D < 8 || D > MAXD || L < 1 || L > MAXL || H < 1 || D % H != 0 || HID < 8 || HID > MAXHID)
        fail("TINY.BIN has a network size this program cannot handle.");
    HD = D / H;
    tables_done = 0;
    tables_total = 2 + 6 * L;
    att_div = (float)sqrt((double)HD);
    load_table(&emb, VOCAB, D);
    load_table(&pos, CTX, D);
    for (l = 0; l < L; l++) {
        g1[l] = load_gains();
        load_table(&wq[l], D, D);
        load_table(&wk[l], D, D);
        load_table(&wv[l], D, D);
        load_table(&wo[l], D, D);
        g2[l] = load_gains();
        load_table(&f1[l], HID, D);
        load_table(&f2[l], D, HID);
    }
    gf = load_gains();
    if (!rd_end())
        fail("TINY.BIN has the wrong size.");
    if (!rmem)
        fclose(rfp);
#ifndef __TURBOC__
    qlimit = CTX * 9 / 16;                      /* 72 for the classic 128 window */
    if (qlimit > MAXQ) qlimit = MAXQ;
#endif
}

/* ---- the network ------------------------------------------------- */

/* Memory of earlier letters: for every layer and position, the "key" and
   "value" lists of D numbers, kept as bytes with one scale per list. */
static signed char *kc[MAXL], *vc[MAXL];
static float *ks[MAXL], *vs[MAXL];

/* Work buffers (static, so they do not use the small DOS stack). */
static float bx[MAXD], bh[MAXD], bq[MAXD], bt[MAXD], ba[MAXD], bm[MAXHID], bs[MAXCTX > MAXVOCAB ? MAXCTX : MAXVOCAB];
static float layer_act[MAXL];               /* how busy each layer was */

static void alloc_memory(void)
{
    int l;
    for (l = 0; l < L; l++) {
        kc[l] = (signed char *)get_memory((unsigned)CTX * D);
        vc[l] = (signed char *)get_memory((unsigned)CTX * D);
        ks[l] = (float *)get_memory(CTX * sizeof(float));
        vs[l] = (float *)get_memory(CTX * sizeof(float));
    }
}

/* y = table * x */
static void matvec(const Table *t, const float *x, float *y)
{
    int r, c, cols = t->cols;
    const signed char *w = t->w;
    float s;
    for (r = 0; r < t->rows; r++) {
        s = 0.0f;
        for (c = 0; c < cols; c++)
            s += w[c] * x[c];
        y[r] = s * t->scale[r];
        w += cols;
    }
}

/* y = x scaled to a standard size, times the gains g */
static void norm(const float *x, const float *g, float *y)
{
    int i;
    float s = 0.0f;
    for (i = 0; i < D; i++)
        s += x[i] * x[i];
    s = (float)(1.0 / sqrt(s / D + 1e-5));
    for (i = 0; i < D; i++)
        y[i] = x[i] * s * g[i];
}

/* e to the power x, quietly 0 for very negative x (no underflow messages) */
static float safe_exp(float x)
{
    if (x < -60.0f)
        return 0.0f;
    return (float)exp(x);
}

/* keep a list of D numbers as bytes, returning the scale */
static float store(signed char *dst, const float *src)
{
    int i;
    float big = 0.0f, v, k;
    for (i = 0; i < D; i++) {
        v = src[i] < 0 ? -src[i] : src[i];
        if (v > big) big = v;
    }
    if (big < 1e-20f)
        big = 1e-20f;
    k = 127.0f / big;
    for (i = 0; i < D; i++) {
        v = src[i] * k;
        dst[i] = (signed char)(v < 0 ? v - 0.5f : v + 0.5f);
    }
    return big / 127.0f;
}

/* Feed letter number `tok` at position `p` (0, 1, 2, ...).
   Fills score[0..VOCAB-1]: how well each letter fits as the next one. */
static void step(int tok, int p, float *score)
{
    int i, j, l, h;
    const signed char *e = emb.w + tok * D;
    const signed char *q = pos.w + p * D;
    const signed char *kp, *vp;
    float s, big, sum, es = emb.scale[tok], ps = pos.scale[p];

    for (i = 0; i < D; i++)
        bx[i] = e[i] * es + q[i] * ps;

    for (l = 0; l < L; l++) {
        /* look back at the earlier letters */
        norm(bx, g1[l], bh);
        matvec(&wk[l], bh, bt);
        ks[l][p] = store(kc[l] + p * D, bt);
        matvec(&wv[l], bh, bt);
        vs[l][p] = store(vc[l] + p * D, bt);
        matvec(&wq[l], bh, bq);
        for (h = 0; h < H; h++) {
            big = -1e30f;
            for (j = 0; j <= p; j++) {
                kp = kc[l] + j * D + h * HD;
                s = 0.0f;
                for (i = 0; i < HD; i++)
                    s += bq[h * HD + i] * kp[i];
                s = s * ks[l][j] / att_div;
                bs[j] = s;
                if (s > big) big = s;
            }
            sum = 0.0f;
            for (j = 0; j <= p; j++) {
                bs[j] = safe_exp(bs[j] - big);
                sum += bs[j];
            }
            for (i = 0; i < HD; i++)
                ba[h * HD + i] = 0.0f;
            for (j = 0; j <= p; j++) {
                if (bs[j] == 0.0f)
                    continue;
                vp = vc[l] + j * D + h * HD;
                s = bs[j] * vs[l][j] / sum;
                for (i = 0; i < HD; i++)
                    ba[h * HD + i] += s * vp[i];
            }
        }
        matvec(&wo[l], ba, bt);
        for (i = 0; i < D; i++)
            bx[i] += bt[i];

        /* think about it */
        norm(bx, g2[l], bh);
        matvec(&f1[l], bh, bm);
        s = 0.0f;
        for (i = 0; i < HID; i++) {
            if (bm[i] < 0.0f) bm[i] = 0.0f;
            else s += bm[i];
        }
        layer_act[l] = s / HID;                /* for the activity display */
        matvec(&f2[l], bm, bt);
        for (i = 0; i < D; i++)
            bx[i] += bt[i];
    }
    norm(bx, gf, bh);
    matvec(&emb, bh, score);
}

/* ---- choosing letters -------------------------------------------- */

#ifndef CLOCKS_PER_SEC
#define CLOCKS_PER_SEC CLK_TCK
#endif



static float score[MAXVOCAB];
static int creativity = 5;      /* 0 = always the surest answer, 9 = wild */
static float last_conf;         /* how sure the network was of its letter */

#ifndef __TURBOC__
static int tok_of(unsigned char c) { return byte_mode ? c + 2 : c - 30; }
static int ch_of(int tok)          { return byte_mode ? tok - 2 : tok + 30; }
#else
#define tok_of(c) ((c) - 30)
#define ch_of(t)  ((t) + 30)
#endif

static int chosen(int tok)
{
    int i;
    float sum = 0.0f;
    for (i = 0; i < VOCAB; i++)
        sum += safe_exp(score[i] - score[tok]);
    last_conf = 1.0f / sum;
    return tok;
}

/* Pick the next letter. With creativity 0 it is always the best one.
   Otherwise choose at random among the letters that fit nearly as well,
   so the same question gets differently worded answers. */
static int pick(void)
{
    int i, best = 0;
    float t, sum = 0.0f, r;

    for (i = 1; i < VOCAB; i++)
        if (score[i] > score[best]) best = i;
    if (creativity <= 0)
        return chosen(best);
    t = creativity / 5.0f;
    for (i = 0; i < VOCAB; i++) {
        bs[i] = safe_exp((score[i] - score[best]) / t);
        if (bs[i] < 0.15f) bs[i] = 0.0f;      /* never pick unlikely letters */
        sum += bs[i];
    }
    r = sum * (float)(rand() % 10000) / 10000.0f;
    for (i = 0; i < VOCAB; i++) {
        r -= bs[i];
        if (r < 0.0f && bs[i] > 0.0f) return chosen(i);
    }
    return chosen(best);
}

/* Answer question q into out[]. The two callbacks (may be NULL) are told
   about progress through the question and about every new letter.
   Returns the number of letters; *tenths gets the time taken. */
static int think(const char *q, char *out, long *tenths,
                 void (*on_step)(int i, int n), void (*on_letter)(int c))
{
    int p = 0, n = (int)strlen(q), tok, letters = 0;
    clock_t t0 = clock();

    for (; q[p]; p++) {
        if (on_step) on_step(p, n);
        step(tok_of((unsigned char)q[p]), p, score);
    }
    step(1, p++, score);                       /* end of the question */
    for (; p < CTX; p++) {
        tok = pick();
        if (tok <= 1) break;                   /* end of the answer */
        out[letters++] = (char)ch_of(tok);
        if (on_letter) on_letter(ch_of(tok) & 255);
        step(tok, p, score);
    }
    out[letters] = 0;
    *tenths = (long)((double)(clock() - t0) * 10.0 / CLOCKS_PER_SEC);
    return letters;
}

/* Clean up a typed line: printable letters only, no trailing spaces,
   and CAPS LOCK text turned into lower case (the network knows it better). */
static int clean(const char *line, char *q)
{
    int i, n = 0, lower = 0, upper = 0;
#ifndef __TURBOC__
    if (byte_mode) {                            /* PORT v3: any byte but line ends */
        for (i = 0; line[i] && n < QLIMIT; i++)
            if (line[i] != '\n' && line[i] != '\r')
                q[n++] = line[i];
        q[n] = 0;
        return n;
    }
#endif
    for (i = 0; line[i] && n < QLIMIT; i++)
        if (line[i] >= 32 && line[i] <= 126)
            q[n++] = line[i];
    while (n > 0 && q[n - 1] == ' ')
        n--;
    q[n] = 0;
    for (i = 0; i < n; i++) {
        if (q[i] >= 'a' && q[i] <= 'z') lower++;
        if (q[i] >= 'A' && q[i] <= 'Z') upper++;
    }
    if (upper > 0 && lower == 0)
        for (i = 0; i < n; i++)
            if (q[i] >= 'A' && q[i] <= 'Z') q[i] += 'a' - 'A';
    return n;
}

static int is_word(const char *q, const char *w)
{
    int i;
    for (i = 0; q[i] && w[i]; i++)
        if ((q[i] | 32) != w[i]) return 0;
    return q[i] == 0 && w[i] == 0;
}

/* ---- plain text mode ---------------------------------------------- */

static void plain_letter(int c)
{
    putchar(c);
    fflush(stdout);
}

static int plain_main(void)
{
    static char line[MAXCTX + 2], q[MAXQ + 1], out[MAXCTX + 1];
    int letters;
    long tenths;

    printf("TINY 2 - a neural network that answers questions.\n");
    printf("Loading %s ...\n", model_path);
    load_model(model_path);
    alloc_memory();
    printf("Ready: %d layers, %d wide. Creativity %d (TINY 0 to TINY 9).\n", L, D, creativity);
    printf("Ask about countries, animals, space, the body, nature, science, food,\n");
    printf("sums, numbers, spelling, words, shapes, history, music or computers.\n");
    printf("Type QUIT to stop.\n");
    for (;;) {
        printf("\n> ");
        fflush(stdout);
        if (fgets(line, sizeof(line), stdin) == NULL)
            break;
        if (clean(line, q) == 0)
            continue;
        if (is_word(q, "quit") || is_word(q, "exit"))
            break;
        printf("  ");
        letters = think(q, out, &tenths, NULL, plain_letter);
        printf("\n   [%d letters in %ld.%ld seconds]\n", letters, tenths / 10, tenths % 10);
    }
    printf("Goodbye!\n");
    return 0;
}

#ifdef __TURBOC__
/* ==================================================================
   The DOS screen: Turbo C conio for text, the PC speaker for sound,
   and on VGA a reprogrammed neon colour palette.
   ================================================================== */
#include <conio.h>
#include <dos.h>
#include <io.h>

#define SCRW   80
#define CHAT_L 3                /* chat window, inside its frame */
#define CHAT_T 3
#define CHAT_R 56
#define CHAT_B 20
#define CHATW  (CHAT_R - CHAT_L + 1)
#define MON_X  61               /* neural monitor panel          */
#define IN_Y   23

/* colours (the neon palette changes how they look on VGA) */
#define C_FRAME   11            /* electric cyan    */
#define C_FRAME2  3             /* dark cyan        */
#define C_TITLE   0x1B          /* cyan on blue     */
#define C_TITLE2  0x1F          /* white on blue    */
#define C_PANEL   0x3F          /* white on dark cyan: panel names */
#define C_YOU     13            /* neon pink        */
#define C_QTEXT   14            /* amber            */
#define C_TINY    11
#define C_ANSWER  10            /* neon mint        */
#define C_GLOW    15            /* newest letter    */
#define C_SPEAK   0x2F          /* word being spoken */
#define C_DIM     8
#define C_TEXT    7
#define C_BRIGHT  15
#define C_BAR     0x30          /* status bar       */
#define C_BARKEY  0x3F
#define C_BARON   0x3E
#define C_HOT     12
#define C_ON      10

static int mono, vga, neon = 1, sound_on = 1, voice_on = 1, demo, dump, dumpall;
static int chat_x = 1, chat_y = 1;              /* cursor inside chat window */
static unsigned cursor_shape = 0x0607;
static char last_q[MAXQ + 1];
static FILE *sndlog;
static float act_max[MAXL];
static int heat[18], heat_n;
static long speed10;                            /* letters per 10 seconds */

static void color(int a)
{
    if (mono) {
        int fg = a & 15, bg = (a >> 4) & 7;
        if (bg) a = 0x70;
        else a = fg == 8 ? 7 : fg >= 9 ? 15 : 7;
    }
    textattr(a);
}

static void cursor(int on)
{
    union REGS r;
    if (!on) {
        r.h.ah = 3; r.h.bh = 0;
        int86(0x10, &r, &r);
        if (r.x.cx != 0x2000) cursor_shape = r.x.cx;
        r.x.cx = 0x2000;
    } else
        r.x.cx = cursor_shape;
    r.h.ah = 1;
    int86(0x10, &r, &r);
}

/* ---- neon palette (VGA only) ---- */

static int has_vga(void)
{
    union REGS r;
    r.x.ax = 0x1A00;
    int86(0x10, &r, &r);
    return r.h.al == 0x1A;
}

static void set_dac(int index, int red, int green, int blue)
{
    union REGS r;
    r.x.ax = 0x1010;
    r.x.bx = index;
    r.h.dh = (unsigned char)red;
    r.h.ch = (unsigned char)green;
    r.h.cl = (unsigned char)blue;
    int86(0x10, &r, &r);
}

static void neon_palette(void)
{
    /* text colour 0..15 -> VGA colour register, and the new colour (0..63) */
    static const unsigned char reg[16] = { 0, 1, 2, 3, 4, 5, 20, 7, 56, 57, 58, 59, 60, 61, 62, 63 };
    static const unsigned char rgb[16][3] = {
        { 1, 1, 7 },    { 5, 7, 22 },   { 0, 26, 18 },  { 0, 20, 30 },
        { 40, 4, 12 },  { 28, 6, 40 },  { 42, 26, 4 },  { 40, 45, 54 },
        { 13, 16, 28 }, { 18, 34, 63 }, { 18, 63, 42 }, { 10, 57, 63 },
        { 63, 22, 34 }, { 63, 18, 58 }, { 63, 54, 14 }, { 60, 62, 63 }
    };
    int i;
    union REGS r;
    for (i = 0; i < 16; i++)
        set_dac(reg[i], rgb[i][0], rgb[i][1], rgb[i][2]);
    r.x.ax = 0x1003;                            /* bright backgrounds, no blink */
    r.h.bl = 0;
    int86(0x10, &r, &r);
}

/* ---- sound ---- */

static void tone(unsigned hz, unsigned ms)      /* hz 0 = silence */
{
    if (sndlog) fprintf(sndlog, "%u %u\n", hz, ms);
    if (!sound_on) return;
    if (hz) sound(hz);
    delay(ms);
    nosound();
}

static void quiet(unsigned ms)
{
    if (sndlog) fprintf(sndlog, "0 %u\n", ms);
    delay(ms);
}

static void sweep(unsigned from, unsigned to, unsigned ms)
{
    unsigned t;
    for (t = 0; t < ms; t += 3)
        tone((unsigned)(from + ((long)to - from) * t / ms), 3);
}

static void snd_boot(void)
{
    static unsigned notes[] = { 392, 523, 659, 784, 1047, 1319 };
    int i;
    for (i = 0; i < 6; i++) tone(notes[i], 55);
    tone(1568, 140);
}

static void snd_ready(void)  { tone(1319, 40); tone(1760, 70); }
static void snd_click(void)  { tone(1800, 2); }
static void snd_error(void)  { tone(140, 120); }
static void snd_bye(void)
{
    sweep(1600, 200, 360);
}

/* ---- robot voice ----
   Not real speech: each letter becomes a little sound with the rhythm of
   speech. Vowels buzz between two formant-like pitches, s/f/h hiss,
   p/t/k click, m/n hum.  The pitch slowly falls through a sentence. */

static void buzz(unsigned f1, unsigned f2, unsigned ms, unsigned shift)
{
    unsigned t;
    f1 = (unsigned)((long)f1 * shift / 100);
    f2 = (unsigned)((long)f2 * shift / 100);
    if (sndlog) fprintf(sndlog, "B%u %u %u\n", f1, f2, ms);
    if (!sound_on) { delay(ms); return; }
    for (t = 0; t < ms; t += 4) {
        sound(f1); delay(2);
        sound(f2); delay(2);
    }
    nosound();
}

static void hiss(unsigned ms)
{
    unsigned t;
    if (sndlog) fprintf(sndlog, "H %u\n", ms);
    if (!sound_on) { delay(ms); return; }
    for (t = 0; t < ms; t++) {
        sound(2500 + rand() % 4500);
        delay(1);
    }
    nosound();
}

static void say_letter(int c, unsigned shift)
{
    if (c >= 'A' && c <= 'Z') c += 32;
    switch (c) {
    case 'a': buzz(730, 1090, 64, shift); break;
    case 'e': buzz(530, 1840, 56, shift); break;
    case 'i': case 'y': buzz(300, 2290, 52, shift); break;
    case 'o': buzz(570, 840, 64, shift); break;
    case 'u': buzz(320, 870, 56, shift); break;
    case 's': case 'z': case 'c': case 'x': hiss(46); break;
    case 'f': case 'h': case 'v': case 'j': hiss(30); break;
    case 'p': case 't': case 'k': case 'q':
        tone(3200, 2); quiet(18); break;
    case 'b': case 'd': case 'g':
        buzz(180, 260, 12, shift); quiet(10); break;
    case 'm': case 'n': buzz(210, 300, 40, shift); break;
    case 'l': case 'r': case 'w': buzz(400, 1100, 36, shift); break;
    case ' ': quiet(45); break;
    case ',': case '-': quiet(110); break;
    case '.': case '!': case '?': case ':': quiet(200); break;
    default:
        if (c >= '0' && c <= '9')
            buzz(420 + (c - '0') * 60, 900 + (c - '0') * 90, 70, shift);
        else
            quiet(20);
    }
}

/* ---- drawing helpers ---- */

static void full(void)
{
    window(1, 1, SCRW, 25);
}

static void hline(int x, int y, int n, int ch)
{
    gotoxy(x, y);
    while (n-- > 0) putch(ch);
}

static void put_at(int x, int y, int attr, const char *s)
{
    gotoxy(x, y);
    color(attr);
    cputs(s);
}

static void box(int x1, int y1, int x2, int y2, int attr, const char *title)
{
    int y;
    color(attr);
    gotoxy(x1, y1); putch(201); hline(x1 + 1, y1, x2 - x1 - 1, 205); putch(187);
    for (y = y1 + 1; y < y2; y++) {
        gotoxy(x1, y); putch(186);
        gotoxy(x2, y); putch(186);
    }
    gotoxy(x1, y2); putch(200); hline(x1 + 1, y2, x2 - x1 - 1, 205);
    gotoxy(x2, y2); putch(188);
    if (title) {
        put_at(x1 + 2, y1, attr, "\xB5");
        put_at(x1 + 3, y1, C_PANEL, title);
        color(attr);
        putch(198);
    }
}

/* a bar of `w` cells, `v` from 0 to 1000 */
static void meter(int x, int y, int w, int v, int attr)
{
    int i, n = (int)((long)v * w * 2 / 1000);
    gotoxy(x, y);
    for (i = 0; i < w; i++) {
        if (n >= 2 * i + 2) { color(attr); putch(219); }
        else if (n == 2 * i + 1) { color(attr); putch(221); }
        else { color(C_DIM); putch(250); }
    }
}

static char status_right[16];

static void status_bar(const char *right)
{
    char buf[20];
    full();
    color(C_BAR);
    gotoxy(1, 25);
    cputs(" ");
    color(C_BARKEY); cputs("F1"); color(C_BAR); cputs(" Help  ");
    color(C_BARKEY); cputs("F2"); color(C_BAR); cputs(" Sound ");
    color(C_BARON); cputs(sound_on ? "ON " : "OFF"); color(C_BAR); cputs("  ");
    color(C_BARKEY); cputs("F3"); color(C_BAR); cputs(" Voice ");
    color(C_BARON); cputs(voice_on ? "ON " : "OFF"); color(C_BAR); cputs("  ");
    color(C_BARKEY); cputs("F4"); color(C_BAR); cputs(" Creativity ");
    color(C_BARON); putch('0' + creativity); color(C_BAR); cputs("  ");
    color(C_BARKEY); cputs("Esc"); color(C_BAR); cputs(" Quit ");
    if (right) strncpy(status_right, right, 15);
    status_right[15] = 0;
    sprintf(buf, "%-15.15s", status_right);
    cputs(buf);                                 /* ends at column 79 */
}

static void title_bar(void)
{
    struct time t;
    char buf[12];
    full();
    color(C_TITLE);
    hline(1, 1, SCRW, ' ');
    put_at(2, 1, C_TITLE, "\x11\x10");
    put_at(5, 1, C_TITLE2, "T I N Y");
    put_at(13, 1, C_TITLE, "\xFA  NEURAL INTERFACE 2.1  \xFA  367,000 WEIGHTS");
    gettime(&t);
    sprintf(buf, "%02d:%02d", t.ti_hour, t.ti_min);
    put_at(62, 1, 0x1A, "\xFE");
    put_at(64, 1, C_TITLE, "ONLINE");
    put_at(73, 1, C_TITLE2, buf);
}

/* ---- the neural monitor (right panel) ---- */

static void monitor_static(void)
{
    int l;
    char buf[8];
    put_at(MON_X, 3, C_DIM, "LAYER ACTIVITY");
    for (l = 0; l < L && l < 6; l++) {
        sprintf(buf, "L%d", l + 1);
        put_at(MON_X, 4 + l, C_FRAME, buf);
        meter(MON_X + 3, 4 + l, 15, 0, C_ANSWER);
    }
    put_at(MON_X, 10, C_DIM, "CONFIDENCE");
    meter(MON_X, 11, 13, 0, C_ANSWER);
    put_at(MON_X, 12, C_DIM, "LAST LETTERS");
    put_at(MON_X, 14, C_DIM, "SPEED");
    put_at(MON_X, 16, C_DIM, "NETWORK");
    sprintf(buf, "%d", L);
    put_at(MON_X, 17, C_TEXT, buf); cputs(" layers \xFA ");
    sprintf(buf, "%d", D); cputs(buf); cputs(" wide");
    put_at(MON_X, 19, C_DIM, "MODE");
}

static void monitor_live(void)
{
    int l, v, i;
    char buf[20];
    full();
    for (l = 0; l < L && l < 6; l++) {
        if (layer_act[l] > act_max[l]) act_max[l] = layer_act[l];
        v = act_max[l] > 0 ? (int)(1000.0f * layer_act[l] / act_max[l]) : 0;
        meter(MON_X + 3, 4 + l, 15, v, l % 2 ? C_FRAME : C_ANSWER);
        act_max[l] *= 0.995f;
    }
    v = (int)(last_conf * 1000.0f);
    meter(MON_X, 11, 13, v, v > 800 ? C_ANSWER : v > 500 ? C_QTEXT : C_HOT);
    sprintf(buf, " %3d%%", v / 10);
    put_at(MON_X + 13, 11, C_BRIGHT, buf);
    gotoxy(MON_X, 13);
    for (i = 0; i < 18; i++) {
        if (i >= heat_n) { color(C_DIM); putch(250); continue; }
        v = heat[i];
        color(v > 800 ? C_ANSWER : v > 500 ? C_QTEXT : C_HOT);
        putch(v > 900 ? 219 : v > 700 ? 178 : v > 450 ? 177 : 176);
    }
    sprintf(buf, "%ld.%ld letters/s  ", speed10 / 10, speed10 % 10);
    put_at(MON_X, 15, C_TEXT, buf);
    sprintf(buf, "creativity %d     ", creativity);
    put_at(MON_X, 20, C_TEXT, buf);
}

/* ---- frame ---- */

static void frame(void)
{
    full();
    color(C_TEXT);
    clrscr();
    title_bar();
    box(1, 2, 58, 21, C_FRAME, " CONVERSATION ");
    box(59, 2, 80, 21, C_FRAME2, " NEURAL MONITOR ");
    box(1, 22, 80, 24, C_FRAME2, " ASK TINY ");
    put_at(3, IN_Y, C_YOU, "\x10");
    put_at(59, 22, C_FRAME2, "\xD1");
    put_at(59, 24, C_FRAME2, "\xCF");
    put_at(59, IN_Y, C_FRAME2, "\xB3");
    put_at(62, IN_Y, C_DIM, "\x18 last  F1 help");
    monitor_static();
    monitor_live();
    status_bar(NULL);
}

/* ---- chat window ---- */

static void chat_win(void)
{
    window(CHAT_L, CHAT_T, CHAT_R, CHAT_B);
    gotoxy(chat_x, chat_y);
}

static void chat_save(void)
{
    chat_x = wherex();
    chat_y = wherey();
    full();
}

static void chat_nl(void)
{
    cputs("\r\n");
}

/* make sure `lines` free lines are left below the cursor (no scrolling
   while an answer is printed, so its screen position stays known) */
static void chat_room(int lines)
{
    int h = CHAT_B - CHAT_T + 1, y = wherey(), x = wherex();
    while (y > h - lines + 1 && y > 1) {
        gotoxy(1, h);
        cputs("\n");                              /* scrolls the window up */
        y--;
    }
    gotoxy(x, y);
}

static void chat_text(int attr, const char *s, int indent)
{
    int i;
    color(attr);
    for (i = 0; s[i]; i++) {
        if (wherex() >= CHATW) {
            chat_nl();
            gotoxy(indent, wherey());
        }
        putch(s[i]);
    }
}

static void dump_screen(const char *name)          /* for testing */
{
    char *cells = (char *)malloc(SCRW * 25 * 2);
    FILE *fp;
    if (cells == NULL) return;
    gettext(1, 1, SCRW, 25, cells);
    fp = fopen(name, "wb");
    if (fp) { fwrite(cells, 1, SCRW * 25 * 2, fp); fclose(fp); }
    free(cells);
}

/* ---- boot screen ---- */

static const char *logo[5] = {
    "#####  ###  #   #  #   #",
    "  #     #   ##  #   # # ",
    "  #     #   # # #    #  ",
    "  #     #   #  ##    #  ",
    "  #    ###  #   #    #  "
};
static int logo_col[5] = { 11, 11, 9, 13, 13 };
static int boot_y;
#define LOGO_X 16
#define LOGO_Y 2

static int wait_or_key(unsigned ms)
{
    if (dump) return 0;
    delay(ms);
    if (kbhit()) { getch(); return 1; }
    return 0;
}

/* falling green letters, like a film computer */
static void rain(void)
{
    int col[SCRW], spd[SCRW], f, x, y;
    for (x = 0; x < SCRW; x++) { col[x] = -(rand() % 25); spd[x] = 1 + rand() % 2; }
    for (f = 0; f < 46; f++) {
        for (x = 0; x < SCRW - 1; x += 2) {
            y = col[x];
            if (y >= 1 && y <= 25) {
                gotoxy(x + 1, y);
                color(f < 40 ? C_ANSWER : C_DIM);
                putch(33 + rand() % 90);
            }
            if (y + 1 >= 1 && y + 1 <= 25) {
                gotoxy(x + 1, y + 1);
                color(C_BRIGHT);
                putch(33 + rand() % 90);
            }
            if (y - 7 >= 1 && y - 7 <= 25) {
                gotoxy(x + 1, y - 7);
                putch(' ');
            }
            col[x] += spd[x];
            if (col[x] > 32) col[x] = -(rand() % 10);
        }
        if (f % 4 == 0) tone(3000 + rand() % 3000, 2);
        if (wait_or_key(28)) break;
    }
    color(C_TEXT);
    clrscr();
}

/* the logo appears out of random symbols, then a light sweeps over it */
static void logo_in(void)
{
    static unsigned char done[5][24];
    int i, k, y, x, n = 0, total = 0;
    for (y = 0; y < 5; y++)
        for (x = 0; x < 24; x++) {
            done[y][x] = 0;
            if (logo[y][x] == '#') total++;
        }
    for (k = 0; n < total && k < 400; k++) {
        for (i = 0; i < 5; i++) {               /* settle five cells per frame */
            y = rand() % 5; x = rand() % 24;
            if (logo[y][x] != '#' || done[y][x]) continue;
            done[y][x] = 1; n++;
            /* shadow, one cell down and right */
            if (!(y < 4 && x < 23 && logo[y + 1][x + 1] == '#')) {
                gotoxy(LOGO_X + 2 * x + 2, LOGO_Y + y + 1);
                color(1);
                putch(177); putch(177);
            }
            gotoxy(LOGO_X + 2 * x, LOGO_Y + y);
            color(logo_col[y]);
            putch(219); putch(219);
        }
        for (i = 0; i < 6; i++) {               /* flicker in some noise */
            y = rand() % 5; x = rand() % 24;
            if (logo[y][x] != '#' || done[y][x]) continue;
            gotoxy(LOGO_X + 2 * x, LOGO_Y + y);
            color(C_DIM);
            putch(176 + rand() % 3); putch(176 + rand() % 3);
        }
        if (k % 3 == 0) tone(200 + n * 12, 3);
        if (!dump) delay(12);
    }
    for (y = 0; y < 5; y++)                     /* finish anything left */
        for (x = 0; x < 24; x++)
            if (logo[y][x] == '#') {
                gotoxy(LOGO_X + 2 * x, LOGO_Y + y);
                color(logo_col[y]);
                putch(219); putch(219);
            }
    for (x = 0; x < 26 && !dump; x++) {         /* light sweep */
        for (y = 0; y < 5; y++) {
            if (x < 24 && logo[y][x] == '#') {
                gotoxy(LOGO_X + 2 * x, LOGO_Y + y);
                color(C_BRIGHT); putch(219); putch(219);
            }
            if (x >= 2 && logo[y][x - 2] == '#') {
                gotoxy(LOGO_X + 2 * (x - 2), LOGO_Y + y);
                color(logo_col[y]); putch(219); putch(219);
            }
        }
        delay(14);
    }
}

static void boot_bar(int done, int total)
{
    int i, n = (int)(36L * done / total);
    char buf[24];
    full();
    gotoxy(22, 15);
    color(C_FRAME);
    putch(222);
    for (i = 0; i < 36; i++) {
        color(i < n ? (i * 3 < n ? C_FRAME : C_ANSWER) : C_DIM);
        putch(i < n ? 219 : 250);
    }
    color(C_FRAME);
    putch(221);
    sprintf(buf, " %3d%%", (int)(100L * done / total));
    color(C_BRIGHT);
    cputs(buf);
    if (done == 2 || (done > 2 && (done - 2) % 6 == 0)) {
        if (done == 2) sprintf(buf, "letters + places");
        else sprintf(buf, "layer %d of %d", (done - 2) / 6, L);
        gotoxy(26, boot_y);
        color(C_YOU); cputs("\x10 ");
        color(C_TEXT); cputs(buf);
        cputs(" ");
        i = wherex();
        color(C_DIM); hline(i, boot_y, 50 - i, 250);
        color(C_ANSWER); cputs(" ONLINE");
        boot_y++;
        tone(880 + 110 * (boot_y % 6), 12);
    }
}

static void boot(void)
{
    int x;
    color(C_TEXT);
    clrscr();
    cursor(0);
    rain();
    logo_in();
    put_at(24, 8, C_BRIGHT, "N E U R A L    I N T E R F A C E");
    put_at(29, 9, C_DIM, "version 2.1  \xFA  Turbo C 2.0");
    color(C_FRAME2);
    hline(10, 11, 60, 196);
    put_at(22, 13, C_FRAME, "LOADING NEURAL WEIGHTS FROM TINY.BIN");
    boot_y = 17;
    on_load = boot_bar;
    load_model("TINY.BIN");
    alloc_memory();
    on_load = NULL;
    snd_boot();
    for (x = 0; x < 6; x++) {
        put_at(30, boot_y + 1, x % 2 ? C_BRIGHT : C_ANSWER, "\x10 SYSTEM  READY \x11");
        if (!dump) delay(120);
    }
    if (dump) dump_screen("BOOT.DMP");
}

/* ---- help ---- */

static void show_help(void)
{
    static const char *h[] = {
        "Ask a question and press Enter.",
        "Try: capital of peru \xFA is a whale a fish",
        "     what is 7 times 8 \xFA spell elephant",
        "     which countries border estonia",
        "     how do you say thank you in spanish",
        "F2 sound \xFA F3 robot voice \xFA F4 creativity",
        "\x18 last question \xFA Esc quit \xFA CLS clears",
        NULL
    };
    int i;
    chat_win();
    if (wherex() > 1) chat_nl();
    chat_room(9);
    color(C_PANEL); cputs(" HELP "); chat_nl();
    for (i = 0; h[i]; i++) {
        color(C_TEXT); cputs(" "); cputs(h[i]); chat_nl();
    }
    chat_save();
}

/* ---- asking ---- */

static int ans_x0, ans_y0, ans_col;
static int spin, scr_prev;

/* where letter i of the answer is on the screen */
static void ans_pos(int i, int *sx, int *sy)
{
    int per = CHATW - ans_x0;                    /* letters per line */
    *sx = CHAT_L + ans_x0 - 1 + i % per;
    *sy = CHAT_T + ans_y0 - 1 + i / per;
}

/* a scanner sweeps back and forth while TINY reads the question */
static void ui_step(int i, int n)
{
    int k, head, sx, sy, d;
    full();
    head = spin % 18;
    if (head >= 9) head = 17 - head;
    ans_pos(0, &sx, &sy);
    gotoxy(sx, sy);
    for (k = 0; k < 10; k++) {
        d = head - k; if (d < 0) d = -d;
        color(d == 0 ? C_BRIGHT : d == 1 ? C_YOU : d == 2 ? 5 : C_DIM);
        putch(d == 0 ? 219 : d == 1 ? 178 : d == 2 ? 177 : 250);
    }
    color(C_DIM);
    cprintf(" reading %d%%", (int)(100L * (i + 1) / n));
    spin++;
    monitor_live();
    if (i % 3 == 0) tone(2400 + (rand() % 8) * 150, 3);
}

static void ui_letter(int c)
{
    int x, y;
    full();
    if (ans_col == 0) {                          /* erase the scanner */
        ans_pos(0, &x, &y);
        gotoxy(x, y);
        color(C_TEXT);
        cputs("                       ");
    } else {                                     /* last letter stops glowing */
        ans_pos(ans_col - 1, &x, &y);
        gotoxy(x, y);
        color(C_ANSWER);
        putch(scr_prev);
    }
    ans_pos(ans_col, &x, &y);
    if (c != ' ') {                              /* decode flicker */
        gotoxy(x, y);
        color(C_FRAME);
        putch(33 + rand() % 90);
        if (!dump) delay(10);
    }
    gotoxy(x, y);
    color(C_GLOW);
    putch(c);
    scr_prev = c;
    ans_col++;
    if (heat_n < 18)
        heat[heat_n++] = (int)(last_conf * 1000.0f);
    else {
        int k;
        for (k = 0; k < 17; k++) heat[k] = heat[k + 1];
        heat[17] = (int)(last_conf * 1000.0f);
    }
    monitor_live();
    if (!voice_on) tone(900 + (c % 16) * 70, 6);
}

static void speak(const char *a)
{
    int i, j, k, sx, sy, n = (int)strlen(a);
    unsigned shift;
    full();
    for (i = 0; i < n; i = j) {
        for (j = i; j < n && a[j] != ' '; j++) ;   /* one word: i..j-1 */
        for (; j < n && a[j] == ' '; j++) ;
        color(C_SPEAK);
        for (k = i; k < j && a[k] != ' '; k++) {
            ans_pos(k, &sx, &sy);
            gotoxy(sx, sy);
            putch(a[k]);
        }
        shift = (unsigned)(115 - 30L * i / (n + 1));
        for (k = i; k < j; k++) {
            if (kbhit()) { shift = 0; break; }
            say_letter(a[k], shift);
        }
        color(C_ANSWER);
        for (k = i; k < j && a[k] != ' '; k++) {
            ans_pos(k, &sx, &sy);
            gotoxy(sx, sy);
            putch(a[k]);
        }
        if (shift == 0) break;                   /* a key stops the voice */
    }
}

static void ask(const char *q)
{
    static char out[CTX + 1];
    char info[40];
    long tenths;
    int letters, sx, sy;

    chat_win();
    if (wherex() > 1) chat_nl();
    if (wherey() > 1) chat_nl();                 /* empty line between turns */
    chat_room(6);
    color(C_YOU); cputs(" YOU \xAF ");
    chat_text(C_QTEXT, q, 8);
    chat_nl();
    color(C_TINY); cputs("TINY \xAF ");
    ans_x0 = wherex();
    ans_y0 = wherey();
    ans_col = 0;
    heat_n = 0;
    chat_save();
    cursor(0);
    status_bar("thinking...");
    letters = think(q, out, &tenths, ui_step, ui_letter);
    if (letters == 0) { ui_letter('.'); out[0] = '.'; out[1] = 0; letters = 1; }
    ans_pos(ans_col - 1, &sx, &sy);              /* last letter stops glowing */
    gotoxy(sx, sy); color(C_ANSWER); putch(scr_prev);
    speed10 = tenths > 0 ? 100L * letters / tenths : 0;
    sprintf(info, "%d ltr %ld.%lds", letters, tenths / 10, tenths % 10);
    status_bar(info);
    monitor_live();
    if (sound_on && voice_on) {
        tone(1200, 8);
        speak(out);
    } else
        snd_ready();
    chat_x = 1;
    chat_y = sy - CHAT_T + 2;
    chat_win();
    chat_save();
    title_bar();
    cursor(1);
}

/* ---- typing ---- */

#define K_ESC   27
#define K_ENTER 13
#define K_BS    8
#define K_F1    (256 + 59)
#define K_F2    (256 + 60)
#define K_F3    (256 + 61)
#define K_F4    (256 + 62)
#define K_UP    (256 + 72)

static int key(void)
{
    int c = getch();
    if (c == 0) c = 256 + getch();
    return c;
}

static void draw_input(const char *buf, int n)
{
    int w = 54;                                  /* visible part of the line */
    full();
    gotoxy(5, IN_Y);
    color(C_BRIGHT);
    cputs(n > w ? buf + n - w : buf);
    color(C_TEXT);
    hline(5 + (n > w ? w : n), IN_Y, 55 - (n > w ? w : n), ' ');
    gotoxy(5 + (n > w ? w : n), IN_Y);
}

/* read a line; returns -1 for Esc */
static int read_line(char *buf)
{
    int n = 0, c;
    buf[0] = 0;
    draw_input(buf, 0);
    for (;;) {
        c = key();
        if (c == K_ENTER) return n;
        if (c == K_ESC) return -1;
        if (c == K_BS) {
            if (n > 0) { buf[--n] = 0; snd_click(); }
        } else if (c == K_UP) {
            strcpy(buf, last_q);
            n = (int)strlen(buf);
        } else if (c == K_F1) {
            show_help();
        } else if (c == K_F2) {
            sound_on = !sound_on;
            snd_click();
        } else if (c == K_F3) {
            voice_on = !voice_on;
            snd_click();
        } else if (c == K_F4) {
            creativity = (creativity + 1) % 10;
            snd_click();
            monitor_live();
        } else if (c >= 32 && c <= 126) {
            if (n < MAXQ) { buf[n++] = (char)c; buf[n] = 0; snd_click(); }
            else snd_error();
        }
        status_bar(NULL);
        draw_input(buf, n);
    }
}

/* ---- demo mode ---- */

static const char *demo_q[] = {
    "what is the capital of estonia", "is a whale a fish", "what is 7 times 8",
    "which countries border estonia", "spell computer", "what is the symbol for gold",
    "how do you say thank you in spanish", "what is a group of lions called",
    "what comes after 199", "what time is it", "tell me a joke",
    "name the continents", NULL
};

static void demo_type(const char *q)
{
    char buf[MAXQ + 1];
    int n;
    for (n = 0; q[n]; n++) {
        buf[n] = q[n];
        buf[n + 1] = 0;
        draw_input(buf, n + 1);
        snd_click();
        if (!dump) delay(45 + rand() % 50);
    }
    if (!dump) delay(250);
    draw_input("", 0);
}

static void restore_screen(void)
{
    nosound();
    full();
    if (vga && neon) textmode(C80);             /* resets the colours */
    textattr(7);
    clrscr();
    cursor(1);
}

static int ui_main(void)
{
    static char line[MAXQ + 1], q[MAXQ + 1];
    struct text_info ti;
    int i, n;

    gettextinfo(&ti);
    if (ti.currmode == MONO || ti.currmode == BW80 || ti.currmode == BW40) mono = 1;
    if (ti.currmode != MONO && ti.currmode != C80 && ti.currmode != BW80)
        textmode(mono ? BW80 : C80);
    vga = !mono && has_vga();
    if (vga && neon) neon_palette();
    on_fail = restore_screen;
    if (dump) sndlog = fopen("SOUND.LOG", "w");
    boot();
    if (!demo && !dump) {
        put_at(29, boot_y + 3, C_DIM, "press any key to begin");
        while (!kbhit()) ;
        if (key() == K_ESC) { restore_screen(); return 0; }
    }
    sweep(300, 1400, 120);
    frame();
    cursor(1);
    chat_win();
    color(C_DIM);
    cputs("Hello! I am TINY, a neural network in your computer.");
    chat_nl();
    cputs("Ask about countries, animals, space, words or sums.");
    chat_nl();
    chat_save();
    snd_ready();

    if (demo || dump) {
        for (i = 0; demo_q[i]; i++) {
            if (kbhit()) { key(); break; }
            demo_type(demo_q[i]);
            ask(demo_q[i]);
            if (dump && !dumpall && i == 3) break;
            if (!dump) delay(1500);
        }
        if (dump) {
            dump_screen("SCREEN.DMP");
            if (sndlog) fclose(sndlog);
            restore_screen();
            return 0;
        }
    }
    for (;;) {
        n = read_line(line);
        if (n < 0) break;
        draw_input("", 0);
        if (clean(line, q) == 0) continue;
        if (is_word(q, "quit") || is_word(q, "exit")) break;
        if (is_word(q, "cls")) {
            frame();
            chat_x = chat_y = 1;
            continue;
        }
        if (is_word(q, "help")) { show_help(); continue; }
        strcpy(last_q, q);
        ask(q);
    }
    status_bar("goodbye");
    snd_bye();
    restore_screen();
    printf("TINY: goodbye!\n");
    return 0;
}
#endif

/* PORT: if TINY.BIN is not in the current directory, look next to the program. */
static const char *find_model(const char *argv0)
{
    static char path[1024];
    FILE *fp = fopen(model_path, "rb");
    const char *slash;
    size_t n;

    if (fp != NULL) {
        fclose(fp);
        return model_path;
    }
    slash = strrchr(argv0, '/');
    if (slash == NULL || strcmp(model_path, "TINY.BIN") != 0)
        return model_path;
    n = (size_t)(slash - argv0) + 1;
    if (n + strlen(model_path) + 1 > sizeof(path))
        return model_path;
    memcpy(path, argv0, n);
    strcpy(path + n, model_path);
    fp = fopen(path, "rb");
    if (fp == NULL)
        return model_path;
    fclose(fp);
    return path;
}

#ifndef __TURBOC__
/* ---- ANSI "neural monitor" (Linux / macOS terminals) -------------------
   Chat on the left of the screen's top half, live network internals under it:
   how busy each layer is (relative to its own running peak), how sure the
   network is of each letter it writes, and speed.  Needs a 256-colour ANSI
   terminal, at least 80x24.  Use -p for plain text, or set NO_COLOR for no colour. */
#define HIST 6
static char u_q[HIST][MAXQ + 1], u_a[HIST][MAXCTX + 1];
static int u_n, u_len, u_color = 1;
static unsigned char u_heat[MAXCTX];
static float u_max[MAXL], u_cur[MAXL];
static char u_ans[MAXCTX + 1];
static const char *u_asking;
static char u_buf[16384];
static int u_pos;
static long u_tenths, u_letters;

static void u_put(const char *fmt, ...)
{
    va_list ap;
    int n;
    if (u_pos > (int)sizeof(u_buf) - 512) return;
    va_start(ap, fmt);
    n = vsnprintf(u_buf + u_pos, sizeof(u_buf) - u_pos, fmt, ap);
    va_end(ap);
    if (n > 0) u_pos += n;
}
static void u_fg(int c)  { if (u_color) u_put("\033[38;5;%dm", c); }
static void u_off(void)  { if (u_color) u_put("\033[0m"); }

static int u_ramp(int v)             /* 0..1000 -> colour: blue, cyan, green, yellow, red */
{
    static const int r[] = {19, 27, 39, 48, 82, 190, 220, 208, 196};
    int i = v * 8 / 1000;
    return r[i < 0 ? 0 : i > 8 ? 8 : i];
}

static void u_bar(int v, int w)      /* v 0..1000 */
{
    int i, on = v * w / 1000;
    u_fg(u_ramp(v));
    for (i = 0; i < w; i++) u_put(i < on ? "\xe2\x96\x88" : "\xe2\x96\x91");
    u_off();
}

static void u_draw(int prompt)
{
    int l, i, k;
    u_pos = 0;
    u_put("\033[H");
    u_fg(51); u_put("\033[1m TINY 2 "); u_off();
    u_fg(244); u_put(" neural monitor   %d layers x %d wide, %d heads   creativity %d   model %s\033[K\n", L, D, H, creativity, model_path); u_off();
    u_fg(238); u_put(" ------------------------------------------------------------------------------\033[K\n"); u_off();
    u_fg(244); u_put(" conversation\033[K\n"); u_off();
    for (k = 0; k < HIST; k++) {
        i = u_n - HIST + k;
        if (i < 0) { u_put("\033[K\n\033[K\n"); continue; }
        i %= HIST;
        u_fg(75);  u_put("  you  "); u_off(); u_put("%.68s\033[K\n", u_q[i]);
        u_fg(114); u_put("  tiny "); u_off(); u_put("%.68s\033[K\n", u_a[i]);
    }
    u_fg(238); u_put(" ------------------------------------------------------------------------------\033[K\n"); u_off();
    u_fg(244); u_put(" layer activity (share of middle units firing, vs. that layer's own peak)\033[K\n"); u_off();
    for (l = 0; l < L; l++) {
        int v = u_max[l] > 0 ? (int)(1000.0f * u_cur[l] / u_max[l]) : 0;
        u_put("  L%d ", l + 1); u_bar(v, 40); u_put(" %3d%%  (%2d%% raw)\033[K\n", v / 10, (int)(u_cur[l] * 100));
    }
    u_fg(244); u_put(" confidence in each letter written (blue = guessing, red = certain)\033[K\n"); u_off();
    u_put("  ");
    for (i = 0; i < u_len && i < 76; i++) {
        u_fg(u_ramp(u_heat[i] * 1000 / 255)); u_put("%c", u_ans[i]); u_off();
    }
    u_put("\033[K\n  ");
    for (i = 0; i < u_len && i < 76; i++) {
        u_fg(u_ramp(u_heat[i] * 1000 / 255)); u_put("%s", u_heat[i] > 204 ? "\xe2\x96\x88" : u_heat[i] > 128 ? "\xe2\x96\x84" : "\xe2\x96\x81"); u_off();
    }
    u_put("\033[K\n");
    u_fg(244);
    if (u_tenths >= 0 && u_letters > 0) {
        if (u_tenths > 0) u_put(" last answer: %ld letters in %ld.%ld s  (%ld letters/s)\033[K\n", u_letters, u_tenths / 10, u_tenths % 10, u_letters * 10 / u_tenths);
        else u_put(" last answer: %ld letters in under 0.1 s\033[K\n", u_letters);
    }
    else
        u_put(" ready\033[K\n");
    u_off();
    if (prompt) { u_fg(220); u_put(" ask (QUIT to leave) > "); u_off(); u_put("\033[K"); }
    else u_put("\033[J");
    fwrite(u_buf, 1, (size_t)u_pos, stdout);
    fflush(stdout);
}

static void u_snapshot(void)
{
    int l;
    for (l = 0; l < L; l++) {
        u_cur[l] = layer_act[l];
        if (layer_act[l] > u_max[l]) u_max[l] = layer_act[l];
    }
}
static void u_on_step(int i, int n) { (void)i; (void)n; u_snapshot(); u_draw(0); }
static void u_on_letter(int c)
{
    if (u_len < CTX - 1) {
        u_ans[u_len] = (char)c;
        u_heat[u_len] = (unsigned char)(last_conf * 255.0f);
        u_ans[++u_len] = 0;
    }
    u_snapshot();
    u_draw(0);
}

static int ansi_main(void)
{
    static char line[MAXCTX + 2], q[MAXQ + 1], out[MAXCTX + 1];
    int i;
    if (getenv("NO_COLOR")) u_color = 0;
    load_model(model_path);
    alloc_memory();
    u_tenths = -1;
    printf("\033[2J\033[?25h");
    for (;;) {
        u_draw(1);
        if (fgets(line, sizeof(line), stdin) == NULL) break;
        if (clean(line, q) == 0) continue;
        if (is_word(q, "quit") || is_word(q, "exit")) break;
        i = u_n % HIST;
        strcpy(u_q[i], q);
        u_len = 0; u_ans[0] = 0; u_asking = q;
        u_letters = think(q, out, &u_tenths, u_on_step, u_on_letter);
        strcpy(u_a[i], out);
        u_n++;
        u_draw(0);
    }
    printf("\033[0m\nGoodbye!\n");
    return 0;
}
#endif

#ifndef __TURBOC__
/* ---- surprise scoring (protocol monitor mode) --------------------------
   Reads lines from stdin and, for each, measures how unexpected the network
   finds it: every symbol is scored as -log2 P(symbol | everything before),
   starting from a line-start marker and ending with the line end.  Output:
     mean_bits <TAB> max_bits <TAB> symbols <TAB> line
   -sv also prints a row under each line with each symbol's bits (0-9, 9 = 9+).
   Low = looks like what the model was trained on.  High = unusual. */
static int score_main(int verbose)
{
    static char buf[MAXCTX * 4 + 4];
    static int t[MAXCTX + 2];
    static char digits[MAXCTX + 8];
    load_model(model_path);
    alloc_memory();
    while (fgets(buf, sizeof(buf), stdin)) {
        int n = 0, i, p, trunc = 0, len = (int)strlen(buf);
        double sum = 0.0, mx = 0.0;
        while (len > 0 && (buf[len - 1] == '\n' || buf[len - 1] == '\r')) buf[--len] = 0;
        t[n++] = 1;
        for (i = 0; i < len; i++) {
            unsigned char c = (unsigned char)buf[i];
            if (!byte_mode && (c < 32 || c > 126)) c = '?';
            if (n >= CTX - 1) { trunc = 1; break; }
            t[n++] = tok_of(c);
        }
        t[n++] = 1;                                   /* line end */
        for (p = 0; p + 1 < n; p++) {
            double big, lse = 0.0, bits;
            int k;
            step(t[p], p, score);
            big = score[0];
            for (k = 1; k < VOCAB; k++) if (score[k] > big) big = score[k];
            for (k = 0; k < VOCAB; k++) lse += exp((double)score[k] - big);
            bits = (log(lse) + big - (double)score[t[p + 1]]) / 0.69314718056;
            if (bits < 0.0) bits = 0.0;
            sum += bits;
            if (bits > mx) mx = bits;
            digits[p] = (char)('0' + (bits >= 9.0 ? 9 : (int)(bits + 0.5)));
        }
        printf("%.3f\t%.2f\t%d%s\t%s\n", sum / (n - 1), mx, n - 1, trunc ? "+" : "", buf);
        if (verbose) {
            digits[n - 1] = 0;
            printf("\t\t\t%s\n", digits + 0);   /* first digit is the first symbol, last is the line end */
        }
    }
    return 0;
}

/* PORT v3.1: candidate scoring for routers. Input line: question TAB cand1 TAB cand2 ...
   Output line: bits(cand1|question) TAB bits(cand2|question) ...  (-log2 P of the candidate text plus its end mark).
   Same prompt shape the trainer uses: question, separator, answer, separator. */
static int cand_main(void)
{
    static char buf[MAXCTX * 4 + 4];
    load_model(model_path);
    alloc_memory();
    while (fgets(buf, sizeof(buf), stdin)) {
        char *fld[64];
        int nf = 0, len = (int)strlen(buf), f;
        while (len > 0 && (buf[len - 1] == '\n' || buf[len - 1] == '\r')) buf[--len] = 0;
        fld[nf++] = buf;
        for (f = 0; f < len && nf < 64; f++)
            if (buf[f] == '\t') { buf[f] = 0; fld[nf++] = buf + f + 1; }
        {   /* bits per character of the question itself (first char has no context and is skipped) */
            int p = 0, i, k;
            double qb = 0.0;
            for (i = 0; fld[0][i] && p < CTX - 2; i++) {
                int tk = tok_of((unsigned char)fld[0][i]);
                if (p > 0) {
                    double big = score[0], lse = 0.0;
                    for (k = 1; k < VOCAB; k++) if (score[k] > big) big = score[k];
                    for (k = 0; k < VOCAB; k++) lse += exp((double)score[k] - big);
                    qb += (log(lse) + big - (double)score[tk]) / 0.69314718056;
                }
                step(tk, p++, score);
            }
            printf("%.3f\t", i > 1 ? qb / (i - 1) : 0.0);
        }
        for (f = 1; f < nf; f++) {
            int p = 0, i, k, ok = 1;
            double bits = 0.0;
            for (i = 0; fld[0][i]; i++) {
                if (p >= CTX - 2) { ok = 0; break; }
                step(tok_of((unsigned char)fld[0][i]), p++, score);
            }
            if (ok) step(1, p++, score);
            for (i = 0; ok; i++) {
                int tk = fld[f][i] ? tok_of((unsigned char)fld[f][i]) : 1;
                double big = score[0], lse = 0.0;
                for (k = 1; k < VOCAB; k++) if (score[k] > big) big = score[k];
                for (k = 0; k < VOCAB; k++) lse += exp((double)score[k] - big);
                bits += (log(lse) + big - (double)score[tk]) / 0.69314718056;
                if (!fld[f][i]) break;
                if (p >= CTX - 1) { ok = 0; break; }
                step(tk, p++, score);
            }
            printf("%s%.3f", f > 1 ? "\t" : "", ok ? bits : 99.0);
        }
        printf("\n");
        fflush(stdout);
    }
    return 0;
}
#endif

int main(int argc, char **argv)
{
    int i, plain = 0, scoring = 0, user_model = 0;

    for (i = 1; i < argc; i++) {
        if ((is_word(argv[i], "-m") || is_word(argv[i], "--model")) && i + 1 < argc)
            { model_path = argv[++i]; user_model = 1; }
        else if (argv[i][0] >= '0' && argv[i][0] <= '9')
            creativity = argv[i][0] - '0';
        else if (is_word(argv[i], "/p") || is_word(argv[i], "-p"))
            plain = 1;
        else if (is_word(argv[i], "-s"))
            scoring = 1;
        else if (is_word(argv[i], "-sv"))
            scoring = 2;
        else if (is_word(argv[i], "-c"))
            scoring = 3;
#ifdef __TURBOC__
        else if (is_word(argv[i], "/demo") || is_word(argv[i], "-demo"))
            demo = 1;
        else if (is_word(argv[i], "/dump"))
            dump = 1;
        else if (is_word(argv[i], "/dumpall"))
            dump = dumpall = 1;
        else if (is_word(argv[i], "/mono") || is_word(argv[i], "-mono"))
            mono = 1;
        else if (is_word(argv[i], "/quiet") || is_word(argv[i], "-quiet"))
            sound_on = 0;
        else if (is_word(argv[i], "/classic") || is_word(argv[i], "-classic"))
            neon = 0;
#endif
    }
    srand((unsigned)time(NULL));
#ifdef EMBED_MODEL
    embedded_ok = !user_model;
    if (!user_model) model_path = "(built-in)";
    (void)find_model;
#else
    (void)user_model;
    model_path = find_model(argv[0]);
#endif
#ifndef __TURBOC__
    if (scoring == 3) return cand_main();
    if (scoring) return score_main(scoring == 2);
#else
    (void)scoring;
#endif
#ifdef __TURBOC__
    if (!plain && isatty(0) && isatty(1))
        return ui_main();
#else
    if (!plain && isatty(0) && isatty(1))
        return ansi_main();
#endif
    return plain_main();
}
