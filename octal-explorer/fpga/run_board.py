#!/usr/bin/env python3
"""Drive the folded Officers core on the Nexys A7 over its USB-UART, check against octal.

    run_board.py [--port /dev/ttyUSB1] [--n0 50000] [--stream 100000] [--crc 10000000]
    run_board.py --no-check [--total 1e10] [--block 1e9] [--n0 50000] [--fresh] [--state FILE]

1. 'I': read fold, clock, history depth.
2. 'L': preload G(n0 - preload .. n0-1) (computed with octal --rare).
3. 'S': stream --stream values back and compare each with octal.
4. 'C': run --crc further values at full speed, then compare the CRC-32 (zlib, values as
   u16 little-endian), the last value and the block maximum (value and first position)
   with octal; report the measured rate.
5. 'D': dump the history and compare it with octal; run --resume-test values further,
   then reload the dump ('L') and run them again: both CRCs must match octal.
6. Period search ('K', 'H'; boards without it are skipped): the board's window
   fingerprint must equal the one computed here, after the load and after the dump;
   then 'K' at a window W, reload the window one heap earlier and compute one value:
   the board must report a hit with period 1.

--no-check: long runs without octal (only the preload comes from octal).  After the
preload, 'C' commands of --block values each run until --total values are done
(0 = until Ctrl-C), printing n, the CRC, last value and maximum of each block, the
minimum and maximum of its last DEPTH values (the dump: a sample of the block) and the
rate, and a line for each new overall maximum with the heap where it first occurs.
The board's state (next n, its history from 'D', the maximum so far and where it
first occurs, and a table of all blocks: end n, minimum and maximum of the dump) is
saved to --state (default build/board-state.bin, 41 KB + 12 bytes per block) after
every block and when the run ends.  An older state file (OFC2, no table) still loads:
the blocks before its n are entered as --n0 + i * --block with min = max = 0, and the
run continues from its n.  Ctrl-C stops after the block in flight (at most
one block, 40 s for 1e9); a second Ctrl-C aborts without saving.  The next run
continues from the state file, so a long run can be stopped and restarted any time
and can go on past where octal can produce the preload; --fresh starts again from
--n0 with the octal preload, and --resume FILE starts from another state file.
--checkpoint DIR also keeps a copy per block (DIR/ckpt-<n>.bin).

Period search (--no-check, boards with 'K'/'H'): the board fingerprints its history
window, the last DEPTH values, which determine the whole continuation (window_fp.sv).
At the start of a session the current window becomes the checkpoint n_c ('K'); when
n reaches 2 n_c the checkpoint moves to n (Brent), so any period is found once the
preperiod is below a checkpoint.  After every block the board's fingerprint is
compared with the one computed here from the dump (exit 4 if they differ: a hardware
fault).  On a hit with period p the run dumps the window W(n), runs p more values and
compares W(n + p) with it value by value: equal -> the speculated sequence is periodic
(printed, state saved, exit 5); different -> a fingerprint collision (printed; a new
checkpoint is set).  A period of the *speculated* values is a candidate: it becomes a
theorem only with the values verified (octal --rare) and the periodicity theorem.
The 7-segment display shows the highest nim-value so far.  The values are the
speculation (no new rare values), which Grossman's computation confirms up to 1.4e14.
Demodulation (--demod: always; --demod-cycle A:B: A days without, B days with, repeating,
counted in blocks from --demod-anchor; --demod-from N: always from heap N on, overriding
the cycle, with a new record file every --demod-file-values values counted from N; while
the disk of build/demod has less than --demod-min-free bytes free, the oldest record files
are deleted (never the one being written; user, 2026-12-23), and only if none is left the
demodulation goes off until there is room; bitstreams with 'Z' only, probed first with the
harmless 'Z' off -- an older bitstream would run a real 'Z' payload's bytes as commands,
e.g. a stray 'C' or 'L'): when it switches on (at a block boundary) the
board gets 12 frequency words and the phases for its next heap (demod_model.py); every
sub-block of 2^18 computed values then gives a record of complex sums per channel, sent
inside the 'C' replies.  The records go to build/demod/demod-<n0>.bin (header and raw
records, see demod_model.read_records()).  In check mode the board's records are compared
with demod_model.sums() over octal's values (--demod-test values, with --demod).
Protocol: see nexys_a7_top.sv.  Needs read/write access to the port (group dialout).
One process at a time: open_port() takes an exclusive flock on the port (released by the
kernel when the process ends, however it ends; TIOCEXCL is not used because it can outlive
the process on the tty and lock out the service).  If another process holds it, the run exits with 6 before sending or flushing anything (a second
opener's flush and reads used to take bytes out of the running session's stream:
2026-12-12, a manual service start 4 s into a block ended the demodulation day).
"""
import argparse
import errno
import fcntl
import os
import re
import shutil
import signal
import struct
import subprocess
import sys
import termios
import time
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import demod_model as dmm  # noqa: E402

