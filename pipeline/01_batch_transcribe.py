import argparse
import csv
import json
import os
import subprocess
import sys
import time

INDEX_CSV = r"C:\Users\86188\Desktop\feman\Feynman_Lectures_Audio\README_index.csv"
AUDIO_ROOT = r"C:\Users\86188\Desktop\feman\Feynman_Lectures_Audio"
OUT_ROOT = r"C:\Users\86188\Desktop\feman\Transcripts_And_Subtitles"
TMP_DIR = r"C:\Users\86188\Desktop\feman\pipeline\_tmp"
STATE_FILE = r"C:\Users\86188\Desktop\feman\pipeline\transcribe_state.json"

WHISPER_CLI = r"C:\msys64\mingw64\bin\whisper-cli.exe"
WHISPER_MODEL = r"C:\Users\86188\.cache\whisper\ggml-large-v3-turbo.bin"

def load_state():
    if os.path.exists(STATE_FILE):
        with open(STATE_FILE, encoding="utf-8") as f:
            return json.load(f)
    return {}

def save_state(state):
    os.makedirs(os.path.dirname(STATE_FILE), exist_ok=True)
    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=2)

def process_one(row, state):
    code = row["true_code"]
    folder = row["output_folder"]
    m4a_path = os.path.join(AUDIO_ROOT, folder, row["output_filename"])
    out_dir = os.path.join(OUT_ROOT, folder, code)
    os.makedirs(out_dir, exist_ok=True)
    os.makedirs(TMP_DIR, exist_ok=True)

    raw_prefix = os.path.join(out_dir, f"FLP_{code}.en.raw")
    words_prefix = os.path.join(out_dir, f"FLP_{code}.words")
    silence_log = os.path.join(out_dir, f"FLP_{code}.silencedetect.log")
    wav_path = os.path.join(TMP_DIR, f"FLP_{code}.wav")

    if (
        os.path.exists(raw_prefix + ".srt")
        and os.path.exists(words_prefix + ".srt")
        and os.path.exists(silence_log)
    ):
        state[code] = {"status": "transcribed", "dir": out_dir}
        save_state(state)
        return "skipped"

    t0 = time.time()
    print(f"[{code}] Converting to 16kHz WAV: {row['output_filename']}", flush=True)
    subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-i", m4a_path, "-ar", "16000", "-ac", "1", "-c:a", "pcm_s16le", wav_path],
        check=True,
    )

    print(f"[{code}] Running silencedetect...", flush=True)
    with open(silence_log, "w", encoding="utf-8") as sf:
        subprocess.run(
            ["ffmpeg", "-v", "info", "-i", wav_path, "-af", "silencedetect=noise=-38dB:d=0.25", "-f", "null", "-"],
            stdout=subprocess.DEVNULL,
            stderr=sf,
            check=True,
        )

    print(f"[{code}] Whisper pass 1 (sentence SRT/TXT)...", flush=True)
    subprocess.run(
        [WHISPER_CLI, "-m", WHISPER_MODEL, "-f", wav_path, "-l", "en", "-osrt", "-otxt", "-of", raw_prefix, "-np"],
        check=True,
    )

    print(f"[{code}] Whisper pass 2 (word-level -ml 1 -sow)...", flush=True)
    subprocess.run(
        [WHISPER_CLI, "-m", WHISPER_MODEL, "-f", wav_path, "-l", "en", "-ml", "1", "-sow", "-osrt", "-of", words_prefix, "-np"],
        check=True,
    )

    if os.path.exists(wav_path):
        os.remove(wav_path)

    elapsed = round(time.time() - t0, 1)
    state[code] = {"status": "transcribed", "dir": out_dir, "elapsed_sec": elapsed}
    save_state(state)
    print(f"[{code}] Done in {elapsed}s.", flush=True)
    return "done"

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--vol", default="all", help="Filter folder prefix: Vol1, Vol2, Vol3, or all")
    parser.add_argument("--limit", type=int, default=0, help="Max lectures to transcribe in this run (0 = unlimited)")
    parser.add_argument("--codes", default="", help="Comma-separated specific codes, e.g. 1,2,3")
    args = parser.parse_args()

    with open(INDEX_CSV, encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))

    if args.codes:
        wanted = {c.strip() for c in args.codes.split(",") if c.strip()}
        rows = [r for r in rows if r["true_code"] in wanted]
    elif args.vol != "all":
        rows = [r for r in rows if r["output_folder"].startswith(args.vol)]

    state = load_state()
    done_cnt = 0
    for r in rows:
        res = process_one(r, state)
        if res == "done":
            done_cnt += 1
            if args.limit > 0 and done_cnt >= args.limit:
                print(f"Reached limit={args.limit}, stopping.")
                break

if __name__ == "__main__":
    main()
