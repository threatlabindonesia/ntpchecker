# NTP Tester

**Fast NTP reachability & rate-limit detection tool**  
Send a short burst of NTP requests and check if your server handles them without drops.


A lightweight Python tool that performs a **short burst of NTP client requests** (default: 20 attempts) to help you:

- Verify if the NTP server is reachable
- Detect potential rate-limiting, firewall drops, or abuse filtering
- Measure real burst duration vs estimated time
- Log per-attempt details (especially useful in JSON output)

Ideal for:
- Internal NTP server auditing
- Pre-public deployment testing
- Rate-limit behavior validation after ntpd / chronyd config changes

## Features

- Single target or bulk mode from file  
- Custom port support (`host:port` or `ip:port`)  
- Estimated & real burst duration tracking  
- Per-attempt logging stored in JSON  
- Multiple output formats: JSON, TXT, CSV, XLSX  
- No DNS TXT ownership verification required  
- Zero external dependencies (except `openpyxl` for XLSX)

## Installation

```bash
git clone https://github.com/threatlabindonesia/ntpchecker.git
cd ntptester
```

# Optional: only needed for XLSX output
```bash
pip install openpyxl
```
Usage
1. Test a single server ```bash
Bashpython ntpchecker.py --target time.google.com:123 --attempts 30 --sleep 0.2 --verbose ```
2. Bulk testing from a file (recommended) 
```bash
Bash> python ntpchecker.py --targets ntp-servers.txt --out-dir results --formats json,txt,csv --prefix ntp-audit-2026
Example ntp-servers.txt content:
txtntp.kemdikbud.go.id
time.ugm.ac.id:123
192.168.10.50:8123
id.pool.ntp.org
time.facebook.com:8123
3. Full options
Bashpython ntp_burst.py --help
Example Output
Console example (with --verbose):
textTesting time.google.com:123 ... (estimasi ~3.0 detik)
  [ 1] OK   rtt= 38.2ms   time=2026-02-06T...
  [ 2] OK   rtt= 39.1ms   ...
  ...
  [20] OK   rtt= 40.5ms   ...

Hasil disimpan di:
  • hasil/ntp_test_20260206_143022.json
  • hasil/ntp_test_20260206_143022.txt
Summary in TXT output:
text=== NTP BURST TEST REPORT ===
Generated         : 2026-02-06T14:30:22Z
Attempts per target: 20
Sleep interval    : 0.15 s
Est. burst durasi : ~3.0 s (short burst)
Powered by Om Apip
----------------------------------------------------------------------
time.google.com:123
  Status               : REACHABLE_NO_RATE_LIMIT_OBSERVED
  Success              : 20/20
  Rate limit observed? : False
  Avg RTT              : 39.3 ms
  Burst duration real  : 3.18 detik
JSON output contains:

meta → test configuration & estimated duration
summary → one row per target
detailed_attempts → full list of every single request/response
```
Important Disclaimer
This tool is intended for testing servers you own or have explicit permission to probe.
Sending bursts to public/third-party NTP servers without authorization may be flagged as abusive behavior or NTP amplification scanning attempts.
Use responsibly — only on your own infrastructure.
License
MIT License
Powered by
Om Apip
Made for sysadmins, network engineers, and security enthusiasts.

⭐ If this tool helps you, please star the repo!
Issues, feature requests, and pull requests are welcome.