DEMOD_DIR = os.path.join(HERE, "build", "demod")
Z_REC = 4 + 1 + dmm.NCH * 28            # a 'z' record after its tag: seq flags sums


# state / checkpoint file (OFC3): magic, next heap n, depth, maximum so far and the heap
# where it first occurs, number of blocks; then G(n-depth .. n-1) as u16 LE; then per
# block: end n (u64, the next heap after it), minimum and maximum of G(n-depth .. n-1),
# the block's last values (u16 each).  OFC2 is the same without the block count and
# the table (read only).
CK_MAGIC = b"OFC3"
CK_HEAD = "<4sQIHQQ"
CK_MAGIC2 = b"OFC2"
CK_HEAD2 = "<4sQIHQ"
CK_BATCH = "<QHH"
STATE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "build", "board-state.bin")

# 'C' reply: tag crc cycles last err max at
C_FMT = "<cIQHBHI"
C_LEN = struct.calcsize(C_FMT)

# period search: 'H' reply: tag fp chk since flags hit_at (flags: bit 0 hit, bit 1 checkpoint set)
H_FMT = "<cQQQBQ"
H_LEN = struct.calcsize(H_FMT)
FP_PLOW = 0x1028ecf30eb3f40d                     # P = x^64 + FP_PLOW, as in window_fp.sv
M64 = (1 << 64) - 1


def window_fp(win):
    """Fingerprint of a window (oldest first), as window_fp.sv computes it:
    sum of G(n-1-j)(x) x^(9j) mod P over GF(2), Horner from the oldest value."""
    h = 0
    for v in win:
        for _ in range(9):
            h = ((h << 1) & M64) ^ (FP_PLOW if h >> 63 else 0)
        h ^= v
    return h


PORT_BUSY = 6                                   # exit status: another process has the port


def open_port(path, baud=2_000_000):
    """Open the board's serial port, exclusively: a second process that opens it would
    flush and read the running session's bytes.  Exit PORT_BUSY if it is in use."""
    try:
        fd = os.open(path, os.O_RDWR | os.O_NOCTTY)
    except OSError as e:
        if e.errno == errno.EBUSY:               # someone else set TIOCEXCL on it
            print(f"{path}: in use by another process (exclusive); not touching it", file=sys.stderr)
            sys.exit(PORT_BUSY)
        raise
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        print(f"{path}: in use by another process (locked); not touching it", file=sys.stderr)
        sys.exit(PORT_BUSY)
    a = termios.tcgetattr(fd)
    speed = getattr(termios, f"B{baud}")
    a[0] = 0                                    # iflag: raw
    a[1] = 0                                    # oflag
    a[2] = termios.CS8 | termios.CREAD | termios.CLOCAL
    a[3] = 0                                    # lflag
    a[4] = a[5] = speed
    a[6][termios.VMIN] = 0
    a[6][termios.VTIME] = 1                     # 0.1 s read timeout
    termios.tcsetattr(fd, termios.TCSANOW, a)
    termios.tcflush(fd, termios.TCIOFLUSH)
    return fd


def read_exact(fd, n, timeout):
    buf = bytearray()
    end = time.time() + timeout
    while len(buf) < n:
        chunk = os.read(fd, min(65536, n - len(buf)))
        if chunk:
            buf += chunk
            end = time.time() + timeout         # timeout = silence, not total
        elif time.time() > end:
            raise TimeoutError(f"got {len(buf)} of {n} bytes")
    return bytes(buf)


def octal_values(n):
    out = subprocess.run([os.path.join(HERE, "..", "octal"), ".6", "-n", str(n), "-p", "--rare", "-q"],
                         check=True, capture_output=True, text=True).stdout
    return [int(t) for t in re.findall(r"\d+", out)]


def load(fd, vals):
    """'L': vals are G(n-len .. n-1); the board keeps the last depth of them."""
    os.write(fd, b"L" + struct.pack("<I", len(vals)) + struct.pack(f"<{len(vals)}H", *vals))
    assert read_exact(fd, 1, 5) == b"l"


def set_display_max(fd, g):
    """'M': show the run's maximum on the 7-segment display (an 'L' clears it)."""
    os.write(fd, b"M" + struct.pack("<I", g))
    try:
        ok = read_exact(fd, 1, 2) == b"m"
    except TimeoutError:
        ok = False
    if not ok:
        print("note: the board has no 'M' (older bitstream); its display shows the window's maximum")


