#!/usr/bin/env python3
"""Run the revision's detector experiments unattended, surviving usage limits.

Runs each configuration of the queue with run_eval.py --resume. When run_eval stops
because the usage limit was hit (exit 75), the queue pauses, probes the model every
15 minutes with a one-word request, and resumes from the first unfinished contract
once the limit has reset. A login failure (exit 76) or more than 5% of contracts
failing for any other reason stops the queue for a human.

Progress goes to results/revision/<queue>/queue.log, one line per 20 contracts.

    python3 revision_run_queue.py ablation
"""
import json, os, re, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
SAMPLES = os.path.join(HERE, 'results', 'exp200', 'samples_200.json')
MODEL = 'claude-opus-5'
QUEUES = {
    'ablation': [('step2_libraries', 'abl2_libraries'),
                 ('step4_anchorslice', 'slice_r1'),
                 ('step3_notags', 'abl3_notags'),
                 ('step1_comments', 'abl1_comments')],
}
PROBE_EVERY = 15 * 60


def log(qlog, msg):
    line = time.strftime('%Y-%m-%d %H:%M:%S') + '  ' + msg
    print(line, flush=True)
    with open(qlog, 'a') as f:
        f.write(line + '\n')


def probe():
    """True once the model answers a trivial request without an error."""
    try:
        p = subprocess.run(['claude', '-p', '--model', MODEL, '--output-format', 'json', '--tools', ''],
                           input='Reply with the single word OK.', capture_output=True, text=True,
                           timeout=180)
        j = json.loads(p.stdout[p.stdout.find('{'):])
        return not j.get('is_error'), str(j.get('result', ''))[:160]
    except Exception as e:  # noqa: BLE001
        return False, str(e)[:160]


def finished(out):
    if not os.path.exists(out):
        return False
    j = json.load(open(out))
    return 'summary' in j and j['summary'].get('contracts_evaluated', 0) + j['summary'].get('contracts_failed', 0) >= 200


def run_one(name, mod, outdir, qlog):
    out = os.path.join(outdir, name + '.json')
    slog = os.path.join(outdir, name + '.log')
    cmd = [sys.executable, os.path.join(HERE, 'run_eval.py'), '--samples', SAMPLES, '--out', out,
           '--model', MODEL, '--prompt', 'calibrated5', '--slice', '--slicer', mod, '--resume']
    while not finished(out):
        log(qlog, f'{name}: running')
        done = agree = 0
        with open(slog, 'a') as lf:
            p = subprocess.Popen(cmd, cwd=HERE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
            for line in p.stdout:
                lf.write(line); lf.flush()
                m = re.search(r'\[(\d+)/(\d+)\].*agree (\d)/8', line)
                if m:
                    done += 1; agree += int(m.group(3))
                    if done % 20 == 0:
                        log(qlog, f'{name}: {done}/{m.group(2)} contracts this session, '
                                  f'agreement so far {agree / (8 * done):.3f}')
                if 'FAILED' in line or 'UNPARSEABLE' in line:
                    log(qlog, f'{name}: call failed -> {line.strip()[:120]}')
                if 'STOPPED' in line:
                    log(qlog, f'{name}: {line.strip()[:200]}')
            rc = p.wait()
        if rc == 75:
            log(qlog, f'{name}: PAUSED - usage limit reached; probing every {PROBE_EVERY // 60} min')
            while True:
                time.sleep(PROBE_EVERY)
                ok, msg = probe()
                if ok:
                    log(qlog, f'{name}: limit has reset - RESUMING')
                    break
                log(qlog, f'{name}: still limited ({msg})')
            continue
        if rc == 76:
            log(qlog, f'{name}: STOPPED - login expired; run `claude` and /login, then restart the queue')
            sys.exit(2)
        if rc != 0:
            log(qlog, f'{name}: run_eval exited with {rc}; retrying once in 60 s')
            time.sleep(60)
            continue
    j = json.load(open(out))
    s = j['summary']
    failed = s.get('contracts_failed', 0)
    if failed and not getattr(run_one, f'retried_{name}', False):
        setattr(run_one, f'retried_{name}', True)
        log(qlog, f'{name}: {failed} contracts failed; retrying them once')
        os.replace(out, out + '.partial')          # run_eval resumes from the checkpoint
        return run_one(name, mod, outdir, qlog)
    log(qlog, f"{name}: DONE - agreement {s['label_agreement']}, failed {failed}, "
              f"tokens {s['tokens']['total_tokens']:,}, cost ${s['cost_usd']:.2f}")
    if failed > 10:
        log(qlog, f'{name}: more than 5% of contracts failed - stopping the queue for review')
        sys.exit(3)


def main():
    q = sys.argv[1] if len(sys.argv) > 1 else 'ablation'
    outdir = os.path.join(HERE, 'results', 'revision', q)
    os.makedirs(outdir, exist_ok=True)
    qlog = os.path.join(outdir, 'queue.log')
    log(qlog, f'QUEUE {q}: ' + ', '.join(n for n, _ in QUEUES[q]))
    ok, msg = probe()
    if not ok:
        log(qlog, f'pre-check failed: {msg}')
        sys.exit(2)
    log(qlog, f'pre-check ok: model {MODEL} answers')
    for name, mod in QUEUES[q]:
        run_one(name, mod, outdir, qlog)
    log(qlog, f'QUEUE {q}: ALL DONE')


if __name__ == '__main__':
    main()
