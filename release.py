"""Deterministic, explicit allowlist. Refuse symlinks and existing releases."""
from pathlib import Path
from hashlib import sha256
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

BASE = Path(__file__).resolve().parent
FILES = """
README.md ACCEPTANCE.md REPORT.md release.py verify.py kerfplan.py
index.html .nojekyll benchmark.py dependencies/audit.lock
tests/original.py tests/test_batch.py tests/browser.py tests/milp_audit.py
examples/frame2.json examples/frame3.json examples/labels.json
evidence/base/outcomes.json evidence/base/timing.json evidence/benchmark.json
evidence/frame2/plan.json evidence/frame2/best-fit.json evidence/frame2/pieces.csv
evidence/frame2/sheet.svg
dependencies/.python-version dependencies/requirements.lock
src/audit.py src/model.py src/plan.py src/solver.py src/ticket.py
tests/oracle.py tests/test_core.py
examples/frame.json examples/first-tie.json examples/threshold.json examples/trap.json
results/timing.json results/outcomes.json results/witnesses.json
results/nominal-only.json results/corrupted.json results/infeasible.json
""".split()
FILES += [f'results/{sample}/{output}' for sample in ('frame','threshold','trap')
          for output in ('plan.json','best-fit.json','pieces.csv','sheet.svg','run.txt')]


def main():
    contents = {}
    for name in sorted(FILES):
        p = BASE/name
        if p.resolve() != p or not p.is_file():
            raise ValueError(name)
        contents[name] = p.read_bytes()
    contents['MANIFEST.sha256'] = ''.join(
        f'{sha256(data).hexdigest()}  {name}\n' for name, data in contents.items()).encode()
    dest = BASE/'deliverables'
    dest.mkdir(exist_ok=True)
    if dest.resolve() != dest:
        raise ValueError(dest)
    path = dest/'KerfPlan.zip'
    with ZipFile(path, 'x') as z:
        for name, data in contents.items():
            entry = ZipInfo('KerfPlan/'+name, (2026,12,26,22,43,0))
            entry.create_system = 3
            entry.external_attr = 0o100644 << 16
            z.writestr(entry, data, compress_type=ZIP_DEFLATED, compresslevel=9)
    print(sha256(path.read_bytes()).hexdigest(), path.name)


if __name__ == '__main__':
    main()
