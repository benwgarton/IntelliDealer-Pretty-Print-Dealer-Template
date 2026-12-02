"""Read-only Host Resources and Printer MIB entries for Dolly's virtual print intake."""
import ipaddress
import socket
import sys
import time

DEVICE = (1, 3, 6, 1, 2, 1, 25, 3, 2, 1)
PRINTER = (1, 3, 6, 1, 2, 1, 25, 3, 5, 1)
GENERAL = (1, 3, 6, 1, 2, 1, 43, 5, 1, 1)
MODEL_RESPONSE = b'\x02ZT220-200dpi,V72.20.22Z,8,4096KB\x03\r\n'


def intake_ready(endpoint):
    """A complete model reply exercises the RAW receiver's admission check without a job."""
    try:
        with socket.create_connection(endpoint, timeout=0.6, source_address=(endpoint[0], 0)) as connection:
            connection.sendall(b'~HI\r\n')
            with connection.makefile('rb') as reader:
                return reader.readline(len(MODEL_RESPONSE)) == MODEL_RESPONSE
    except OSError:
        return False


def entries(table, ready):
    if table == 'printer':
        return {GENERAL + (16, 1): ('string', 'DOLLY PRINTER')}
    return {
        DEVICE + (1, 1): ('integer', '1'),
        DEVICE + (2, 1): ('objectid', '.1.3.6.1.2.1.25.3.1.5'),
        DEVICE + (3, 1): ('string', 'Dolly Print (Zebra ZT220 compatible)'),
        DEVICE + (4, 1): ('objectid', '.0.0'),
        DEVICE + (5, 1): ('integer', '2' if ready else '5'),
        PRINTER + (1, 1): ('integer', '3' if ready else '1'),
        PRINTER + (2, 1): ('octet', '00' if ready else '02'),
    }


def serve(table, endpoint):
    stream = sys.stdin
    checked_at = float('-inf')
    ready = False
    for line in stream:
        operation = line.strip()
        if not operation:
            break
        if operation == 'PING':
            print('PONG', flush=True)
            continue
        if operation not in ('get', 'getnext', 'set'):
            break
        oid = tuple(int(part) for part in stream.readline().strip().strip('.').split('.'))
        if operation == 'set':
            stream.readline()
            print('not-writable', flush=True)
            continue
        if table == 'host' and time.monotonic() - checked_at >= 2:
            ready = intake_ready(endpoint)
            checked_at = time.monotonic()
        values = entries(table, ready)
        if operation == 'getnext':
            oid = next((key for key in sorted(values) if key > oid), None)
        if oid not in values:
            print('NONE', flush=True)
        else:
            print('.' + '.'.join(map(str, oid)), *values[oid], sep='\n', flush=True)


if __name__ == '__main__':
    # Only the fixed configuration supplies these arguments. SNMP clients supply OIDs.
    table_name, address, port = sys.argv[1:]
    if table_name not in ('host', 'printer'):
        raise SystemExit('Unknown MIB table')
    local = ipaddress.IPv4Address(address)
    if local.is_unspecified or local.is_multicast:
        raise SystemExit('Expected the configured receiver IPv4 address')
    serve(table_name, (str(local), int(port)))
