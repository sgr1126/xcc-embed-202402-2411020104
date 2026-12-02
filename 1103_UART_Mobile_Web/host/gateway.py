"""1103_UART_Mobile_Web gateway: serial (or simulated) board -> HTTP -> phone.

    python gateway.py --serial COM7
    python gateway.py --simulate                 # software simulation only
    python gateway.py --tcp 192.168.137.20:9100  # Wi-Fi bridge / remote device
    python gateway.py --list-ports

The page is served on 8765 (all interfaces, for the phone) and 8766 (loopback,
for this PC).  Port 9000 streams the raw protocol lines for debugging.
"""

from __future__ import annotations

import argparse
import signal
import sys
import threading
import time

from link import DeviceLink
from simdevice import SimulatedDevice
from store import Store
from transport import TcpTransport, list_serial_ports, make_transport
from webapi import Api, StreamServer, WebServer, lan_ip


def parse_args(argv=None):
    parser = argparse.ArgumentParser(
        description="DHT11 serial-to-web gateway (1103_UART_Mobile_Web lab)",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--serial", metavar="COMx", help="serial port of the board")
    source.add_argument("--tcp", metavar="HOST:PORT", help="TCP bridge to the board")
    source.add_argument("--simulate", action="store_true",
                        help="use the built-in device simulator (no hardware)")
    parser.add_argument("--baud", type=int, default=115200)
    parser.add_argument("--port", type=int, default=8765, help="LAN HTTP port")
    parser.add_argument("--loopback-port", type=int, default=8766,
                        help="loopback-only HTTP port (0 disables)")
    parser.add_argument("--stream-port", type=int, default=9000,
                        help="raw line stream port (0 disables)")
    parser.add_argument("--history", type=int, default=180, help="points kept in memory")
    parser.add_argument("--auto-sync", type=float, default=60.0,
                        help="seconds between automatic clock syncs, 0 disables")
    parser.add_argument("--list-ports", action="store_true", help="list COM ports and exit")
    parser.add_argument("--verbose", action="store_true", help="echo every protocol line")
    return parser.parse_args(argv)


def pyserial_state() -> str:
    try:
        import serial  # noqa: F401

        return "pyserial %s" % serial.__version__
    except ImportError:
        return "pyserial missing, using the built-in Win32 backend"


def build_source(args):
    if args.simulate:
        return SimulatedDevice(sample_interval=2.0), "simulator"
    if args.tcp:
        host, _, port = args.tcp.partition(":")
        if not host or not port.isdigit():
            raise SystemExit("--tcp needs HOST:PORT, for example 192.168.137.20:9100")
        return TcpTransport(host, int(port)), "tcp"
    if args.serial:
        return make_transport("serial", port=args.serial, baud=args.baud), "serial"
    raise SystemExit("choose --serial COMx, --tcp HOST:PORT or --simulate "
                     "(use --list-ports to see the COM ports)")


def banner(mode: str, transport_name: str, args, simulated: bool) -> None:
    ip = lan_ip()
    print("=" * 72)
    print("1103_UART_Mobile_Web gateway")
    print("  source        : %s (%s)" % (transport_name, mode))
    print("  serial backend: %s" % pyserial_state())
    print("  LAN page      : http://%s:%d/" % (ip, args.port))
    if args.loopback_port:
        print("  loopback page : http://127.0.0.1:%d/" % args.loopback_port)
    if args.stream_port:
        print("  raw lines     : telnet %s %d   (read only)" % (ip, args.stream_port))
    print("  history       : %d samples, memory only" % args.history)
    print("  auto sync     : %s" % ("every %g s" % args.auto_sync if args.auto_sync > 0 else "off"))
    if simulated:
        print("  !! SOFTWARE SIMULATION - values do not come from the DHT11 !!")
    print("  Ctrl+C to stop")
    print("=" * 72)


def main(argv=None) -> int:
    args = parse_args(argv)

    if args.list_ports:
        ports = list_serial_ports()
        print("COM ports: %s" % (", ".join(ports) if ports else "none"))
        return 0

    transport, mode = build_source(args)
    simulated = mode == "simulator"

    store = Store(history_max=args.history)
    store.set_simulated(simulated)

    stream = None
    if args.stream_port:
        stream = StreamServer("0.0.0.0", args.stream_port)
        stream.start()

    def fan_out(line):
        if args.verbose:
            print("RX", line.raw)
        if stream is not None:
            stream.publish(line)

    link = DeviceLink(transport, store, on_line=fan_out,
                      auto_sync_seconds=args.auto_sync)
    api = Api(store, link, {
        "lan": args.port,
        "loopback": args.loopback_port or None,
        "stream": args.stream_port or None,
    })
    web = WebServer(api, args.port, args.loopback_port or None)
    web.start()
    link.start()

    banner(mode, transport.name, args, simulated)

    stop = threading.Event()

    def _signal(_signum, _frame):
        stop.set()

    signal.signal(signal.SIGINT, _signal)
    if hasattr(signal, "SIGTERM"):
        signal.signal(signal.SIGTERM, _signal)

    last_report = time.time()
    try:
        while not stop.wait(0.5):
            if time.time() - last_report >= 30.0:
                last_report = time.time()
                snap = store.snapshot(time.time(), link.snapshot(), {})
                print("[%s] state=%s env=%d err=%d ack=%d sync=%s" % (
                    time.strftime("%H:%M:%S"),
                    snap["status"]["state"],
                    link.counters["env"], link.counters["err"],
                    link.counters["ack"], snap["sync"].get("state", "idle"),
                ))
    finally:
        print("\nstopping ...")
        link.stop()
        web.stop()
        if stream:
            stream.stop()
    return 0


if __name__ == "__main__":
    sys.exit(main())