def run_block(fd, k, on_record=None):
    """'C' k: (crc, cycles, last, err, max, at).  Demodulation records ('z') that come
    before the 'c' go to on_record(raw bytes after the tag)."""
    os.write(fd, b"C" + struct.pack("<I", k))
    while True:
        tag = read_exact(fd, 1, 60 + k / 1e6)
        if tag == b"z":
            raw = read_exact(fd, Z_REC, 5)
            if on_record:
                on_record(raw)
            continue
        r = tag + read_exact(fd, C_LEN - 1, 5)
        break
    tag, *rest = struct.unpack(C_FMT, r)
    assert tag == b"c", r
    return rest


def demod_config(fd, n, words, hlog=18):
    """'Z': demodulate from heap n (the board's next computed value) at the frequency
    words; True if the board has 'Z'."""
    msg = b"Z" + struct.pack("<I", n % (1 << hlog))
    for w in words:
        p = dmm.phase0(n, w)
        msg += w.to_bytes(6, "little") + p.to_bytes(6, "little")
    os.write(fd, msg)
    try:
        return read_exact(fd, 1, 2) == b"y"
    except TimeoutError:
        return False


def demod_off(fd):
    """'Z' with j0 = 0xFFFFFFFF: no more records.  True if the board has 'Z' (it answers 'y').
    Also the safe probe for 'Z': a bitstream without it returns to IDLE on the unknown 'Z'
    and on each payload byte (0xFF, 0x00: no command), so it is harmless there -- unlike
    demod_config(), whose payload bytes an older bitstream would run as commands."""
    os.write(fd, b"Z" + struct.pack("<I", 0xFFFFFFFF) + bytes(12 * dmm.NCH))
    try:
        return read_exact(fd, 1, 2) == b"y"
    except TimeoutError:
        return False


def demod_cycle_arg(v):
    """'A:B' -> (A, B), A >= 0, B >= 1."""
    a, b = (int(x) for x in v.split(":"))
    if a < 0 or b < 1:
        raise argparse.ArgumentTypeError(f"{v}: need A:B with A >= 0, B >= 1")
    return a, b


def demod_due(args, n):
    """Is the block that starts at heap n demodulated?  --demod: always.  --demod-cycle A:B:
    from --demod-anchor on, A days without and B days with demodulation, repeating; a day is
    --day-blocks blocks, counted in heaps, so the cycle survives restarts and downtime."""
    if args.demod:
        return True
    if args.demod_from and n >= args.demod_from:
        return True
    if not args.demod_cycle or n < args.demod_anchor:
        return False
    a, b = args.demod_cycle
    return (n - args.demod_anchor) // (args.day_blocks * int(args.block)) % (a + b) >= a


def demod_segment(args, n):
    """The record file a demodulated block at heap n belongs to: from --demod-from on, one per
    --demod-file-values values (counted from --demod-from); before that None, i.e. one file
    per demodulation session or day as before."""
    if args.demod_from and n >= args.demod_from:
        return (n - args.demod_from) // int(args.demod_file_values)
    return None


def disk_free(path):
    os.makedirs(path, exist_ok=True)
    return shutil.disk_usage(path).free


def make_room(min_free, keep):
    """Delete the oldest record files build/demod/demod-<n>.bin (by n) until min_free bytes are
    free; never the file keep (the one being written).  True if there is enough room."""
    while disk_free(DEMOD_DIR) < min_free:
        old = sorted((int(m.group(1)), f) for f in os.listdir(DEMOD_DIR)
                     if (m := re.fullmatch(r"demod-(\d+)\.bin", f))
                     and os.path.join(DEMOD_DIR, f) != keep)
        if not old:
            return False
        path = os.path.join(DEMOD_DIR, old[0][1])
        size = os.path.getsize(path)
        os.remove(path)
        print(f"demodulation: deleted the oldest record file {path} ({size:,} bytes) for room", flush=True)
    return True


class DemodSession:
    """Demodulation from heap n on: configures the board, appends its records to
    build/demod/demod-<n>.bin (one file per demodulation day, or per session within one)."""

    def __init__(self, fd, n, words):
        self.fd, self.n0, self.recs = fd, n, 0
        if not demod_config(fd, n, words):
            raise RuntimeError("the board did not acknowledge 'Z'")
        os.makedirs(DEMOD_DIR, exist_ok=True)
        self.path = os.path.join(DEMOD_DIR, f"demod-{n}.bin")
        self.f = open(self.path, "ab")
        if self.f.tell() == 0:
            self.f.write(dmm.file_header(n, n % (1 << 18), 18, words))
        print(f"demodulation on: {len(words)} channels from n = {n:,}, records to {self.path}", flush=True)

    def record(self, raw):
        self.f.write(raw)
        self.recs += 1

    def close(self, n):
        demod_off(self.fd)
        self.f.close()
        print(f"demodulation off at n = {n:,}: {self.recs:,} records from n = {self.n0:,} "
              f"in {self.path}", flush=True)


