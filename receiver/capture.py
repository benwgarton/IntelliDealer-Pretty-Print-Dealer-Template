"""On-site RAW receiver. Its only job destination is a directory on local disk."""
import argparse
from itertools import chain
import ipaddress
import logging
import os
import re
from pathlib import Path
import shutil
import socket
import socketserver
import time
import threading
import uuid

LIMIT = 1024 * 1024
MAX_FILES = 1024
MAX_SPOOL = 128 * LIMIT
MIN_FREE = 256 * LIMIT
log = logging.getLogger('dealer.capture')


def require_space(folder):
    count = 0
    size = 0
    ready = folder / "Ready"
    published = ready.iterdir() if ready.is_dir() else ()
    for path in chain(folder.iterdir(), published):
        if path.suffix in {'.prn', '.partial', '.received'}:
            try:
                size += path.stat().st_size
            except FileNotFoundError:
                continue
            count += 1
    if count >= MAX_FILES or size + LIMIT > MAX_SPOOL or shutil.disk_usage(folder).free < MIN_FREE + LIMIT:
        raise OSError('Spool capacity reached: archive retained files or free local space')


def save_original(folder, data):
    if not 0 < len(data) <= LIMIT:
        raise ValueError('Invalid spool length')
    job = uuid.uuid4().hex
    pending = folder / (job + '.partial')
    with pending.open('xb') as output:
        output.write(data)
        output.flush()
        os.fsync(output.fileno())
    ready = folder / 'Ready'
    destination = ready if ready.is_dir() else folder
    pending.replace(destination / (job + '.prn'))
    if os.name == 'posix':
        directory = os.open(destination, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(directory)
        finally:
            os.close(directory)
    return job


# Model and idle host-status framing measured on a ZT220.
# The virtual intake can report idle after the local spool admits this connection.
ZT220_REPLIES = {
    b'~HI': b'\x02ZT220-200dpi,V72.20.22Z,8,4096KB\x03\r\n',
    b'~HS': (b'\x02030,0,0,0259,000,0,0,0,000,0,0,0\x03\r\n'
             b'\x02001,0,0,0,1,2,4,0,00000000,1,000\x03\r\n'
             b'\x020000,0\x03\r\n'),
    b'! U1 getvar "device.product_name"': b'"ZT220"',
    b'! U1 getvar "usb.device.product_string"': b'"ZTC ZT220-203dpi ZPL"',
}


class ZT220Preamble:
    """Answer leading identification queries, then leave the entire print job opaque."""
    def __init__(self):
        self.answered = False
        self.finished = False

    def consume(self, data, respond):
        while data and not self.finished:
            if self.answered:
                # Model commands may be separated or terminated by CR/LF.
                separator = re.match(rb'[\r\n]+', data)
                if separator:
                    del data[:separator.end()]
                    continue
            for command, reply in ZT220_REPLIES.items():
                if len(data) < len(command) and command.startswith(data):
                    return  # A TCP segment can end in the middle of the command.
                if not data.startswith(command):
                    continue
                size = len(command)
                if command.startswith(b'!'):
                    if len(data) == size:
                        return
                    if data[size] not in b' \r\n':
                        continue
                    size += 1
                respond(reply)
                del data[:size]
                self.answered = True
                break
            else:
                self.finished = True


_publish_lock = threading.Lock()


class LocalJob(socketserver.BaseRequestHandler):
    def handle(self):
        if self.client_address[0] not in self.server.senders:
            return
        data = bytearray()
        preamble = ZT220Preamble()
        control_bytes = 0
        # The IBM writer can keep its initial connection open during a form reply.
        cdk_session = self.client_address[0] != self.server.server_address[0]
        deadline = time.monotonic() + (900 if cdk_session else 30)
        try:
            require_space(self.server.folder)
            if os.name == 'posix':
                ready = self.server.folder / 'Ready'
                destinations = [self.server.folder, ready] if ready.is_dir() else [self.server.folder]
                if any(not os.access(path, os.W_OK | os.X_OK) for path in destinations):
                    raise OSError('Capture directory is not writable')
            while len(data) <= LIMIT:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise TimeoutError('Capture session exceeded its time limit')
                self.request.settimeout(remaining if cdk_session else min(12, remaining))
                block = self.request.recv(min(65536, LIMIT + 1 - len(data)))
                if not block:
                    if data:
                        with _publish_lock:
                            require_space(self.server.folder)
                            job = save_original(self.server.folder, data)
                        log.info('Captured %s, %d bytes', job, len(data))
                        print('Captured', job, flush=True)
                    return
                data.extend(block)
                if not preamble.finished:
                    before = len(data)
                    preamble.consume(data, self.request.sendall)
                    control_bytes += before - len(data)
                    if control_bytes > 8192:
                        raise ValueError('Excessive model queries')
            raise ValueError('Job exceeded 1 MiB')
        except (OSError, ValueError) as exc:
            log.warning('Capture incomplete: %s', exc)


class InheritedReceiver(socketserver.ThreadingMixIn, socketserver.TCPServer):

    def __init__(self, listener):
        socketserver.BaseServer.__init__(self, listener.getsockname(), LocalJob)
        self.socket = listener
        # CDK opens its RAW connection before polling SNMP. The SNMP daemon
        # must be able to probe this listener while the CDK connection is idle.
        self.slots = threading.BoundedSemaphore(8)

    def process_request(self, request, client_address):
        self.slots.acquire()
        try:
            super().process_request(request, client_address)
        except BaseException:
            self.slots.release()
            raise

    def process_request_thread(self, request, client_address):
        try:
            super().process_request_thread(request, client_address)
        finally:
            self.slots.release()


def activated_receiver(folder, senders):
    if os.environ.get('LISTEN_PID') != str(os.getpid()) or os.environ.get('LISTEN_FDS') != '1':
        raise ValueError('Exactly one systemd listener required')
    allowed = {str(ipaddress.IPv4Address(value)) for value in senders}
    if not allowed or any(ipaddress.IPv4Address(value).is_unspecified or ipaddress.IPv4Address(value).is_multicast for value in allowed):
        raise ValueError('An exact sender IPv4 is required')
    with socket.socket(fileno=3) as listener:
        if listener.family != socket.AF_INET or not listener.getsockopt(socket.SOL_SOCKET, socket.SO_ACCEPTCONN):
            raise ValueError('Expected an IPv4 TCP listener')
        if ipaddress.IPv4Address(listener.getsockname()[0]).is_unspecified:
            raise ValueError('The receiver must bind a single local address')
        (folder / 'Ready').mkdir(exist_ok=True)
        with InheritedReceiver(listener) as server:
            server.folder = folder
            server.senders = allowed
            server.serve_forever()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--sender', action='append', required=True)
    parser.add_argument('--folder', type=Path, required=True)
    options = parser.parse_args()
    activated_receiver(options.folder, options.sender)
