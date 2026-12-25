import argparse
import difflib
import os
import re

def ts_to_sec(ts: str) -> float:
    h, m, rest = ts.split(":")
    s, ms = rest.split(",")
    return int(h) * 3600 + int(m) * 60 + int(s) + int(ms) / 1000.0

def sec_to_ts(sec: float) -> str:
    sec = max(0.0, sec)
    ms_total = round(sec * 1000)
    ms = ms_total % 1000
    s_total = ms_total // 1000
    s = s_total % 60
    m_total = s_total // 60
    return f"{m_total // 60:02d}:{m_total % 60:02d}:{s:02d},{ms:03d}"

def parse_srt(path: str):
    with open(path, encoding="utf-8", errors="replace") as f:
        blocks = re.split(r"\r?\n\r?\n+", f.read().strip())
    items = []
    for b in blocks:
        lines = b.splitlines()
        if len(lines) >= 3 and "-->" in lines[1]:
            t1, t2 = [x.strip() for x in lines[1].split("-->")]
            txt = " ".join(l.strip() for l in lines[2:]).strip()
            if txt:
                items.append((ts_to_sec(t1), ts_to_sec(t2), txt))
    return items

def parse_speech_segments(silence_log: str, total_dur: float = 7200.0):
    with open(silence_log, encoding="utf-8", errors="replace") as f:
        slog = f.read()
    sil_starts = [float(x) for x in re.findall(r"silence_start:\s*([0-9.]+)", slog)]
    sil_ends = [float(x) for x in re.findall(r"silence_end:\s*([0-9.]+)", slog)]
    dur_m = re.findall(r"Duration:\s*(\d+):(\d+):([0-9.]+)", slog)
    if dur_m:
        h, m, s = dur_m[0]
        total_dur = int(h) * 3600 + int(m) * 60 + float(s)
    speech_segs = []
    cur = 0.0
    for ss, se in zip(sil_starts, sil_ends):
        if ss > cur + 0.02:
            speech_segs.append((cur, ss))
        cur = max(cur, se)
    if total_dur > cur + 0.02:
        speech_segs.append((cur, total_dur))
    return speech_segs, total_dur

def has_speech_overlap(s: float, e: float, speech_segs) -> bool:
    for a, b in speech_segs:
        if min(e, b) - max(s, a) > 0.08:
            return True
    return False

def wrap_two_lines(words_list, max_chars=42):
    text = " ".join(words_list)
    if len(text) <= max_chars:
        return [text]
    best = None
    best_score = 1e9
    for k in range(1, len(words_list)):
        l1 = " ".join(words_list[:k])
        l2 = " ".join(words_list[k:])
        if len(l1) <= max_chars and len(l2) <= max_chars:
            score = abs(len(l1) - len(l2))
            if score < best_score:
                best_score = score
                best = [l1, l2]
    return best

