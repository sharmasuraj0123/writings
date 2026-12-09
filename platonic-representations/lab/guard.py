#!/usr/bin/env python3
"""guard.py — run one lab command without risking the container (cgroup cap 8 GB RAM, 2 CPUs, no swap).

Usage:  python3 -I ~/prh-ref/lab/guard.py [--job-mb 3000] [--secs 900] -- <cmd> [args...]

- runs <cmd> in its own process group at nice 19, with OMP/MKL/torch thread counts = 1
- every second: sums RSS of the job's process group; reads the container's non-reclaimable memory
  (anon + shmem from /sys/fs/cgroup/memory.stat)
- kills the job's process group (SIGTERM, then SIGKILL after 5 s) if job RSS > --job-mb, or container
  anon+shmem > 6500 MB, or wall time > --secs; exits 137 and prints why on stderr
- otherwise exits with the command's own status. Peak job RSS is printed on stderr at the end.
Only the job's own process group is ever signalled.
"""
import os, signal, subprocess, sys, time

def arg(name, default):
    if name in sys.argv[1:sys.argv.index('--')]:
        return int(sys.argv[sys.argv.index(name) + 1])
    return default

if '--' not in sys.argv:
    sys.exit(__doc__)
JOB_MB = arg('--job-mb', 3000)
SECS = arg('--secs', 900)
CONTAINER_MB = 6500
cmd = sys.argv[sys.argv.index('--') + 1:]

env = dict(os.environ, OMP_NUM_THREADS='1', MKL_NUM_THREADS='1', OPENBLAS_NUM_THREADS='1',
           TOKENIZERS_PARALLELISM='false', TORCH_NUM_THREADS='1')

def pgid_rss_mb(pgid):
    total = 0
    for pid in os.listdir('/proc'):
        if not pid.isdigit():
            continue
        try:
            if os.getpgid(int(pid)) != pgid:
                continue
            with open(f'/proc/{pid}/statm') as f:
                total += int(f.read().split()[1]) * os.sysconf('SC_PAGE_SIZE')
        except (ProcessLookupError, FileNotFoundError, PermissionError, OSError):
            pass
    return total // 1048576

def container_mb():
    try:
        st = dict(l.split() for l in open('/sys/fs/cgroup/memory.stat'))
        return (int(st.get('anon', 0)) + int(st.get('shmem', 0))) // 1048576
    except OSError:
        return 0

p = subprocess.Popen(['nice', '-n', '19'] + cmd, env=env, start_new_session=True)
pgid = p.pid
t0, peak, why = time.time(), 0, None
while p.poll() is None:
    rss = pgid_rss_mb(pgid); peak = max(peak, rss); cont = container_mb()
    if rss > JOB_MB:
        why = f'job RSS {rss} MB > {JOB_MB} MB'
    elif cont > CONTAINER_MB:
        why = f'container anon+shmem {cont} MB > {CONTAINER_MB} MB'
    elif time.time() - t0 > SECS:
        why = f'wall time > {SECS} s'
    if why:
        os.killpg(pgid, signal.SIGTERM)
        try:
            p.wait(5)
        except subprocess.TimeoutExpired:
            os.killpg(pgid, signal.SIGKILL); p.wait()
        print(f'[guard] KILLED: {why} (peak job RSS {peak} MB)', file=sys.stderr)
        sys.exit(137)
    time.sleep(1)
print(f'[guard] done rc={p.returncode} wall={time.time()-t0:.0f}s peak_job_rss={peak}MB', file=sys.stderr)
sys.exit(p.returncode)
