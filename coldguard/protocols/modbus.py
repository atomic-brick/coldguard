"""Minimal Modbus/TCP: the subset refrigeration case controllers use (FC 3, 6, 16).

Written here rather than imported because the gateway must parse every frame and rebuild a clean one,
and because judges should only need `relate-db`. Interop with a standard client (pymodbus) is tested in
tests/test_modbus.py.

Frame: MBAP header (transaction id, protocol id = 0, length, unit id) + PDU (function code + data).
"""

from __future__ import annotations

import socket
import socketserver
import struct
import threading
from dataclasses import dataclass, field
from typing import Callable

READ_HOLDING = 3
WRITE_SINGLE = 6
WRITE_MULTIPLE = 16
SUPPORTED = (READ_HOLDING, WRITE_SINGLE, WRITE_MULTIPLE)

ILLEGAL_FUNCTION = 1
ILLEGAL_ADDRESS = 2
ILLEGAL_VALUE = 3
DEVICE_FAILURE = 4


class ModbusError(Exception):
    def __init__(self, code: int, message: str = ""):
        super().__init__(message or f"modbus exception {code}")
        self.code = code


@dataclass(frozen=True)
class Request:
    tid: int
    unit: int
    fc: int
    address: int
    count: int = 1
    values: tuple[int, ...] = field(default_factory=tuple)

    @property
    def is_write(self) -> bool:
        return self.fc in (WRITE_SINGLE, WRITE_MULTIPLE)


def _recv_exact(sock: socket.socket, n: int) -> bytes:
    buf = b""
    while len(buf) < n:
        chunk = sock.recv(n - len(buf))
        if not chunk:
            raise ConnectionError("connection closed")
        buf += chunk
    return buf


def read_frame(sock: socket.socket) -> bytes:
    head = _recv_exact(sock, 7)
    _tid, proto, length, _unit = struct.unpack(">HHHB", head)
    if proto != 0 or not 2 <= length <= 254:
        raise ModbusError(ILLEGAL_VALUE, "bad MBAP header")
    return head + _recv_exact(sock, length - 1)


def parse_request(frame: bytes) -> Request:
    """Strictly parse a request frame. Anything malformed raises ModbusError."""
    if len(frame) < 8:
        raise ModbusError(ILLEGAL_VALUE, "short frame")
    tid, proto, length, unit = struct.unpack(">HHHB", frame[:7])
    pdu = frame[7:]
    if proto != 0 or length != len(pdu) + 1:
        raise ModbusError(ILLEGAL_VALUE, "length mismatch")
    fc = pdu[0]
    if fc == READ_HOLDING and len(pdu) == 5:
        addr, count = struct.unpack(">HH", pdu[1:5])
        if not 1 <= count <= 125:
            raise ModbusError(ILLEGAL_VALUE, "bad count")
        return Request(tid, unit, fc, addr, count)
    if fc == WRITE_SINGLE and len(pdu) == 5:
        addr, value = struct.unpack(">HH", pdu[1:5])
        return Request(tid, unit, fc, addr, 1, (value,))
    if fc == WRITE_MULTIPLE and len(pdu) >= 6:
        addr, count, nbytes = struct.unpack(">HHB", pdu[1:6])
        if not 1 <= count <= 123 or nbytes != 2 * count or len(pdu) != 6 + nbytes:
            raise ModbusError(ILLEGAL_VALUE, "bad write-multiple")
        values = struct.unpack(f">{count}H", pdu[6:])
        return Request(tid, unit, fc, addr, count, tuple(values))
    if fc not in SUPPORTED:
        raise ModbusError(ILLEGAL_FUNCTION, f"function {fc} not supported")
    raise ModbusError(ILLEGAL_VALUE, "malformed PDU")


def build_request(req: Request) -> bytes:
    """Build a clean request frame from parsed fields (the gateway never forwards raw bytes)."""
    if req.fc == READ_HOLDING:
        pdu = struct.pack(">BHH", req.fc, req.address, req.count)
    elif req.fc == WRITE_SINGLE:
        pdu = struct.pack(">BHH", req.fc, req.address, req.values[0])
    elif req.fc == WRITE_MULTIPLE:
        pdu = struct.pack(f">BHHB{len(req.values)}H", req.fc, req.address, len(req.values), 2 * len(req.values),
                          *req.values)
    else:
        raise ModbusError(ILLEGAL_FUNCTION)
    return struct.pack(">HHHB", req.tid, 0, len(pdu) + 1, req.unit) + pdu


