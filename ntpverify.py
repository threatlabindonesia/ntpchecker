#!/usr/bin/env python3
"""
NTP Burst Reachability & Rate-Limit Indication Test
- Hanya untuk testing server NTP milik Anda sendiri atau yang diizinkan
- Mendukung single target dan bulk dari file
- Port custom per target (hostname:port atau ip:port)
- Estimasi & real durasi burst + detail per attempt (di JSON)

Powered by Om Apip
"""

import argparse
import csv
import datetime as dt
import json
import os
import socket
import struct
import sys
import time
from typing import Dict, List, Optional, Tuple

try:
    from openpyxl import Workbook
except ImportError:
    Workbook = None

BANNER = r"""
 _ _ _____ ____ __ ___ _ _ _
| \ | |_ _| _ \ \ \ / (_)_ __ __| (_)___| |
| \| | | | | |_) | \ \ / /| | '_ \ / _` | / __| |
| |\ | | | | __/ \ V / | | | | | (_| | \__ \_|
|_| \_| |_| |_| \_/ |_|_| |_|\__,_|_|___(_)
Powered by Om Apip
"""

NTP_EPOCH = 2208988800  # seconds from 1900 to 1970

def ntp_query(host: str, port: int, timeout: float = 2.0) -> Tuple[bool, Optional[str], Optional[float]]:
    """Kirim satu NTP client request (mode 3). Return (success, server_time_iso, rtt_ms)"""
    pkt = b"\x23" + 47 * b"\x00"  # LI=0, VN=4, Mode=3 (client)
    try:
        addrinfo = socket.getaddrinfo(host, port, socket.AF_UNSPEC, socket.SOCK_DGRAM)
        addr = addrinfo[0][4]
    except Exception:
        return False, None, None

    family = socket.AF_INET6 if ":" in addr[0] else socket.AF_INET
    s = socket.socket(family, socket.SOCK_DGRAM)
    s.settimeout(timeout)

    try:
        t0 = time.time()
        s.sendto(pkt, addr)
        data, _ = s.recvfrom(512)
        t1 = time.time()

        if len(data) < 48:
            return False, None, None

        sec, frac = struct.unpack("!II", data[40:48])
        unix_time = sec - NTP_EPOCH + (frac / 2**32)
        iso_time = dt.datetime.fromtimestamp(unix_time, tz=dt.timezone.utc).isoformat()
        rtt_ms = (t1 - t0) * 1000.0
        return True, iso_time, rtt_ms
    except Exception:
        return False, None, None
    finally:
        s.close()

def parse_target_line(line: str, default_port: int) -> Optional[Tuple[str, int]]:
    line = line.strip()
    if not line or line.startswith("#"):
        return None
    if ":" in line:
        host_part, port_part = line.rsplit(":", 1)
        host = host_part.strip()
        if not host:
            return None
        try:
            port = int(port_part.strip())
        except ValueError:
            port = default_port
        return host, port
    return line.strip(), default_port

def save_txt(path: str, content: str) -> None:
    with open(path, "w", encoding="utf-8") as f:
        f.write(content)

def save_json(path: str, data: dict) -> None:
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)

def save_csv(path: str, rows: List[Dict]) -> None:
    if not rows:
        return
    headers = list(rows[0].keys())
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=headers)
        writer.writeheader()
        writer.writerows(rows)

def save_xlsx(path: str, rows: List[Dict]) -> None:
    if Workbook is None:
        print("[!] openpyxl tidak terinstall → skip XLSX")
        return
    wb = Workbook()
    ws = wb.active
    ws.title = "NTP Burst Test"
    if not rows:
        ws.append(["No data"])
        wb.save(path)
        return
    headers = list(rows[0].keys())
    ws.append(headers)
    for row in rows:
        ws.append([row.get(h, "") for h in headers])
    wb.save(path)

