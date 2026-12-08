"""Write four fictional CDK pages to stdout for a local commissioning test."""
import sys

def page(parts, item, detail, copies):
    identity = "32,120^A0N,25,24" if parts else "35,62^A0N,34,33"
    metadata = "32,192^A0N,25,24" if parts else "39,148^A0N,20,19"
    return (f"^XA\n^FT{identity}^FH\\^FD{item}^FS\n^FT{metadata}^FH\\^FD{detail}^FS\n"
            f"^B3N,N,70,N,N^FD{item}^FS\n^PQ{copies},0,1,Y^XZ").encode("ascii")

if __name__ == "__main__":
    sys.stdout.buffer.write(b"\f".join([page(True, "DEMO-1", "DEMO-A", 2),
                                       page(False, "000DEMO", "DEMO-SN", 1),
                                       page(True, "DEMO-1", "", 1),
                                       page(False, "ATT-DEMO", "ATT-SN", 1)]))