def align_and_resplit(raw_srt: str, words_srt: str, silence_log: str, out_en_srt: str, corrected_txt: str = ""):
    raw_items = parse_srt(raw_srt)
    word_items = parse_srt(words_srt)
    speech_segs, total_dur = parse_speech_segments(silence_log)

    # Filter out segments with zero actual speech overlap (e.g., silence hallucinations)
    # Also collapse consecutive identical opening/hallucinated lines > 3 times in a row
    filtered_segs = []
    repeat_run = 0
    prev_norm = ""
    for s, e, txt in raw_items:
        if not has_speech_overlap(s, e, speech_segs):
            continue
        cur_norm = re.sub(r"\W+", "", txt.lower())
        if cur_norm == prev_norm:
            repeat_run += 1
        else:
            repeat_run = 1
            prev_norm = cur_norm
        if repeat_run > 4:
            continue
        filtered_segs.append((s, e, txt))

    if corrected_txt and os.path.exists(corrected_txt):
        with open(corrected_txt, encoding="utf-8") as f:
            corr_lines = [ln.strip() for ln in f if ln.strip()]
        corr_segs = [(0.0, 0.0, ln) for ln in corr_lines]
    else:
        corr_segs = filtered_segs

    clean_words = [(s, e, w.strip()) for s, e, w in word_items if w.strip()]

    def norm_tok(w: str) -> str:
        return re.sub(r"[^a-z0-9']+", "", w.lower())

    corr_tokens = []
    for seg_idx, (_, _, txt) in enumerate(corr_segs):
        for t in txt.split():
            corr_tokens.append((t, seg_idx))

    ref_norms = [norm_tok(w) for _, _, w in clean_words]
    corr_norms = [norm_tok(t) for t, _ in corr_tokens]
    sm = difflib.SequenceMatcher(None, corr_norms, ref_norms, autojunk=False)
    aligned_times = [None] * len(corr_tokens)
    matched = 0
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            for k in range(i2 - i1):
                aligned_times[i1 + k] = (clean_words[j1 + k][0], clean_words[j1 + k][1])
                matched += 1
        elif tag == "replace":
            t_a, t_b = clean_words[j1][0], clean_words[j2 - 1][1]
            n = i2 - i1
            for k in range(n):
                aligned_times[i1 + k] = (t_a + (t_b - t_a) * (k / n), t_a + (t_b - t_a) * ((k + 1) / n))

    for i in range(len(aligned_times)):
        if aligned_times[i] is None:
            prev_t = next((aligned_times[p][1] for p in range(i - 1, -1, -1) if aligned_times[p] is not None), 0.0)
            next_idx = i + 1
            while next_idx < len(aligned_times) and aligned_times[next_idx] is None:
                next_idx += 1
            next_t = aligned_times[next_idx][0] if next_idx < len(aligned_times) else prev_t + 0.3
            span = next_idx - i
            step = max(0.05, (next_t - prev_t) / max(1, span))
            for k in range(span):
                if i + k < len(aligned_times) and aligned_times[i + k] is None:
                    aligned_times[i + k] = (prev_t + k * step, prev_t + (k + 1) * step)

    def split_into_cues(tok_indices):
        if not tok_indices:
            return []
        words_list = [corr_tokens[i][0] for i in tok_indices]
        t0, t1 = aligned_times[tok_indices[0]][0], aligned_times[tok_indices[-1]][1]
        wrapped = wrap_two_lines(words_list, 42)
        if wrapped is not None and (t1 - t0) <= 6.8:
            return [(t0, t1, wrapped)]
        if len(tok_indices) == 1:
            return [(t0, t1, [words_list[0][:42]])]
        n = len(tok_indices)
        best_k, best_prio = n // 2, -1e9
        for k in range(max(1, int(n * 0.25)), min(n, int(n * 0.75) + 1)):
            prev_w = corr_tokens[tok_indices[k - 1]][0]
            cur_w = corr_tokens[tok_indices[k]][0].lower()
            gap = aligned_times[tok_indices[k]][0] - aligned_times[tok_indices[k - 1]][1]
            prio = 3 if prev_w.endswith((",", ";", "--", ":")) else (2.5 if gap >= 0.25 else (2 if cur_w in {"and", "but", "or", "so", "because", "which", "that", "when", "if", "where", "although", "while", "then"} else 1))
            prio -= abs(k - n / 2) / n * 0.5
            if prio > best_prio:
                best_prio, best_k = prio, k
        return split_into_cues(tok_indices[:best_k]) + split_into_cues(tok_indices[best_k:])

    sentences, cur_sent = [], []
    for idx, (tok, seg_idx) in enumerate(corr_tokens):
        cur_sent.append(idx)
        next_gap = (aligned_times[idx + 1][0] - aligned_times[idx][1]) if idx + 1 < len(corr_tokens) else 0.0
        seg_end = (idx + 1 == len(corr_tokens)) or (corr_tokens[idx + 1][1] != seg_idx)
        if (
            (tok.endswith((".", "?", "!")) and tok.lower() not in {"mr.", "mrs.", "dr.", "st."})
            or next_gap > 1.5
            or (seg_end and seg_idx < 6)
        ):
            sentences.append(cur_sent)
            cur_sent = []
    if cur_sent:
        sentences.append(cur_sent)

    clamped = []
    for sent in sentences:
        for s, e, lines in split_into_cues(sent):
            ov = [(a, b) for a, b in speech_segs if b > s + 0.02 and a < e - 0.02]
            if ov:
                cs, ce = max(s, ov[0][0]), min(e, ov[-1][1])
                if ce > cs + 0.15:
                    s, e = cs, ce
            clamped.append([s, e, lines])

    for i in range(len(clamped)):
        if i > 0 and clamped[i][0] < clamped[i - 1][1] + 0.04:
            if clamped[i - 1][1] - clamped[i - 1][0] > 1.2:
                clamped[i - 1][1] = clamped[i][0] - 0.04
            else:
                clamped[i][0] = clamped[i - 1][1] + 0.04
        if clamped[i][1] <= clamped[i][0]:
            clamped[i][1] = clamped[i][0] + 1.0

    i = 0
    while i < len(clamped):
        dur = clamped[i][1] - clamped[i][0]
        if dur < 1.0:
            need = 1.0 - dur
            next_s = clamped[i + 1][0] - 0.04 if i + 1 < len(clamped) else total_dur
            add_after = min(need, max(0.0, next_s - clamped[i][1]))
            clamped[i][1] += add_after
            rem = 1.0 - (clamped[i][1] - clamped[i][0])
            if rem > 0.001:
                prev_e = clamped[i - 1][1] + 0.04 if i > 0 else 0.0
                clamped[i][0] -= min(rem, max(0.0, clamped[i][0] - prev_e))
                rem = 1.0 - (clamped[i][1] - clamped[i][0])
            if rem > 0.001 and i + 1 < len(clamped) and (clamped[i + 1][1] - clamped[i + 1][0]) > 1.3:
                b = min(rem, (clamped[i + 1][1] - clamped[i + 1][0]) - 1.1)
                clamped[i][1] += b
                clamped[i + 1][0] += b
                rem = 1.0 - (clamped[i][1] - clamped[i][0])
            if rem > 0.001 and i > 0 and (clamped[i - 1][1] - clamped[i - 1][0]) > 1.3:
                b = min(rem, (clamped[i - 1][1] - clamped[i - 1][0]) - 1.1)
                clamped[i - 1][1] -= b
                clamped[i][0] -= b
            if (clamped[i][1] - clamped[i][0]) < 1.0 - 1e-4:
                merged = False
                if i + 1 < len(clamped) and (clamped[i + 1][1] - clamped[i][0]) <= 7.0:
                    w = wrap_two_lines((" ".join(clamped[i][2]) + " " + " ".join(clamped[i + 1][2])).split(), 42)
                    if w is not None:
                        clamped[i] = [clamped[i][0], clamped[i + 1][1], w]
                        clamped.pop(i + 1)
                        merged = True
                if not merged and i > 0 and (clamped[i][1] - clamped[i - 1][0]) <= 7.0:
                    w = wrap_two_lines((" ".join(clamped[i - 1][2]) + " " + " ".join(clamped[i][2])).split(), 42)
                    if w is not None:
                        clamped[i - 1] = [clamped[i - 1][0], clamped[i][1], w]
                        clamped.pop(i)
                        i -= 1
                        merged = True
                if merged:
                    continue
        i += 1

    for i in range(len(clamped)):
        if clamped[i][1] - clamped[i][0] > 7.0:
            clamped[i][1] = clamped[i][0] + 7.0
        if i > 0 and clamped[i][0] < clamped[i - 1][1] + 0.04:
            clamped[i][0] = clamped[i - 1][1] + 0.04

    with open(out_en_srt, "w", encoding="utf-8") as f:
        for idx, (s, e, lines) in enumerate(clamped, 1):
            f.write(f"{idx}\n{sec_to_ts(s)} --> {sec_to_ts(e)}\n" + "\n".join(lines) + "\n\n")

    print(f"Aligned {matched}/{len(corr_tokens)} ({matched/max(1,len(corr_tokens))*100:.1f}%), Cues={len(clamped)}")

if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--dir", required=True)
    p.add_argument("--code", required=True)
    args = p.parse_args()
    align_and_resplit(
        os.path.join(args.dir, f"FLP_{args.code}.en.raw.srt"),
        os.path.join(args.dir, f"FLP_{args.code}.words.srt"),
        os.path.join(args.dir, f"FLP_{args.code}.silencedetect.log"),
        os.path.join(args.dir, f"FLP_{args.code}.en.srt"),
        os.path.join(args.dir, f"FLP_{args.code}.en.corrected.txt"),
    )
