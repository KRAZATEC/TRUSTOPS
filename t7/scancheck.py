import os
import subprocess
import time
from pathlib import Path
from fixtures import pdf
from scanner import scan
from runner import sealed,measure

config=Path("/tmp/clamd.conf")
config.write_text("""DatabaseDirectory /clam/var/lib/clamav
LocalSocket /tmp/clamd.sock
Foreground yes
MaxThreads 2
MaxScanTime 30000
StreamMaxLength 10M
MaxFileSize 10M
MaxScanSize 60M
AlertExceedsMax yes
""")
daemon=subprocess.Popen(["/clam/lib/ld-musl-x86_64.so.1","--library-path","/clam/usr/lib:/clam/lib",
                         "/clam/usr/sbin/clamd","-c",str(config)],env={"TZ":"UTC"})
try:
    for _ in range(240):
        if Path("/tmp/clamd.sock").exists():
            break
        assert daemon.poll() is None
        time.sleep(1)
    with sealed(pdf()) as f:
        start=time.monotonic()
        result=scan(f,"/tmp/clamd.sock")
        assert result["verdict"]=="clean" and result["sha256"]==measure(f)["sha256"]
        assert time.monotonic()-start<=30
        print("ClamAV private INSTREAM PASS",result["signature_version"],round(time.monotonic()-start,3))
    if os.getenv("T9_CAPACITY")=="1":
        from capacity import qualify
        qualify(context)
    elif os.getenv("T7_CHECK")=="1":
        from test_extraction import exercise
        exercise(context)
finally:
    daemon.terminate()
    # Shutdown releases the whole signature database after all scans have ended.
    # The per-scan and worker deadlines remain independent of process teardown.
    try:
        daemon.wait(timeout=90)
    except subprocess.TimeoutExpired:
        daemon.kill()
        daemon.wait()
        raise
