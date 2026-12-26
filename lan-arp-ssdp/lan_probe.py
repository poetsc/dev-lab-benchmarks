#!/usr/bin/env python3
"""Zero-dependency macOS/Linux LAN device discovery: active ARP wake + SSDP multicast + LAA MAC detection."""
import argparse, concurrent.futures, re, socket, subprocess, time


def detect_subnet() -> str:
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("8.8.8.8", 80))
        parts = s.getsockname()[0].split(".")
        if len(parts) == 4:
            return ".".join(parts[:3])
    except OSError:
        pass
    finally:
        s.close()
    return "192.168.0"


def poke(ip: str) -> None:
    for kind, port in ((socket.SOCK_DGRAM, 5353), (socket.SOCK_STREAM, 62078)):
        s = socket.socket(socket.AF_INET, kind)
        s.settimeout(0.12)
        try:
            s.sendto(b"\x00", (ip, port)) if kind == socket.SOCK_DGRAM else s.connect_ex((ip, port))
        except OSError:
            pass
        finally:
            s.close()


def discover_ssdp(timeout: float = 2.0) -> dict[str, str]:
    req = (
        "M-SEARCH * HTTP/1.1\r\nHOST: 239.255.255.250:1900\r\n"
        'MAN: "ssdp:discover"\r\nMX: 2\r\nST: ssdp:all\r\n\r\n'
    ).encode()
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP)
    s.sendto(req, ("239.255.255.250", 1900))
    found, deadline = {}, time.monotonic() + timeout
    try:
        while (rem := deadline - time.monotonic()) > 0:
            s.settimeout(rem)
            data, (ip, _) = s.recvfrom(4096)
            m = re.search(r"SERVER:\s*(.+)", data.decode(errors="ignore"), re.I)
            if m:
                found[ip] = m.group(1).strip()
            elif ip not in found:
                found[ip] = "UPnP/SSDP"
    except socket.timeout:
        pass
    finally:
        s.close()
    return found


def main() -> None:
    ap = argparse.ArgumentParser(description="Active ARP + SSDP LAN scanner with LAA randomized MAC detection")
    ap.add_argument("--subnet", default="", help="IPv4 /24 prefix, e.g. 192.168.1 (default: auto-detect)")
    ap.add_argument("--timeout", type=float, default=2.0, help="SSDP listen timeout in seconds")
    args = ap.parse_args()
    subnet = args.subnet.strip().rstrip(".") or detect_subnet()

    t0 = time.monotonic()
    with concurrent.futures.ThreadPoolExecutor(max_workers=64) as ex:
        list(ex.map(poke, [f"{subnet}.{i}" for i in range(1, 255)]))
    ssdp = discover_ssdp(args.timeout)
    out = subprocess.check_output(["arp", "-an"], text=True)
    print(f"Scan ({subnet}.0/24) finished in {time.monotonic() - t0:.2f}s")
    print(f"{'IP':16s} {'MAC':18s} {'TYPE':12s} {'SSDP/SERVER'}")
    for line in out.splitlines():
        m = re.search(r"\((\d+\.\d+\.\d+\.\d+)\)\s+at\s+((?:[0-9a-f]{1,2}:){5}[0-9a-f]{1,2})", line, re.I)
        if not m or not m.group(1).startswith(subnet + "."):
            continue
        ip = m.group(1)
        octets = [int(x, 16) for x in m.group(2).split(":")]
        if all(x == 0xFF for x in octets):
            continue
        mac = ":".join(f"{x:02x}" for x in octets)
        laa = "LAA-Random" if (octets[0] & 0x02) else "OUI-Global"
        print(f"{ip:16s} {mac:18s} {laa:12s} {ssdp.get(ip, '-')}")


if __name__ == "__main__":
    main()