def parse_record(raw):
    """(seq, flags, [(s1re, s1im, s2re, s2im)] per channel)."""
    seq, flags = struct.unpack_from("<IB", raw)
    out, off = [], 5
    for _ in range(dmm.NCH):
        a = int.from_bytes(raw[off:off + 6], "little", signed=True)
        b = int.from_bytes(raw[off + 6:off + 12], "little", signed=True)
        c = int.from_bytes(raw[off + 12:off + 20], "little", signed=True)
        d = int.from_bytes(raw[off + 20:off + 28], "little", signed=True)
        out.append((a, b, c, d))
        off += 28
    return seq, flags, out


def period_status(fd, timeout=2):
    """'H': dict fp, chk, since, hit, chk_set, hit_at; None if the board has no 'H'."""
    os.write(fd, b"H")
    try:
        r = read_exact(fd, H_LEN, timeout)
    except TimeoutError:
        return None
    tag, fp, chk, since, flags, hit_at = struct.unpack(H_FMT, r)
    assert tag == b"h", r
    return dict(fp=fp, chk=chk, since=since, hit=bool(flags & 1), chk_set=bool(flags & 2), hit_at=hit_at)


def latch(fd):
    """'K': the current window becomes the checkpoint; returns its fingerprint."""
    os.write(fd, b"K")
    r = read_exact(fd, 9, 2)
    assert r[:1] == b"k", r
    return struct.unpack("<Q", r[1:])[0]


def dump(fd, depth):
    """'D': the history G(n-depth .. n-1), oldest first."""
    os.write(fd, b"D")
    r = read_exact(fd, 2 * depth + 1, 5)
    assert r[-1:] == b"d", r[-8:]
    return list(struct.unpack(f"<{depth}H", r[:-1]))


def save_checkpoint(path, n, hist, gmax=0, gmax_n=0, batches=()):
    """batches: (end n, min, max of the history at the end) per block."""
    tmp = path + ".tmp"
    with open(tmp, "wb") as f:
        f.write(struct.pack(CK_HEAD, CK_MAGIC, n, len(hist), gmax, gmax_n, len(batches))
                + struct.pack(f"<{len(hist)}H", *hist)
                + b"".join(struct.pack(CK_BATCH, *b) for b in batches))
    os.replace(tmp, path)