def main() -> int:
    parser = argparse.ArgumentParser(
        description="NTP burst test: reachability & rate-limit indication (self-testing only)"
    )
    parser.add_argument("--target", help="Single target: hostname[:port] atau ip[:port]")
    parser.add_argument("--targets", help="File daftar target (satu per baris, support :port)")
    parser.add_argument("--port", type=int, default=123, help="Default port jika tidak disebutkan")
    parser.add_argument("--attempts", type=int, default=20, help="Jumlah request per target")
    parser.add_argument("--timeout", type=float, default=2.0, help="Timeout per request (detik)")
    parser.add_argument("--sleep", type=float, default=0.15, help="Jeda antar request (detik)")
    parser.add_argument("--out-dir", default=".", help="Folder output")
    parser.add_argument("--prefix", default=None, help="Prefix nama file output")
    parser.add_argument("--formats", default="json,txt,csv,xlsx", help="Format: json,txt,csv,xlsx")
    parser.add_argument("--verbose", action="store_true", help="Tampilkan detail tiap attempt")

    args = parser.parse_args()

    if not args.target and not args.targets:
        parser.error("Harus menyertakan --target ATAU --targets (atau keduanya)")

    print(BANNER)

    os.makedirs(args.out_dir, exist_ok=True)
    ts = dt.datetime.now().strftime("%Y%m%d_%H%M%S")
    prefix = args.prefix or f"ntp_burst_test_{ts}"

    # Kumpulkan target
    targets: List[Tuple[str, int]] = []
    if args.targets:
        try:
            with open(args.targets, "r", encoding="utf-8", errors="ignore") as f:
                for line in f:
                    t = parse_target_line(line, args.port)
                    if t:
                        targets.append(t)
        except FileNotFoundError:
            print(f"[!] File tidak ditemukan: {args.targets}")
            return 1

    if args.target:
        t = parse_target_line(args.target, args.port)
        if t:
            targets.append(t)

    # Hilangkan duplikat sambil jaga urutan
    seen = set()
    targets = [t for t in targets if not (t in seen or seen.add(t))]

    if not targets:
        print("[!] Tidak ada target valid yang bisa diproses.")
        return 1

    summary_rows: List[Dict] = []
    detailed_attempts: Dict[str, List[Dict]] = {}

    meta = {
        "generated_at": dt.datetime.now(dt.timezone.utc).isoformat(),
        "attempts": args.attempts,
        "timeout": args.timeout,
        "sleep": args.sleep,
        "total_expected_duration_sec": round(args.attempts * args.sleep + args.attempts * 0.1, 2),
        "rtt_margin_assumed_sec": 0.1,
        "burst_character": "short burst" if (args.attempts * args.sleep < 5) else "moderate burst",
        "banner": "Powered by Om Apip",
        "mode": "single" if (args.target and not args.targets) else ("bulk" if args.targets else "mixed"),
        "note": "Estimasi durasi termasuk margin RTT ~100ms per request"
    }

    for idx, (host, port) in enumerate(targets, 1):
        target_str = f"{host}:{port}"
        print(f"\n[{idx}/{len(targets)}] Testing {target_str} ...")

        successes = 0
        rtts = []
        first_time = None
        last_time = None
        attempt_list = []

        burst_start = time.time()

        for i in range(args.attempts):
            attempt_ts = dt.datetime.now(dt.timezone.utc).isoformat()
            ok, srv_time, rtt = ntp_query(host, port, args.timeout)

            attempt_data = {
                "attempt": i + 1,
                "timestamp_utc": attempt_ts,
                "success": ok,
                "rtt_ms": round(rtt, 2) if rtt else None,
                "server_time_utc": srv_time,
                "error": "timeout/no-response" if not ok else None
            }
            attempt_list.append(attempt_data)

            if ok:
                successes += 1
                if rtt:
                    rtts.append(rtt)
                if first_time is None:
                    first_time = srv_time
                last_time = srv_time

                if args.verbose:
                    print(f"  [{i+1:2d}] OK   rtt={rtt:6.1f} ms   {srv_time}")
            else:
                if args.verbose:
                    print(f"  [{i+1:2d}] FAIL")

            time.sleep(args.sleep)

        burst_real_sec = round(time.time() - burst_start, 2)

        avg_rtt = round(sum(rtts) / len(rtts), 2) if rtts else None

        if successes == args.attempts:
            status = "REACHABLE_NO_RATE_LIMIT_OBSERVED"
            rl_observed = False
        elif successes == 0:
            status = "UNREACHABLE_OR_BLOCKED"
            rl_observed = None
        else:
            status = "REACHABLE_WITH_DROPS_RATE_LIMIT_POSSIBLE"
            rl_observed = True

        summary_rows.append({
            "target": target_str,
            "status": status,
            "success": successes,
            "attempts": args.attempts,
            "rate_limit_observed": rl_observed,
            "avg_rtt_ms": avg_rtt,
            "first_server_time_utc": first_time,
            "last_server_time_utc": last_time,
            "burst_duration_real_sec": burst_real_sec
        })

        detailed_attempts[target_str] = attempt_list

        print(f"  → Status: {status}")
        print(f"  → Success: {successes}/{args.attempts}")
        print(f"  → Durasi real: {burst_real_sec:.2f} detik")

    # Output files
    formats = {x.strip().lower() for x in args.formats.split(",") if x.strip()}
    base_path = os.path.join(args.out_dir, prefix)
    saved_files = []

    if "json" in formats:
        json_path = base_path + ".json"
        save_json(json_path, {
            "meta": meta,
            "summary": summary_rows,
            "detailed_attempts": detailed_attempts
        })
        saved_files.append(json_path)

    if "txt" in formats:
        txt_path = base_path + ".txt"
        lines = [
            "=== NTP BURST TEST REPORT ===",
            f"Generated         : {meta['generated_at']}",
            f"Attempts per target: {args.attempts}",
            f"Sleep interval    : {args.sleep} s",
            f"Est. burst durasi : ~{meta['total_expected_duration_sec']:.1f} s ({meta['burst_character']})",
            f"Powered by Om Apip",
            "-" * 70
        ]
        for row in summary_rows:
            lines.extend([
                f"{row['target']}",
                f"  Status               : {row['status']}",
                f"  Success              : {row['success']}/{row['attempts']}",
                f"  Rate limit observed? : {row['rate_limit_observed']}",
                f"  Avg RTT              : {row['avg_rtt_ms']} ms" if row['avg_rtt_ms'] else "  Avg RTT              : -",
                f"  Burst duration real  : {row['burst_duration_real_sec']} detik",
                ""
            ])
        save_txt(txt_path, "\n".join(lines))
        saved_files.append(txt_path)

    if "csv" in formats:
        csv_path = base_path + ".csv"
        save_csv(csv_path, summary_rows)
        saved_files.append(csv_path)

    if "xlsx" in formats:
        xlsx_path = base_path + ".xlsx"
        save_xlsx(xlsx_path, summary_rows)
        saved_files.append(xlsx_path)

    print("\nHasil disimpan:")
    for f in saved_files:
        print(f"  • {f}")

    print("\nSelesai. Powered by Om Apip")
    return 0

if __name__ == "__main__":
    sys.exit(main())