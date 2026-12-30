"""CLI: adoption-gate check <proposal.json> [--workdir D] [--registry F] [--rejected F]
       adoption-gate hash <target.py>   (file sha + invariant hash, for manifests)
Exit code 0 = adopted, 1 = rejected, 2 = usage error."""
import json
import os
import sys

from .gate import file_sha, invariant_hash, run_gate


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv:
        print(__doc__)
        return 2
    cmd, rest = argv[0], argv[1:]
    if cmd == "hash":
        with open(rest[0], encoding="utf-8") as fh:
            text = fh.read()
        print(json.dumps({"file": rest[0], "file_sha": file_sha(rest[0]),
                          "invariant_hash": invariant_hash(text)}, sort_keys=True))
        return 0
    if cmd == "check":
        opts = {"workdir": ".", "registry": "adopted.jsonl", "rejected": "rejected.jsonl"}
        positional = []
        i = 0
        while i < len(rest):
            if rest[i] in ("--workdir", "--registry", "--rejected"):
                opts[rest[i][2:]] = rest[i + 1]
                i += 2
            else:
                positional.append(rest[i])
                i += 1
        with open(positional[0], encoding="utf-8") as fh:
            manifest = json.load(fh)
        verdict = run_gate(manifest, workdir=opts["workdir"],
                           registry=opts["registry"], rejected=opts["rejected"])
        print(json.dumps(verdict, sort_keys=True, indent=1))
        return 0 if verdict["adopted"] else 1
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main())