def read_checkpoint(path, n0=50000, block=10**9):
    """(n, hist, gmax, gmax_n, batches).  An OFC2 file has no block table: its blocks
    are taken as n0 + i * block up to n (the last one shorter if need be), with
    min = max = 0."""
    with open(path, "rb") as f:
        data = f.read()
    magic = data[:4]
    if magic == CK_MAGIC:
        _, n, depth, gmax, gmax_n, nb = struct.unpack_from(CK_HEAD, data)
        off = struct.calcsize(CK_HEAD)
    elif magic == CK_MAGIC2:
        _, n, depth, gmax, gmax_n = struct.unpack_from(CK_HEAD2, data)
        off, nb = struct.calcsize(CK_HEAD2), None
    else:
        sys.exit(f"{path}: not a state file")
    hist = list(struct.unpack_from(f"<{depth}H", data, off))
    off += 2 * depth
    if nb is None:
        batches = [(e, 0, 0) for e in range(n0 + block, n + 1, block)]
        if n > n0 and (not batches or batches[-1][0] != n):
            batches.append((n, 0, 0))
    else:
        if len(data) != off + nb * struct.calcsize(CK_BATCH):
            sys.exit(f"{path}: truncated block table")
        batches = list(struct.iter_unpack(CK_BATCH, data[off:]))
    return n, hist, gmax, gmax_n, batches


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--port", default="/dev/ttyUSB1")
    ap.add_argument("--n0", type=int, default=50000)
    ap.add_argument("--stream", type=int, default=100000)
    ap.add_argument("--crc", type=int, default=10_000_000)
    ap.add_argument("--info", action="store_true",
                    help="only ask the board for its parameters; exit 2 if it does not answer")
    ap.add_argument("--resume-test", type=int, default=1_000_000, help="values run after the dump, twice")
    ap.add_argument("--no-check", action="store_true", help="long run without comparing with octal")
    ap.add_argument("--total", type=float, default=0, help="--no-check: values to compute (0 = forever)")
    ap.add_argument("--block", type=float, default=1e9, help="--no-check: values per 'C' command")
    ap.add_argument("--checkpoint", metavar="DIR", help="--no-check: save the history after each block")
    ap.add_argument("--state", default=STATE, help="--no-check: state file, saved after each block and "
                    "at the end, and continued from at the start (default %(default)s)")
    ap.add_argument("--fresh", action="store_true", help="--no-check: ignore the state file, start at --n0")
    ap.add_argument("--resume", metavar="FILE", help="--no-check: start from this state file")
    ap.add_argument("--demod", action="store_true", help="configure the demodulation (bitstreams with 'Z' only; off by default because an older bitstream would run the payload bytes as commands)")
    ap.add_argument("--demod-cycle", type=demod_cycle_arg, metavar="A:B",
                    help="--no-check: A days without, then B days with demodulation, repeating "
                    "(bitstreams with 'Z'; probed safely first)")
    ap.add_argument("--demod-anchor", type=int, default=0,
                    help="--demod-cycle: heap where the first A days start (default %(default)s)")
    ap.add_argument("--demod-from", type=int, default=0,
                    help="--no-check: demodulation always on from this heap on (overrides "
                    "--demod-cycle; 0 = never)")
    ap.add_argument("--demod-file-values", type=float, default=2e12,
                    help="--demod-from: a new record file every this many values, counted from "
                    "--demod-from (default %(default)g; a multiple of --block)")
    ap.add_argument("--demod-min-free", type=float, default=20e9,
                    help="keep this many bytes free on the disk of build/demod by deleting the oldest "
                    "record files (never the current one); demodulation off only if none is left; "
                    "the run itself goes on (default %(default)g)")
    ap.add_argument("--day-blocks", type=int, default=2160,
                    help="--demod-cycle: blocks per day (default %(default)s = 2.16e12 values at 1e9)")
    ap.add_argument("--demod-test", type=int, default=3 * 2**18 + 12345,
                    help="check mode with --demod: values run with the demodulation on (0 = skip)")
    args = ap.parse_args()
    if args.info:
        fd = open_port(args.port)
        try:
            fold, mhz, depth, slots = board_info(fd)
        except (TimeoutError, AssertionError, struct.error):
            print(f"{args.port}: no answer from the board (not programmed, or busy)")
            sys.exit(2)
        print(f"{args.port}: fold {fold}, {mhz} MHz, history {depth}, {slots} slots")
        return
    if args.no_check:
        return long_run(args)

    fd = open_port(args.port)
    os.write(fd, b"I")
    r = read_exact(fd, 10, 2)
    tag, fold, mhz, depth, slots = struct.unpack("<cBHIH", r)
    assert tag == b"I", r
    print(f"board: fold {fold}, {mhz} MHz, history {depth}, {slots} slots "
          f"-> {mhz / fold:.2f} M values/s")
    preload = depth + 2

    total = args.n0 + args.stream + args.crc + args.resume_test + args.demod_test + 1
    t = time.time()
    G = octal_values(total)
    print(f"octal --rare: {total} values in {time.time() - t:.1f} s")
    if args.n0 < max(preload, 20629):
        sys.exit(f"--n0 must be >= {max(preload, 20629)}")

    # load
    t = time.time()
    pre = G[args.n0 - preload:args.n0]
    os.write(fd, b"L" + struct.pack("<I", len(pre)) + b"".join(struct.pack("<H", v) for v in pre))
    assert read_exact(fd, 1, 5) == b"l"
    print(f"loaded {len(pre)} values in {time.time() - t:.2f} s")
    ps = period_status(fd)
    if ps is None:
        print("period search: the board has no 'H' (older bitstream); skipped")
    else:
        ref = window_fp(pre[-depth:])
        print(f"period search: window fingerprint after the load {ps['fp']:016x} (here {ref:016x}) "
              f"-> {'OK' if ps['fp'] == ref else 'MISMATCH'}")
        if ps["fp"] != ref:
            sys.exit(1)

    # stream and compare
    n = args.n0
    if args.stream:
        t = time.time()
        os.write(fd, b"S" + struct.pack("<I", args.stream))
        data = read_exact(fd, 2 * args.stream + 2, 5)
        got = struct.unpack(f"<{args.stream}H", data[:-2])
        assert data[-2:-1] == b"s", data[-2:]
        bad = [i for i, v in enumerate(got) if v != G[n + i]]
        print(f"stream: {args.stream} values from n = {n} in {time.time() - t:.2f} s, "
              f"{len(bad)} mismatches, err = {data[-1]}")
        for i in bad[:10]:
            print(f"  G({n + i}): board {got[i]}, octal {G[n + i]}")
        n += args.stream
        if bad:
            sys.exit(1)

    # full speed with CRC
    if args.crc:
        t = time.time()
        os.write(fd, b"C" + struct.pack("<I", args.crc))
        r = read_exact(fd, C_LEN, 60 + args.crc / 1e6)
        tag, crc, cycles, last, err, bmax, at = struct.unpack(C_FMT, r)
        assert tag == b"c", r
        blk = G[n:n + args.crc]
        ref = zlib.crc32(struct.pack(f"<{args.crc}H", *blk))
        rmax = max(blk)
        ok = (crc == ref and last == blk[-1] and not err and bmax == rmax
              and at == blk.index(rmax))
        print(f"crc run: {args.crc} values from n = {n}: crc {crc:08x} (octal {ref:08x}), "
              f"last {last} (octal {blk[-1]}), max G({n + at}) = {bmax} "
              f"(octal G({n + blk.index(rmax)}) = {rmax}), err = {err} -> {'OK' if ok else 'MISMATCH'}")
        secs = cycles / (mhz * 1e6)
        print(f"  {cycles} cycles = {secs * 1e3:.1f} ms at {mhz} MHz -> "
              f"{args.crc / secs / 1e6:.2f} M values/s (host round trip {time.time() - t:.2f} s)")
        if not ok:
            sys.exit(1)

    # dump, continue, restore
    if args.resume_test:
        n1 = args.n0 + args.stream + args.crc
        k = args.resume_test
        t = time.time()
        hist = dump(fd, depth)
        ok = hist == G[n1 - depth:n1]
        print(f"dump: G({n1 - depth} .. {n1 - 1}) in {time.time() - t:.2f} s: "
              f"{'OK' if ok else 'MISMATCH'}")
        ref = zlib.crc32(struct.pack(f"<{k}H", *G[n1:n1 + k]))
        crc_a = run_block(fd, k)[0]
        load(fd, hist[:2] + hist)
        crc_b = run_block(fd, k)[0]
        ok2 = crc_a == ref and crc_b == ref
        print(f"resume: {k} values from n = {n1}: after the dump {crc_a:08x}, after reloading it "
              f"{crc_b:08x} (octal {ref:08x}) -> {'OK' if ok2 else 'MISMATCH'}")
        if not (ok and ok2):
            sys.exit(1)

        # period search: fingerprint after a dump (the history rotated once), and a hit
        n2 = n1 + k
        if period_status(fd) is not None:
            ok = True
            fp_dump = window_fp(dump(fd, depth))
            ps = period_status(fd)
            ok &= ps["fp"] == fp_dump == window_fp(G[n2 - depth:n2])
            print(f"period search: fingerprint after a dump {ps['fp']:016x} (here {fp_dump:016x}) "
                  f"-> {'OK' if ok else 'MISMATCH'}")
            chk = latch(fd)                              # checkpoint: W(n2)
            load(fd, G[n2 - 1 - preload:n2 - 1])         # back to W(n2 - 1) (loads are not compared)
            ps0 = period_status(fd)
            last = run_block(fd, 1)[2]                   # computes G(n2 - 1): the window is W(n2) again
            ps1 = period_status(fd)
            ok2 = (chk == ps["fp"] and not ps0["hit"] and ps0["since"] == 0 and last == G[n2 - 1]
                   and ps1["hit"] and ps1["hit_at"] == 1 and ps1["since"] == 1 and ps1["fp"] == chk)
            print(f"period search: checkpoint at W({n2}), reload W({n2 - 1}), one value -> hit "
                  f"{ps1['hit']}, period {ps1['hit_at']}, since {ps1['since']} "
                  f"-> {'OK' if ok2 else 'MISMATCH'}")
            if not (ok and ok2):
                sys.exit(1)

    # demodulation: configure at the board's next heap, run, compare every record
    if args.demod_test and args.demod:
        nb = args.n0 + args.stream + args.crc + args.resume_test
        k = args.demod_test
        words = dmm.default_words()
        if not demod_config(fd, nb, words):
            print("demodulation: the board has no 'Z' (older bitstream); skipped")
        else:
            raws = []
            t = time.time()
            try:
                crc = run_block(fd, k, raws.append)[0]
                run_block(fd, 1, raws.append)            # a record completed at the very end
            finally:
                demod_off(fd)                            # never leave it on for an older host
            ref = dmm.sums(G[nb:nb + k + 1], nb, words, 18, nb % (1 << 18))
            got = [parse_record(r) for r in raws]
            ok = (crc == zlib.crc32(struct.pack(f"<{k}H", *G[nb:nb + k])) and len(got) == len(ref)
                  and all(g[0] == r[0] and g[1] == 0 and g[2] == r[1] for g, r in zip(got, ref)))
            print(f"demodulation: {k} values from n = {nb}: {len(got)} records (model {len(ref)}) in "
                  f"{time.time() - t:.1f} s -> {'OK' if ok else 'MISMATCH'}")
            if not ok:
                for g, r in zip(got, ref):
                    if g[0] != r[0] or g[1] or g[2] != r[1]:
                        print(f"  record {g[0]} (model {r[0]}), flags {g[1]}: first sums {g[2][0]} vs {r[1][0]}")
                        break
                sys.exit(1)