def build_response(req: Request, values: list[int] | None = None) -> bytes:
    if req.fc == READ_HOLDING:
        vals = values or []
        pdu = struct.pack(f">BB{len(vals)}H", req.fc, 2 * len(vals), *vals)
    elif req.fc == WRITE_SINGLE:
        pdu = struct.pack(">BHH", req.fc, req.address, req.values[0])
    else:
        pdu = struct.pack(">BHH", req.fc, req.address, req.count)
    return struct.pack(">HHHB", req.tid, 0, len(pdu) + 1, req.unit) + pdu


def build_exception(tid: int, unit: int, fc: int, code: int) -> bytes:
    pdu = struct.pack(">BB", (fc | 0x80) & 0xFF, code)
    return struct.pack(">HHHB", tid, 0, len(pdu) + 1, unit) + pdu


def parse_response(frame: bytes) -> tuple[int, list[int]]:
    """Return (function code, register values). Raises ModbusError on an exception response."""
    fc = frame[7]
    if fc & 0x80:
        raise ModbusError(frame[8])
    if fc == READ_HOLDING:
        n = frame[8] // 2
        return fc, list(struct.unpack(f">{n}H", frame[9:9 + 2 * n]))
    return fc, []


# ---- 16-bit helpers -----------------------------------------------------------------------------------
def to_reg(value: float, scale: int = 10) -> int:
    return int(round(value * scale)) & 0xFFFF


def from_reg(reg: int, scale: int = 10) -> float:
    return (reg - 0x10000 if reg & 0x8000 else reg) / scale


# ---- server ---------------------------------------------------------------------------------------
Handler = Callable[[Request], "list[int] | None"]


class _TCPHandler(socketserver.BaseRequestHandler):
    def handle(self):
        while True:
            try:
                frame = read_frame(self.request)
            except (ConnectionError, OSError, ModbusError):
                return
            try:
                req = parse_request(frame)
            except ModbusError as e:
                tid, _, _, unit = struct.unpack(">HHHB", frame[:7])
                fc = frame[7] if len(frame) > 7 else 0
                self.request.sendall(build_exception(tid, unit, fc, e.code))
                continue
            try:
                values = self.server.handler(req)
                self.request.sendall(build_response(req, values))
            except ModbusError as e:
                self.request.sendall(build_exception(req.tid, req.unit, req.fc, e.code))
            except Exception:
                self.request.sendall(build_exception(req.tid, req.unit, req.fc, DEVICE_FAILURE))


class ModbusServer(socketserver.ThreadingTCPServer):
    daemon_threads = True
    allow_reuse_address = True

    def __init__(self, handler: Handler, host: str = "127.0.0.1", port: int = 0):
        self.handler = handler
        super().__init__((host, port), _TCPHandler)

    @property
    def port(self) -> int:
        return self.server_address[1]

    def start(self) -> "ModbusServer":
        if getattr(self, "_thread", None) is None:
            self._thread = threading.Thread(target=self.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True)
            self._thread.start()
        return self

    def stop(self) -> None:
        self.shutdown()
        if getattr(self, "_thread", None) is not None:
            self._thread.join(timeout=5)
            self._thread = None
        self.server_close()


class ModbusClient:
    def __init__(self, host: str, port: int, timeout: float = 5.0):
        self.sock = socket.create_connection((host, port), timeout=timeout)
        self._tid = 0
        self._lock = threading.Lock()

    def close(self) -> None:
        self.sock.close()

    def _call(self, req: Request) -> list[int]:
        with self._lock:
            self.sock.sendall(build_request(req))
            return parse_response(read_frame(self.sock))[1]

    def _next(self) -> int:
        self._tid = (self._tid + 1) & 0xFFFF
        return self._tid

    def read_holding(self, unit: int, address: int, count: int = 1) -> list[int]:
        return self._call(Request(self._next(), unit, READ_HOLDING, address, count))

    def write_single(self, unit: int, address: int, value: int) -> None:
        self._call(Request(self._next(), unit, WRITE_SINGLE, address, 1, (value & 0xFFFF,)))

    def write_multiple(self, unit: int, address: int, values: list[int]) -> None:
        self._call(Request(self._next(), unit, WRITE_MULTIPLE, address, len(values),
                           tuple(v & 0xFFFF for v in values)))
