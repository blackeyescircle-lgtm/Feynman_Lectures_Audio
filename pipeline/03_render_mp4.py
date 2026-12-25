import argparse
import json
import os
import subprocess

def render_mp4(m4a_path: str, bi_srt_path: str, out_mp4: str):
    probe = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", m4a_path],
        capture_output=True, text=True, check=True,
    )
    dur = float(probe.stdout.strip()) + 0.05
    srt_dir = os.path.dirname(bi_srt_path)
    srt_name = os.path.basename(bi_srt_path)
    cmd = [
        "ffmpeg", "-y",
        "-f", "lavfi", "-i", f"color=c=#141820:s=1280x720:r=10:d={dur:.2f}",
        "-i", m4a_path,
        "-vf", f"subtitles=filename={srt_name}:force_style='FontName=Microsoft YaHei,FontSize=20,PrimaryColour=&H00FFFFFF,OutlineColour=&H00000000,BorderStyle=1,Outline=2,Shadow=1,MarginV=36'",
        "-c:v", "libx264", "-preset", "veryfast", "-tune", "stillimage", "-crf", "24", "-pix_fmt", "yuv420p",
        "-c:a", "copy", "-shortest",
        out_mp4,
    ]
    subprocess.run(cmd, cwd=srt_dir, check=True)
    print("Rendered:", out_mp4)

if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--m4a", required=True)
    p.add_argument("--srt", required=True)
    p.add_argument("--out", required=True)
    args = p.parse_args()
    render_mp4(args.m4a, args.srt, args.out)
