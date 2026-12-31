"""Run every scenario of sim_kicad.py (plus datasheet worst-case variants) and check LED/buzzer states."""
import subprocess, json, sys, os
HERE = os.path.dirname(os.path.abspath(__file__))
PY = r'C:\Program Files\KiCad\10.0\bin\python.exe'
ON = 1e-3   # LED/buzzer counted as ON above 1 mA

def run(scen, **kw):
    args = [PY, os.path.join(HERE, 'sim_kicad.py'), scen] + [f'{k}={v}' for k, v in kw.items()]
    out = subprocess.run(args, cwd=HERE, capture_output=True, text=True).stdout.strip().splitlines()[-1]
    r = json.loads(out)
    if 'error' in r:
        raise RuntimeError(r['error'][-800:])
    return json.load(open(os.path.join(HERE, f'simk_{scen}.json')))['data']

def at(d, sig, t):
    ts = d['time']
    i = min(range(len(ts)), key=lambda k: abs(ts[k] - t))
    return d[sig][i]

def state(d, ref, t):
    return at(d, 'I_' + ref, t) > ON

def blinks(d, ref, t0, t1):
    ts, v = d['time'], d['I_' + ref]
    n, prev = 0, None
    for t, x in zip(ts, v):
        if t0 <= t <= t1:
            s = x > ON
            if prev is not None and s != prev: n += 1
            prev = s
    return n

NAMES = {'D1': 'POWER', 'D4': 'CHILD', 'D5': 'DOOR', 'D2': 'WARN1', 'D3': 'ALARM', 'D6': 'HOT', 'BZ1': 'BUZZER'}
results = []
def expect(tag, d, t, **want):
    """want: ref=True/False, or ref='blink'"""
    for ref, w in want.items():
        if w == 'blink':
            n = blinks(d, ref, t, t + 4)
            ok = n >= 4
            got = f'{n} edges in 4 s'
        elif w is False:
            ts = d['time']; mx = max(v for tt, v in zip(ts, d['I_' + ref]) if t <= tt <= t + 0.9)
            got = 'on' if mx > ON else 'off'; ok = got == 'off'
        else:
            got = state(d, ref, t); ok = got == w
            got = 'on' if got else 'off'
        results.append((tag, t, NAMES[ref], 'blink' if w == 'blink' else ('on' if w else 'off'), got, ok))

def story(tag, **kw):
    d = run('story', **kw)
    expect(tag, d, 1.0, D1=True, D4=False, D5=False, D2=False, D3=False, D6=False, BZ1=False)
    expect(tag, d, 2.5, D4=True)
    expect(tag, d, 5.0, D5=True, D2=False, D3=False)            # driver gets in: door pulse only
    expect(tag, d, 17.0, D5=False, D2=False)                     # pulse over (11 s +20 %)
    expect(tag, d, 21.0, D5=True, D2=True, D3=False)             # driver leaves: first warning
    expect(tag, d, 28.0, D2=True)
    expect(tag, d, 34.5, D2=False)
    expect(tag, d, 35.0, D3='blink', BZ1=False)                  # second warning blinks, not hot yet
    expect(tag, d, 42.0, D6=False, BZ1=False)                    # ADC code 15 (0.30 V): below threshold
    expect(tag, d, 47.0, D6=True, BZ1=True, D3='blink')          # ADC code 17 (0.35 V): hot -> buzzer
    expect(tag, d, 56.0, D3=False, BZ1=False, D6=True, D4=True)  # RESET clears the alarm
    expect(tag, d, 62.0, D4=False)                                # child removed
    return d

d = story('story (typical)')
lat = d
story('story: 555 VOH min 2.75 V, caps -20%', voh555=2.75, cscale=0.8)
story('story: caps +20%', cscale=1.2)

d = run('no_child')
expect('no child', d, 5, D4=False, D5=True); expect('no child', d, 22, D2=False, D5=True)
expect('no child', d, 36, D3=False, BZ1=False, D6=True)

d = run('quick_door')
expect('door in+out within 5 s', d, 9, D5=True)
expect('door in+out within 5 s', d, 15, D2=True, D3=False)
expect('door in+out within 5 s', d, 30, D3='blink')

d = run('child_removed')
expect('child removed in warning', d, 26, D4=False, D3=False)
expect('child removed in warning', d, 36, D3=False)
expect('child removed in warning', d, 42, D4=True, D3=False)

for ic in (0, 1):
    tag = f'power-up, flip-flops start at {ic}, 50 ms ramp'
    d = run('powerup', ffic=ic, latic=ic, ramp=0.05)
    expect(tag, d, 1, D1=True, D2=False, D3=False, D5=False)
    expect(tag, d, 25, D4=True, D2=False, D3=False, BZ1=False)
tag = 'power-up, U6 555 starts with output high'
d = run('powerup', u6glitch=1)
expect(tag, d, 25, D4=True, D3=False, BZ1=False)
expect(tag, d, 32, D3=False)
for idle in (0, 255):
    tag = f'ADC never started, outputs stuck at {idle}'
    d = run('no_adc_start', adcidle=idle, adcnostart=1)
    expect(tag, d, 2, D6=False)
d = run('power_off')
expect('ON/OFF switched off at 10 s', d, 5, D1=True, D4=True, D6=True)
expect('ON/OFF switched off at 10 s', d, 12, D1=False, D4=False, D6=False)

# ---------------- proposed fix: R6 1M -> 100k (1.1 s door pulse), U2/U6 pin 4 -> RST_N ----------------
def story_fix(tag, **kw):
    d = run('story', fix=1, **kw)
    expect(tag, d, 1.0, D1=True, D4=False, D5=False, D2=False, D3=False, D6=False, BZ1=False)
    expect(tag, d, 2.5, D4=True)
    expect(tag, d, 3.5, D5=True)
    expect(tag, d, 5.0, D5=False, D2=False, D3=False)
    expect(tag, d, 20.5, D5=True, D2=True)
    expect(tag, d, 23.5, D2=True)
    expect(tag, d, 28.0, D2=False)
    expect(tag, d, 29.0, D3='blink', BZ1=False)
    expect(tag, d, 42.0, D6=False, BZ1=False)
    expect(tag, d, 47.0, D6=True, BZ1=True, D3='blink')
    expect(tag, d, 56.0, D3=False, BZ1=False, D6=True, D4=True)
    expect(tag, d, 62.0, D4=False)
story_fix('FIX story (typical)')
story_fix('FIX story: 555 VOH min, caps -20%', voh555=2.75, cscale=0.8)
story_fix('FIX story: caps +20%', cscale=1.2)
d = run('quick_door', fix=1)
expect('FIX door in+out within 5 s', d, 9, D2=True)
expect('FIX door in+out within 5 s', d, 20, D3='blink')
d = run('no_child', fix=1)
expect('FIX no child', d, 21, D2=False); expect('FIX no child', d, 36, D3=False, BZ1=False)
d = run('powerup', u6glitch=1, fix=1)
expect('FIX power-up, U6 555 starts with output high', d, 25, D4=True, D3=False, BZ1=False)
d = run('power_off', fix=1)
expect('FIX ON/OFF', d, 5, D1=True); expect('FIX ON/OFF', d, 12, D1=False, D4=False)

w = max(len(r[0]) for r in results)
fails = 0
for tag, t, n, want, got, ok in results:
    fails += not ok
    print(f"{'PASS' if ok else 'FAIL'}  {tag:<{w}}  t={t:>5}s  {n:<7} want {want:<5} got {got}")
print(f'\n{len(results) - fails}/{len(results)} checks passed')
