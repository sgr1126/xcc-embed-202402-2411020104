"""Byte transports: real serial (pyserial or Win32), TCP, and a simulator.

The assignment asks for pyserial.  It is used when installed, but the gateway
must also start on a machine where pip is unavailable, so a small ctypes
backend speaks to the Win32 serial API directly.  Both expose the same four
methods, and the tests drive a fake device through the same interface, which
keeps the protocol code identical in every mode.
"""

from __future__ import annotations

import ctypes
import socket
import time
from ctypes import wintypes
from typing import List, Optional

BAUD_DEFAULT = 115200


class Transport:
    name = "transport"
    simulated = False

    def open(self) -> None:
        raise NotImplementedError

    def close(self) -> None:
        raise NotImplementedError

    def read(self, timeout: float = 0.05) -> bytes:
        raise NotImplementedError

    def write(self, data: bytes) -> None:
        raise NotImplementedError

    @property
    def is_open(self) -> bool:
        raise NotImplementedError


# ---------------------------------------------------------------------------
# pyserial backend
# ---------------------------------------------------------------------------


class PyserialTransport(Transport):
    def __init__(self, port: str, baud: int = BAUD_DEFAULT) -> None:
        self.port = port
        self.baud = baud
        self.name = "serial:%s" % port
        self._ser = None

    def open(self) -> None:
        import serial  # imported lazily: optional dependency

        self._ser = serial.Serial(self.port, self.baud, timeout=0.05)
        self._ser.reset_input_buffer()

    def close(self) -> None:
        if self._ser is not None:
            try:
                self._ser.close()
            finally:
                self._ser = None

    def read(self, timeout: float = 0.05) -> bytes:
        if self._ser is None:
            return b""
        self._ser.timeout = timeout
        data = self._ser.read(max(1, self._ser.in_waiting))
        return data or b""

    def write(self, data: bytes) -> None:
        if self._ser is None:
            raise IOError("port is closed")
        self._ser.write(data)
        self._ser.flush()

    @property
    def is_open(self) -> bool:
        return self._ser is not None and self._ser.is_open


# ---------------------------------------------------------------------------
# Win32 backend, no third party packages
# ---------------------------------------------------------------------------

GENERIC_READ = 0x80000000
GENERIC_WRITE = 0x40000000
OPEN_EXISTING = 3
INVALID_HANDLE_VALUE = ctypes.c_void_p(-1).value
PURGE_RXCLEAR = 0x0008
PURGE_TXCLEAR = 0x0004

_k32 = ctypes.WinDLL("kernel32", use_last_error=True) if hasattr(ctypes, "WinDLL") else None


class _DCB(ctypes.Structure):
    _fields_ = [
        ("DCBlength", wintypes.DWORD),
        ("BaudRate", wintypes.DWORD),
        ("flags", wintypes.DWORD),      # bit field block: fBinary .. fAbortOnError
        ("wReserved", wintypes.WORD),
        ("XonLim", wintypes.WORD),
        ("XoffLim", wintypes.WORD),
        ("ByteSize", wintypes.BYTE),
        ("Parity", wintypes.BYTE),
        ("StopBits", wintypes.BYTE),
        ("XonChar", ctypes.c_char),
        ("XoffChar", ctypes.c_char),
        ("ErrorChar", ctypes.c_char),
        ("EofChar", ctypes.c_char),
        ("EvtChar", ctypes.c_char),
        ("wReserved1", wintypes.WORD),
    ]


class _COMMTIMEOUTS(ctypes.Structure):
    _fields_ = [
        ("ReadIntervalTimeout", wintypes.DWORD),
        ("ReadTotalTimeoutMultiplier", wintypes.DWORD),
        ("ReadTotalTimeoutConstant", wintypes.DWORD),
        ("WriteTotalTimeoutMultiplier", wintypes.DWORD),
        ("WriteTotalTimeoutConstant", wintypes.DWORD),
    ]


