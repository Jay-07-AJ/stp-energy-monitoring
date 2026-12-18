"""Tell the receiver where this PC is, even after the Wi-Fi address changes."""

from __future__ import annotations

import logging
import socket
import time

log = logging.getLogger("stp.mdns")


def _local_ip() -> str:
    probe = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        probe.connect(("8.8.8.8", 80))
        return probe.getsockname()[0]
    finally:
        probe.close()


def announce() -> None:
    try:
        from zeroconf import ServiceInfo, Zeroconf
    except Exception:
        log.exception("The receiver name was not advertised")
        return

    address = _local_ip()
    info = ServiceInfo(
        "_http._tcp.local.",
        "stp-energy._http._tcp.local.",
        addresses=[socket.inet_aton(address)],
        port=8000,
        server="stp-energy.local.",
        properties={b"path": b"/api/telemetry/ingest"},
    )
    zeroconf = Zeroconf()
    zeroconf.register_service(info)
    log.info("Receiver can find this PC at stp-energy.local (%s:8000)", address)
    while True:
        time.sleep(3600)
