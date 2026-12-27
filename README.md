# Feynman Lectures Audio with Bilingual Subtitles

《费曼物理学讲义》（*The Feynman Lectures on Physics*）原始讲座音频、中英双语字幕及硬字幕视频合集。

## 收录内容

- `Vol1_Freshman_1-52/`：第一卷全 54 讲（`01`–`52`，含 `34A`、`41A`）
- `Vol2_Electromagnetism_and_Matter_S1-S41/`：第二卷全 41 讲（`S01`–`S41`）
- `Vol3_Quantum_Mechanics_S42-S64/`：第三卷全 22 讲（`S42`–`S64`，含 `S53A`）

> 全三卷共收录 **117 讲**（54 + 41 + 22）；其中第一卷 `.srt` 字幕已额外附带超出高中词汇表的英文单词行内中文注释（`单词（中文释义）`）。

## 目录文件说明

每个课程文件夹内均包含与原始音频同名对应的 3 个文件：

1. `<讲名>.m4a`：原始讲座音频（Git LFS 托管）
2. `<讲名>.srt`：中英双语字幕（UTF-8 BOM，中文在上、英文在下），与 `.m4a` 同名以便播放器自动加载
3. `<讲名>.zh-en.mp4`：已集成硬编码中英双语字幕的视频（1280×720、10 fps、H.264 + AAC 原音轨封装，Git LFS 托管）；文件名保留 `.zh-en` 后缀，避免播放器重复加载外挂 `.srt` 字幕

## 克隆与下载

本仓库音频与视频文件由 Git LFS 托管，克隆前请先安装 Git LFS：

```bash
git lfs install
git clone git@github.com:blackeyescircle-lgtm/Feynman_Lectures_Audio.git
```

## 音频来源 (Audio Source)

本仓库所有原始讲课音频均来自加州理工学院（Caltech）官方发布的《费曼物理学讲义》课程原始录音：
- Hugging Face 数据集：[NoeFlandre/feynman-audio-lectures-dataset](https://huggingface.co/datasets/NoeFlandre/feynman-audio-lectures-dataset)
- 原课程网站：[The Feynman Lectures on Physics (Caltech)](https://www.feynmanlectures.caltech.edu/)
