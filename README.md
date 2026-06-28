# autosub

**给一个链接,自动出字幕**:优先抓现成字幕;抓不到就下载音频(没有独立音频就下视频抽音轨),再调 [`asr`](../asr) 做语音识别生成字幕。

```
URL
 ├─ ① 找现成字幕 (yt-dlp;优先人工 > 自动;按语言偏好)  → 找到则转 SRT,完成
 ├─ ② 否则下载纯音频 (yt-dlp bestaudio) ;无独立音频流则下视频
 ├─ ③ ffmpeg 抽 16k 单声道 wav
 └─ ④ 调 `asr transcribe` → 字幕文件 (srt/text/json)
```

支持 yt-dlp 覆盖的 1000+ 站点(YouTube、Bilibili、Twitter…)。依赖 [`yt-dlp`](https://github.com/yt-dlp/yt-dlp) + `ffmpeg` + `asr`。

## 安装

```bash
cd autosub && uv sync                 # 或 pip install -e .
# 需要: ffmpeg (sudo apt install ffmpeg) + asr (cd ../asr && uv tool install .)
```

> 国内装包:`export UV_HTTP_TIMEOUT=600 UV_INDEX_URL=https://pypi.tuna.tsinghua.edu.cn/simple`
> YouTube 等需要网络可达(必要时挂代理);B 站等国内站点直连即可。

## 用法

```bash
# 优先抓中/英文字幕,没有就 ASR
autosub "https://www.youtube.com/watch?v=XXXX"

# 强制走 ASR(忽略现成字幕)
autosub "https://.../watch?v=XXXX" --no-subs -l en

# 只要自动字幕也接受
autosub "https://..." --prefer any --sub-lang zh,en

# 指定输出名 / 模型 / 保留音频
autosub "https://..." -o myvideo -m whisper-base-int8 --keep-audio
```

成功后**输出文件路径会打印到 stdout**,字幕内容写到 `<标题>.srt`。

## 选项

| 选项 | 说明 | 默认 |
|------|------|------|
| `--sub-lang <a,b>` | 优先的字幕语言 | `zh,en` |
| `--prefer <manual\|auto\|any>` | 字幕来源优先级(自动字幕会自动去重) | `any` |
| `--no-subs` | 跳过字幕搜索,直接 ASR | 关 |
| `-f, --format <text\|srt\|json>` | 输出格式 | `srt` |
| `-o, --output <BASE>` | 输出文件名(无扩展名) | 视频标题 |
| `-m, --model <ID>` | 传给 asr 的模型 | asr 默认 |
| `-l, --language <LANG>` | 强制 ASR 语言 | 自动 |
| `--resume <auto\|on\|off>` | 传给 asr(长音频断点续传) | `auto` |
| `--asr-bin <PATH>` | asr 可执行文件 | `asr` |
| `--keep-audio` | 保留下载的音频为 `<base>.wav` | 关 |
| `-q, --quiet` | 只输出结果路径 | 关 |

## 结构

```
src/autosub/
  cli.py      typer CLI + 管线编排(字幕→音频→ASR)
  yt.py       yt-dlp 封装:元数据、字幕发现/下载/转 srt、音频下载
  asr_run.py  subprocess 调 asr CLI(解耦)
```

## License

MIT
