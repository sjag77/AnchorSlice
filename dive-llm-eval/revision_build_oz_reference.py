#!/usr/bin/env python3
"""Build the reference set used to verify library collapse (revision, reviewer issue 9).

Every function in every .sol file of every final OpenZeppelin release (v1.0.0 to the
latest tag) is comment-stripped, whitespace-normalised and hashed. The revised
slicer collapses a library unit only if each of its functions hashes into this set,
i.e. the unit is byte-for-byte (modulo layout) an OpenZeppelin release.

    python3 revision_build_oz_reference.py   # -> data/external/oz_reference.json
"""
import hashlib, json, os, re, subprocess
import slice2_exp200 as S

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.join(HERE, 'data', 'external', 'oz.git')
OUT = os.path.join(HERE, 'data', 'external', 'oz_reference.json')


def norm(text):
    """layout-insensitive canonical form of a function's source"""
    t = re.sub(r'\s+', ' ', text).strip()
    t = re.sub(r'\s*([(){}\[\];,=<>!+\-*/%&|^?:.])\s*', r'\1', t)
    return re.sub(r'\buint\b', 'uint256', re.sub(r'\bint\b', 'int256', t))


def fn_hashes(src):
    lines = S.strip_comments(src).split('\n')
    out = []
    for fs, fe, _sig in S.functions(lines):
        body = '\n'.join(lines[fs:fe + 1])
        out.append(hashlib.sha1(norm(body).encode()).hexdigest())
    return out


def git(*a):
    return subprocess.run(['git', '-C', REPO, *a], capture_output=True, text=True,
                          errors='ignore').stdout


def main():
    tags = sorted((t for t in git('tag').split() if re.fullmatch(r'v\d+\.\d+\.\d+', t)),
                  key=lambda t: [int(x) for x in t[1:].split('.')])
    hashes, files = set(), 0
    for tag in tags:
        for path in git('ls-tree', '-r', '--name-only', tag).split('\n'):
            if not path.endswith('.sol') or not path.startswith('contracts/'):
                continue
            if '/mocks/' in path or '/test' in path.lower():
                continue
            hashes.update(fn_hashes(git('show', f'{tag}:{path}')))
            files += 1
    json.dump({'tags': tags, 'files_scanned': files, 'function_hashes': sorted(hashes)},
              open(OUT, 'w'))
    print(f'{len(tags)} release tags ({tags[0]} .. {tags[-1]}), {files} files, '
          f'{len(hashes)} distinct function implementations')


if __name__ == '__main__':
    main()
