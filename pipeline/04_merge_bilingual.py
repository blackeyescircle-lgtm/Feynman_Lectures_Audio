import argparse
import json
import os
import re

def merge_and_check(en_srt: str, chunk_glob_prefix: str, n_chunks: int, out_bi_srt: str):
    blocks = re.split(r"\r?\n\r?\n+", open(en_srt, encoding="utf-8").read().strip())
    en_cues = [(int(b.splitlines()[0]), b.splitlines()[1], b.splitlines()[2:]) for b in blocks]
    zh_map = {}
    for i in range(1, n_chunks + 1):
        with open(f"{chunk_glob_prefix}_{i}.json", encoding="utf-8") as f:
            for item in json.load(f):
                zh_map[int(item["id"])] = item["zh"].strip()

    missing = [cid for cid, _, _ in en_cues if cid not in zh_map or not zh_map[cid]]
    if missing:
        raise RuntimeError(f"Missing zh IDs ({len(missing)}): {missing[:10]}")

    bad_zh = [
        (cid, zh_map[cid])
        for cid, _, _ in en_cues
        if len(zh_map[cid].splitlines()) > 2 or any(len(l) > 28 for l in zh_map[cid].splitlines())
    ]
    if bad_zh:
        raise RuntimeError(f"Line/char limit violation ({len(bad_zh)}): {bad_zh[:3]}")

    with open(out_bi_srt, "w", encoding="utf-8-sig") as f:
        for cid, ts, en_lines in en_cues:
            f.write(f"{cid}\n{ts}\n{zh_map[cid]}\n" + "\n".join(en_lines) + "\n\n")
    print(f"Merged OK: {len(en_cues)} cues -> {out_bi_srt}")

if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--en-srt", required=True)
    p.add_argument("--prefix", required=True)
    p.add_argument("--chunks", type=int, required=True)
    p.add_argument("--out", required=True)
    args = p.parse_args()
    merge_and_check(args.en_srt, args.prefix, args.chunks, args.out)
