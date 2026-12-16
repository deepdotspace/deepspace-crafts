# 在 DeepSpace 上运行 Dramake

本分支默认的执行入口是 DeepSpace。所有付费的图片、镜头、配音、配乐与转写都通过 `deepspace integrations invoke` 调用，用户无需 fal、ElevenLabs 或其他服务商的密钥，费用按服务商成本计入其 DeepSpace 账户。故事、设定、质检和剪辑仍在本地完成（Python 与 ffmpeg）。Dramake 其余部分不变：用户仍可选择其他执行入口，本文件只是这一入口的路由卡。

## 开始之前

先运行 `deepspace auth whoami`。如果失败，请用户运行：

```bash
npm install -g deepspace
deepspace auth login
```

## 路由卡（2026-12-15 用 `fal/get-model` 核实）

每次运行前用 `fal/get-model` 复核。fal 限流时 `runnable` 可能暂时显示 `false`，稍候再查，不要据此判定模型不存在。

| Dramake 需求 | DeepSpace 调用 | 标价 | 说明 |
|---|---|---|---|
| 角色、道具、场景母版 | `fal/run-model` `google/nano-banana-3` | 2K 每张约 $0.07 | 纯文生图；每条提示词都写明"恰好 N 个角色""无文字、无标志"。 |
| 参考锁定的关键帧与首帧 | `fal/run-model` `google/nano-banana-3/edit` | 1K 每张约 $0.05–0.07 | `image_urls` 传入已批准的角色设定图，并说明设定图只控制身份。 |
| 经济档镜头（Seedance 2.0 Fast 级） | `bytedance/seedance-2.0/mini/image-to-video` | 每千 token $0.007，720p 约 $0.15/秒 | 4–15 秒，480p 或 720p；是否生成音频价格相同。 |
| 平衡档镜头 | `bytedance/seedance-2.0/fast/image-to-video` · `bytedance/seedance-2.0/us/image-to-video` | 每千 token $0.0112 · $0.014 | `/us/` 只有标准版 2.0，mini 与 fast 没有。 |
| 多参考镜头 | `bytedance/seedance-2.0/mini/reference-to-video` | 每千 token $0.007 | |
| Seedance 2.5 级（高价值对白、编辑/延长） | `bytedance/seedance-2.5/image-to-video` · `/reference-to-video` · `/flash/...` · `/us/...` | 每千 token $0.0214（flash $0.014） | |
| Wan 3 级长段落 | `alibaba/wan-3.0/image-to-video` · `/reference-to-video` · `alibaba/wan-3.0-prime/...` | $0.05/秒 | |
| MiniMax H3 级高光插入 | `minimax/h3/image-to-video` · `minimax/h3-max/image-to-video` | $0.05/秒（H3） | |
| Kling 3 Omni 级 | `fal-ai/kling-video/o3/standard/reference-to-video` | $0.14/秒 | |
| 角色配音（外部配音） | `elevenlabs/generate-speech` · `elevenlabs/generate-speech-with-timestamps` | 每字符 $0.000052；`eleven_v3`、`eleven_v4`、`eleven_multilingual_v2` 为两倍 | 返回 data URL。`eleven_v3` 支持 `[whispers]`、`[crying]` 等音频标签。 |
| 选角 | `elevenlabs/list-voices` | $0.0013 | ElevenLabs 默认音色（Jessica、Chris、Laura、Lily、Sarah 等）将于 2026-12-31 下线，调用时会返回 `warning`。常驻角色请选择没有该提示的音色。 |
| 台词与成片 ASR 核对 | `fal-ai/elevenlabs/speech-to-text/scribe-v2` | 每分钟 $0.008 | 带说话人分离与逐词时间戳。 |
| 配乐底 | `cassetteai/music-generator` | 每分钟 $0.02 | 输入 `prompt` 与秒数 `duration`。 |

Seedance token 约为 `宽 × 高 × 24 fps × 秒数 / 1024`，720×1280 每秒约 21,600 token。按单位或按分钟计价的模型要求 `maxCostUsd` 冻结额不低于 $2，结算时按实际成本释放。

## 辅助脚本

`scripts/deepspace_media.py` 已内置下述调用规则，每个任务输出一行 JSON（`request_id`、`url`、`out`、`cost_usd`），可直接抄入 `generation-jobs.csv`。本地文件以 data URL 内联发送。加 `--dry-run` 可在付费前展示完整请求。

