"""Our Modbus/TCP subset: framing, strict parsing, and interop with a standard client (pymodbus)."""

import struct

import pytest

from coldguard.protocols import modbus as mb
from coldguard.protocols.registers import BY_NAME, decode, encode


def test_request_round_trip():
    for req in (mb.Request(7, 1, mb.READ_HOLDING, 100, 4),
                mb.Request(8, 2, mb.WRITE_SINGLE, 0, 1, (0xFFEC,)),
                mb.Request(9, 3, mb.WRITE_MULTIPLE, 2, 3, (480, 45, 60))):
        assert mb.parse_request(mb.build_request(req)) == req


@pytest.mark.parametrize("frame", [
    b"\x00\x01\x00\x00\x00\x06\x01\x03\x00\x00",                    # length field longer than PDU
    b"\x00\x01\x00\x01\x00\x06\x01\x03\x00\x00\x00\x01",            # protocol id != 0
    b"\x00\x01\x00\x00\x00\x06\x01\x03\x00\x00\x00\x00",            # read count 0
    b"\x00\x01\x00\x00\x00\x09\x01\x10\x00\x00\x00\x02\x02\x00\x01",  # byte count != 2 * count
])
def test_malformed_frames_rejected(frame):
    with pytest.raises(mb.ModbusError):
        mb.parse_request(frame)


def test_unsupported_function_is_illegal_function():
    frame = struct.pack(">HHHBBHH", 1, 0, 6, 1, 5, 0, 0xFF00)   # FC5 write coil
    with pytest.raises(mb.ModbusError) as e:
        mb.parse_request(frame)
    assert e.value.code == mb.ILLEGAL_FUNCTION


def test_signed_scaled_registers():
    sp = BY_NAME["setpoint_c"]
    for v in (-30.0, -0.5, 0.0, 4.0, 50.0):
        assert decode(sp, encode(sp, v)) == v


@pytest.fixture
def store_server():
    regs = {u: {a: 0 for a in range(10)} for u in (1, 2)}

    def handler(req):
        bank = regs.get(req.unit)
        if bank is None:
            raise mb.ModbusError(mb.ILLEGAL_ADDRESS)
        if req.fc == mb.READ_HOLDING:
            return [bank[a] for a in range(req.address, req.address + req.count)]
        for i, v in enumerate(req.values):
            bank[req.address + i] = v
        return None

    srv = mb.ModbusServer(handler).start()
    yield srv, regs
    srv.stop()


def test_own_client_against_own_server(store_server):
    srv, regs = store_server
    c = mb.ModbusClient("127.0.0.1", srv.port)
    c.write_single(1, 0, 40)
    c.write_multiple(2, 2, [480, 45])
    assert c.read_holding(1, 0, 1) == [40]
    assert (regs[2][2], regs[2][3]) == (480, 45)
    with pytest.raises(mb.ModbusError) as e:
        c.read_holding(9, 0, 1)
    assert e.value.code == mb.ILLEGAL_ADDRESS
    c.close()


def test_pymodbus_client_interop(store_server):
    client_mod = pytest.importorskip("pymodbus.client")
    srv, regs = store_server
    c = client_mod.ModbusTcpClient("127.0.0.1", port=srv.port)
    assert c.connect()
    try:
        assert not c.write_register(0, 0xFFEC, device_id=1).isError()          # -2.0 °C
        assert not c.write_registers(3, [45, 60], device_id=2).isError()
        rr = c.read_holding_registers(0, count=5, device_id=2)
        assert not rr.isError() and rr.registers == [0, 0, 0, 45, 60]
        assert decode(BY_NAME["setpoint_c"], c.read_holding_registers(0, count=1, device_id=1).registers[0]) == -2.0
        assert c.read_holding_registers(0, count=1, device_id=9).isError()
    finally:
        c.close()
    assert regs[1][0] == 0xFFEC