class Win32SerialTransport(Transport):
    """Synchronous Win32 serial port.

    ReadIntervalTimeout = MAXDWORD makes ReadFile return immediately with the
    bytes already buffered, which suits a polling reader far better than a
    blocking read with a fixed timeout.
    """

    def __init__(self, port: str, baud: int = BAUD_DEFAULT) -> None:
        if _k32 is None:
            raise RuntimeError("Win32 serial backend is only available on Windows")
        self.port = port
        self.baud = baud
        self.name = "win32:%s" % port
        self._handle = None

    def open(self) -> None:
        path = "\\\\.\\%s" % self.port
        handle = _k32.CreateFileW(
            ctypes.c_wchar_p(path),
            GENERIC_READ | GENERIC_WRITE,
            0,
            None,
            OPEN_EXISTING,
            0,
            None,
        )
        if handle == INVALID_HANDLE_VALUE or handle is None:
            raise OSError(ctypes.get_last_error(), "cannot open %s" % self.port)

        dcb = _DCB()
        dcb.DCBlength = ctypes.sizeof(_DCB)
        if not _k32.GetCommState(handle, ctypes.byref(dcb)):
            _k32.CloseHandle(handle)
            raise OSError(ctypes.get_last_error(), "GetCommState failed")

        dcb.BaudRate = self.baud
        dcb.ByteSize = 8
        dcb.Parity = 0          # NOPARITY
        dcb.StopBits = 0        # ONESTOPBIT
        # 8N1, no flow control, DTR enabled, binary mode.
        dcb.flags = 0x00000011  # fBinary | fDtrControl=enable, RTS disabled

        if not _k32.SetCommState(handle, ctypes.byref(dcb)):
            _k32.CloseHandle(handle)
            raise OSError(ctypes.get_last_error(), "SetCommState failed")

        timeouts = _COMMTIMEOUTS(0xFFFFFFFF, 0, 50, 0, 1000)
        _k32.SetCommTimeouts(handle, ctypes.byref(timeouts))
        _k32.PurgeComm(handle, PURGE_RXCLEAR | PURGE_TXCLEAR)
        self._handle = handle

    def close(self) -> None:
        if self._handle:
            _k32.CloseHandle(self._handle)
            self._handle = None

    def read(self, timeout: float = 0.05) -> bytes:
        if not self._handle:
            return b""
        buf = ctypes.create_string_buffer(512)
        got = wintypes.DWORD(0)
        ok = _k32.ReadFile(self._handle, buf, 512, ctypes.byref(got), None)
        if not ok:
            err = ctypes.get_last_error()
            if err == 0:
                return b""
            raise OSError(err, "ReadFile failed")
        if got.value == 0:
            time.sleep(min(timeout, 0.02))
            return b""
        return buf.raw[: got.value]

    def write(self, data: bytes) -> None:
        if not self._handle:
            raise IOError("port is closed")
        written = wintypes.DWORD(0)
        ok = _k32.WriteFile(self._handle, data, len(data), ctypes.byref(written), None)
        if not ok:
            raise OSError(ctypes.get_last_error(), "WriteFile failed")

    @property
    def is_open(self) -> bool:
        return bool(self._handle)


def list_serial_ports() -> List[str]:
    """COM ports known to Windows, without opening any of them."""
    try:
        import winreg

        key = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"HARDWARE\DEVICEMAP\SERIALCOMM")
        ports = []
        index = 0
        while True:
            try:
                _name, value, _type = winreg.EnumValue(key, index)
            except OSError:
                break
            ports.append(str(value))
            index += 1
        return sorted(set(ports))
    except Exception:
        return []


# ---------------------------------------------------------------------------
# TCP backend: useful for a Wi-Fi bridge or for the simulator over the network
# ---------------------------------------------------------------------------


class TcpTransport(Transport):
    def __init__(self, host: str, port: int) -> None:
        self.host = host
        self.port = port
        self.name = "tcp:%s:%d" % (host, port)
        self._sock: Optional[socket.socket] = None

    def open(self) -> None:
        sock = socket.create_connection((self.host, self.port), timeout=2.0)
        sock.settimeout(0.05)
        self._sock = sock

    def close(self) -> None:
        if self._sock is not None:
            try:
                self._sock.close()
            finally:
                self._sock = None

    def read(self, timeout: float = 0.05) -> bytes:
        if self._sock is None:
            return b""
        self._sock.settimeout(timeout)
        try:
            return self._sock.recv(512)
        except socket.timeout:
            return b""

    def write(self, data: bytes) -> None:
        if self._sock is None:
            raise IOError("socket is closed")
        self._sock.sendall(data)

    @property
    def is_open(self) -> bool:
        return self._sock is not None


def make_transport(kind: str, **kwargs) -> Transport:
    if kind == "serial":
        port = kwargs["port"]
        try:
            import serial  # noqa: F401

            return PyserialTransport(port, kwargs.get("baud", BAUD_DEFAULT))
        except ImportError:
            return Win32SerialTransport(port, kwargs.get("baud", BAUD_DEFAULT))
    if kind == "tcp":
        return TcpTransport(kwargs["host"], kwargs["port"])
    raise ValueError("unknown transport kind: %s" % kind)