```bash
python3 scripts/deepspace_media.py image --prompt-file cast.txt --aspect 16:9 --out refs/cast-sheet.jpg
python3 scripts/deepspace_media.py image --prompt-file s1.txt --ref refs/cast-sheet.jpg --resolution 1K --out frames/s1.jpg
python3 scripts/deepspace_media.py video --image frames/s1.jpg --prompt-file m1.txt --duration 4 --out shots/s1.mp4
python3 scripts/deepspace_media.py speech --model eleven_v3 --voice VOICE_ID --text "[whispers] Meet me at the hideaway." --out audio/l4.mp3
python3 scripts/deepspace_media.py transcribe deliverables/final.wav
python3 scripts/deepspace_media.py result REQUEST_ID --out shots/s1.mp4   # 恢复任务，绝不重复提交
```

`costUsd` 在 `COMPLETED` 后几秒才结算，之后的轮询不再返回，因此脚本会短暂补查并输出一次，请立即记入花费台账。Seedance 的费用是确定的（token × 单价），漏记时可按成片时长重算。

## 原始 CLI 调用

把请求体写入文件并用 `-f` 传入。不要把用户文本放进单引号 `-d '...'`，一个撇号就会破坏引号。

```bash
cat > body.json <<'EOF'
{"model_id": "bytedance/seedance-2.0/mini/image-to-video",
 "input": {"prompt": "...", "image_url": "https://...", "duration": "4", "resolution": "720p",
           "aspect_ratio": "9:16", "generate_audio": true},
 "maxCostUsd": 3}
EOF
deepspace integrations invoke fal/run-model --json -y -f body.json        # -> data.jobId
echo '{"request_id": "<jobId>"}' > poll.json
deepspace integrations invoke fal/get-result --json -y -f poll.json       # 直到 data.status 为 COMPLETED
```

媒体地址在 `data.output`（`images[0].url` 或 `video.url`）。语音返回 `data.audioUrl` 形式的 data URL，解码成文件即可。

## 调用规则

- **轮询：** 必须有上限，图片 5 分钟、视频 20 分钟；`FAILED`、`ERROR`、`CANCELLED` 视为终态。
- **重试：** 只有平台明确拒绝（429、限流）时才重新提交付费请求。超时或 "fetch failed" 让任务进入 `unknown`（见 [production-operations-and-recovery.md](production-operations-and-recovery.md)）：按 request id 恢复，绝不盲目重提。
- **OpenAI：** 不要走 `openai/*` 或 `speech/*`，改用上表中 fal 托管的等价模型。

## 流程：参考锁定的竖屏微短剧

2026-12-15 的两部示例片就是这样完成的：各约 32 秒、9:16、六个镜头，含一次重拍，每集约 $4.5–5。

1. 先批准故事、段落计划与台词，再写 `cost-plan.csv` 并运行 `estimate_cost.py`。
2. 用 Nano Banana 3 生成一张角色设定图：所有常驻角色并排全身、纯色背景、写明角色数量、无文字。
3. 每个镜头用 Nano Banana 3 Edit 生成首帧，设定图是唯一参考。付费生成动态之前，并排检查所有首帧的身份、服装与角色数量。
4. 为每个角色选定一个不会下线的 ElevenLabs 音色，生成台词并用 Scribe 核对。按台词长度定镜头时长（2.5 秒台词配 4 秒镜头）。
5. 用 Seedance 2.0 mini（720p、`generate_audio: true`）驱动每张已批准首帧，并把原句写进提示词（`says: "..."`），模型会让对应角色的嘴型跟随它自己的朗读。批量生成前先检查第一个镜头的画面与结算费用。
6. 剪辑时转写每个镜头的原生音频，找到台词起点，把 ElevenLabs 台词放在该处，并丢弃原生音轨，避免第二个声音混入。加配乐底，标题与字幕在后期添加（铁律 7）。
7. 转写最终混音、检查联系表，然后运行 `check_export.py --require-audio`。

## 2026-12-15 实测观察（各跑一次，不作保证）

- 以一张角色设定图作为唯一 `image_urls` 参考，三个水果角色与三个动物角色在各自六张首帧中保持一致，Seedance mini 在运动中也保持住了。
- 把台词写进提示词后，Seedance 自己的朗读在全部十一个对白镜头中与剧本逐字一致，其首词时间可作为放置 ElevenLabs 台词的可靠锚点。
- 穿西装的杜宾保镖被画出人手（一个镜头和一张替换首帧），穿西装的猫则保持白色猫爪。凡是穿衣动物的镜头都要检查手部；去掉狗或让爪子出画即可解决。
- 扁脸波斯猫在一个特写中口鼻变长；服装与道具仍让观众认得出她。