def board_info(fd):
    os.write(fd, b"I")
    tag, fold, mhz, depth, slots = struct.unpack("<cBHIH", read_exact(fd, 10, 2))
    assert tag == b"I"
    return fold, mhz, depth, slots


def period_step(fd, n, hist, n_c, confirm):
    """After a block (n = next heap, hist = W(n) from the dump): check the board's
    fingerprint, act on a hit, move the checkpoint (Brent).  Returns (n_c, confirm)."""
    ps = period_status(fd)
    ref = window_fp(hist)
    if ps is None or ps["fp"] != ref:
        got = "no answer to 'H'" if ps is None else f"board fingerprint {ps['fp']:016x}"
        print(f"period search: {got} at n = {n:,}, expected {ref:016x}: hardware fault", flush=True)
        sys.exit(4)
    if confirm and n == confirm[0]:
        p = n - confirm[1][0]
        if hist == confirm[1][1]:
            print(f"PERIOD CONFIRMED: W({n:,}) = W({n - p:,}) value by value: the speculated sequence "
                  f"is periodic with period {p:,}, preperiod at most {n_c:,}", flush=True)
            sys.exit(5)
        print(f"period search: W({n:,}) != W({n - p:,}): the hit was a fingerprint collision; "
              f"new checkpoint at n = {n:,}", flush=True)
        latch(fd)
        return n, None
    if ps["hit"] and not confirm:
        p = ps["hit_at"]
        print(f"PERIOD CANDIDATE: fingerprint of W({n_c + p:,}) = checkpoint W({n_c:,}), period {p:,}; "
              f"confirming: run {p:,} values and compare W({n + p:,}) with W({n:,})", flush=True)
        return n_c, (n + p, (n, hist))
    if not confirm and n >= 2 * n_c:
        chk = latch(fd)
        print(f"period search: no period from n = {n_c:,} up to {n:,}; checkpoint moved to n = {n:,} "
              f"(fingerprint {chk:016x})", flush=True)
        return n, None
    return n_c, confirm


def long_run(args):
    block = int(args.block)
    total = int(args.total)
    if not 0 < block < 2**32:
        sys.exit("--block must be between 1 and 4294967295")
    fd = open_port(args.port)
    fold, mhz, depth, slots = board_info(fd)
    preload = depth + 2
    print(f"board: fold {fold}, {mhz} MHz -> {mhz / fold:.2f} M values/s; no check against octal")
    start = args.resume or (None if args.fresh or not os.path.exists(args.state) else args.state)
    if start:
        with open(start, "rb") as f:
            old = f.read(4) == CK_MAGIC2
        n0, hist, gmax, gmax_n, batches = read_checkpoint(start, args.n0, block)
        if len(hist) != depth:
            sys.exit(f"{start}: history {len(hist)}, board {depth}")
        pre = hist[:2] + hist                    # the first two only pass through
        print(f"continuing from {start}: n = {n0:,}, maximum so far G({gmax_n:,}) = {gmax}, "
              f"{len(batches):,} blocks recorded"
              + (" (older state file: entered with min = max = 0)" if old else ""))
    else:
        n0 = args.n0
        if n0 < preload:
            sys.exit(f"--n0 must be >= {preload}")
        G = octal_values(n0)
        pre = G[n0 - preload:]
        gmax = max(G)
        gmax_n = G.index(gmax)
        batches = []
        print(f"starting at n = {n0:,} with octal's values; maximum so far G({gmax_n:,}) = {gmax}")
    load(fd, pre)
    set_display_max(fd, gmax)
    # period search: check the board's fingerprint of the loaded window, set the checkpoint
    ps = period_status(fd)
    n_c = confirm = None                         # checkpoint heap; (n + p, W(n)) while confirming a hit
    if ps is None:
        print("period search: the board has no 'H' (older bitstream); off")
    else:
        ref = window_fp(pre[-depth:])
        if ps["fp"] != ref:
            print(f"period search: board fingerprint {ps['fp']:016x} after the load, expected {ref:016x}")
            sys.exit(4)
        latch(fd)
        n_c = n0
        print(f"period search: checkpoint at n = {n_c:,} (fingerprint {ref:016x})", flush=True)
    # demodulation (--demod, --demod-cycle): first the safe probe, which also turns off a
    # demodulation left on by an earlier session; then on/off per block, see demod_due()
    words = dmm.default_words()
    dm, dm_seg, low_disk = None, None, False
    has_z = bool(args.demod or args.demod_cycle or args.demod_from)
    if args.demod_from and int(args.demod_file_values) % block:
        sys.exit("--demod-file-values must be a multiple of --block")
    if has_z:
        has_z = demod_off(fd)
        if not has_z:
            print("demodulation: the board has no 'Z' (older bitstream); off")
        elif args.demod_cycle:
            a, b = args.demod_cycle
            span = args.day_blocks * block
            print(f"demodulation cycle: {a} days without, {b} with (a day = {args.day_blocks} blocks = "
                  f"{span:.3g} values), from n = {args.demod_anchor:,}", flush=True)
        if has_z and args.demod_from:
            print(f"demodulation always on from n = {args.demod_from:,}, a record file every "
                  f"{args.demod_file_values:.3g} values", flush=True)
    os.makedirs(os.path.dirname(os.path.abspath(args.state)), exist_ok=True)
    if args.checkpoint:
        os.makedirs(args.checkpoint, exist_ok=True)

    # first Ctrl-C: stop after the block in flight and save; second: abort
    stop = []

    def on_int(sig, frame):
        if stop:
            raise KeyboardInterrupt
        stop.append(1)
        print(f"\nstopping after this block (at most {block / (mhz / fold * 1e6):.0f} s), then saving "
              f"the state; Ctrl-C again aborts without saving", flush=True)

    signal.signal(signal.SIGINT, on_int)
    n, t0 = n0, time.time()
    try:
        while not stop and (total == 0 or n < n0 + total):
            k = block if total == 0 else min(block, n0 + total - n)
            if confirm:
                k = min(k, confirm[0] - n)               # end a block exactly at n + p
            want = has_z and demod_due(args, n)
            if want and not make_room(args.demod_min_free, dm.path if dm else None):
                if not low_disk:
                    print(f"demodulation: less than {args.demod_min_free:.3g} bytes free in {DEMOD_DIR} "
                          f"and no older record file left to delete: off until there is room again "
                          f"(the run goes on)", flush=True)
                low_disk, want = True, False
            elif want:
                low_disk = False
            seg = demod_segment(args, n) if want else None
            if dm is not None and (not want or seg != dm_seg):
                dm.close(n)
                dm = None
            if want and dm is None:
                dm, dm_seg = DemodSession(fd, n, words), seg
            crc, cycles, last, err, bmax, at = run_block(fd, k, dm.record if dm else None)
            if dm:
                dm.f.flush()
            if bmax > gmax:
                gmax, gmax_n = bmax, n + at
                print(f"new maximum: G({gmax_n:,}) = {bmax}", flush=True)
            n += k
            done, el = n - n0, time.time() - t0
            eta = f", {(total - done) * el / done / 60:.1f} min left" if total else ""
            hist = None if err else dump(fd, depth)
            # values of the whole run (from --n0, across restarts); sample = the block's last depth values
            print(f"n = {n:,}: block crc {crc:08x}, G({n - 1}) = {last}, max {bmax} (run {gmax}), "
                  f"err = {err}, {k / (cycles / (mhz * 1e6)) / 1e6:.2f} M values/s, "
                  f"{n - args.n0:,} values{eta}"
                  + (f", sample min {min(hist)}, max {max(hist)}" if hist else ""),
                  flush=True)
            if err:
                print("err: all 256 common values marked in this block -- the speculation failed here "
                         f"(state file not updated: it still holds the start of this block)", flush=True)
                sys.exit(3)
            batches.append((n, min(hist), max(hist)))
            save_checkpoint(args.state, n, hist, gmax, gmax_n, batches)
            if n_c is not None:
                n_c, confirm = period_step(fd, n, hist, n_c, confirm)
            if args.checkpoint:
                save_checkpoint(os.path.join(args.checkpoint, f"ckpt-{n}.bin"), n, hist, gmax, gmax_n, batches)
    except KeyboardInterrupt:
        sys.exit(f"\naborted; the state file holds n = {n:,}.  A 'C' command in flight still finishes on "
                 f"the board (LED 0 goes off, at most {block / (mhz / fold * 1e6):.0f} s).")
    if dm:
        dm.close(n)
    print(f"stopped at n = {n:,}; state saved to {args.state}; maximum so far G({gmax_n:,}) = {gmax}")


if __name__ == "__main__":
    main()
