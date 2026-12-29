# Parcel Voice · 语音查单助手

A caller switches orders just as the carrier stops responding. When they say “try again,” which order does the assistant look up? Parcel Voice keeps the new reference and withholds the previous order’s delivery date.

用户刚换了订单号，物流查询就超时了。再说一句“重试”，助手应该查哪一单？Parcel Voice 会记住新单号，避免把上一单的送达时间误报给用户。

**[32-second video](https://raw.githubusercontent.com/samuelnnorto-crypto/parcel-voice/main/docs/parcel-voice-demo.mp4) · [One-page case study](docs/case-study.pdf) · [Recorded turns](evidence/voice-trace.json)**<br>
**[32 秒演示视频](https://raw.githubusercontent.com/samuelnnorto-crypto/parcel-voice/main/docs/parcel-voice-demo.mp4) · [单页英文案例](docs/case-study.pdf) · [四轮运行记录](evidence/voice-trace.json)**

[![The assistant remembers order 4821 and looks up its delivery window · 沿用 4821 号订单并查询预计送达时间](docs/delivery-window.png)](https://raw.githubusercontent.com/samuelnnorto-crypto/parcel-voice/main/docs/parcel-voice-demo.mp4)

The 32-second recording uses synthetic voices, fictional order data and shortened pauses. It comes from a real local test run. English [captions](docs/parcel-voice-demo.en.srt) are available separately.

视频展示本机实际运行结果，使用合成语音和虚构订单，缩短了等待停顿。提供单独的[英文字幕文件](docs/parcel-voice-demo.en.srt)。

A local English order desk built with Python and FastAPI. It accepts speech, prerecorded samples or a short typed question. It reads two fictional orders and has no account, payment or write access.

本机英语查单原型，使用 Python 和 FastAPI。可通过录音、内置语音样例或文字发起查询。工具只有两条虚构订单的读取权限，没有接入账户、支付或写入操作。

## Try the demo / 快速演示

After setup, use **Start.cmd** to open the demo. Keep the console open while trying the page. If your browser does not open, use the local address printed in the console. To shut down, press **Ctrl+C** in the console and close the demo tab.

完成下方安装步骤后，双击项目目录下的 **Start.cmd**。使用期间保留终端窗口。如果网页没有自动打开，用浏览器访问终端打印的本机地址。结束时在终端按 **Ctrl+C**，再关掉演示网页。

Click **01 → 02 → 03 → 04** in order. Wait for each reply. The sample buttons send the actual synthetic caller audio through speech recognition. Use **New conversation** to clear the remembered order and restore the simulated timeout.

依次点击 **01 → 02 → 03 → 04**，每轮等回复结束。按钮播放合成来电音频，并把音频交给语音识别。点 **New conversation** 可清掉本次的订单记忆，并复位超时模拟。

| Turn<br>轮次 | Example<br>问题 | Expected result<br>预期结果 |
|---|---|---|
| 01 | Check order 4821<br>查询 4821 号订单 | In transit<br>4821 已出库 |
| 02 | When will it arrive?<br>什么时候送到？ | Friday, 2–4 PM<br>沿用 4821，查询送达时间 |
| 03 | What about 7316?<br>那 7316 呢？ | The carrier times out and no date is given<br>切换为 7316，首次查询超时，不借用上一单的时间 |
| 04 | Can you try again?<br>能再试一次吗？ | Ready for pickup at the Oak Street counter<br>重试同一订单，返回可自取 |

For a new input, type a short question in English or press **Speak**. Microphone access is optional. To use it, grant the browser permission, say the four digits separately and click **Stop and ask** within 15 seconds. This is turn-based speech, so let playback finish before recording. Audio output is synthesized. If the browser blocks playback, use the audio control below the answer.

自行试用时，输入简短的英文问题或按 **Speak**。麦克风是可选项。需要时在浏览器允许录音，把四位数字逐个读出，在 15 秒内按 **Stop and ask**。本版采用轮次对话，录音前请等上一条合成回复播完。若浏览器限制自动播放，可用回复下的音频控件。

## How it works / 实现原理

Whisper tiny.en transcribes local audio. The quantized Qwen2.5 1.5B model selects a structured intent. Python validates the four-digit reference, stores it per conversation and calls a single read-only function, `lookup_order`. For a successful result the model chooses an approved response for that record. A failed lookup goes through a fixed fallback. Kokoro produces the spoken reply. The demo runs on the CPU.

Whisper tiny.en 在本机识别音频，量化的 Qwen2.5 1.5B 选择结构化意图。Python 校验四位订单号，在每次会话内单独记忆，并调用唯一的只读函数 `lookup_order`。成功时模型在该条结果可用的回复中选择，查询失败时走固定兜底。Kokoro 生成语音。该原型使用 CPU 运行。

The web app binds only to the local computer. It keeps up to 12 conversations in memory and expires them after 15 minutes of inactivity. The order desk's routine logs contain the intent, reference source, outcome and elapsed time. The web app does not save microphone recordings. Use only synthetic data. The model service is local and has no production authentication. Do not expose either port to the Internet.

网页仅供本机使用，最多保存 12 个内存会话，闲置 15 分钟后失效。查单流程的常规日志记录意图、单号来源、处理结果和耗时。网页程序不保存麦克风录音。请仅用虚构数据。模型服务只在本机提供，未配置生产环境身份验证，请勿将任何一个端口暴露到公网。

![The simulated timeout for order 7316 returns no date · 7316 号订单模拟超时，没有返回日期](docs/lookup-timeout.png)

## Run on Windows / 在 Windows 上运行

The repository excludes the Python environment, weights and model server. Use Windows x64 and Python 3.12. In PowerShell, open the cloned or extracted project directory and run the commands below. The preparation step fetches about 1.34 GB from the publishers listed in `assets.json`, then verifies SHA-256 checksums. Allow extra space for Python dependencies. The launcher never downloads missing models automatically.

仓库不包含 Python 环境、模型权重或模型运行程序。在 64 位 Windows 电脑上安装 Python 3.12，克隆仓库或解压后打开项目目录，在 PowerShell 执行下列命令。准备步骤将从 `assets.json` 列出的发布方获取约 1.34 GB 文件，并逐一核验 SHA-256。另需预留依赖安装空间。启动程序不会自动下载缺失模型。

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe prepare.py --download
.\Start.cmd --self-test
.\Start.cmd
```

Model sources are [Qwen2.5 1.5B Instruct](https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF), [Whisper tiny.en](https://huggingface.co/Systran/faster-whisper-tiny.en), [Kokoro ONNX](https://github.com/thewh1teagle/kokoro-onnx/releases/tag/model-files-v1.0) and [llama.cpp](https://github.com/ggml-org/llama.cpp/releases/tag/b13793). Each dependency has its own license. This prototype has no metered API calls. A real carrier integration or hosted service would need separate configuration.

上述链接分别指向语言模型、语音识别模型、语音合成模型和推理引擎。第三方组件沿用各自许可。本机版未调用按量收费的 API，若将来接入真实物流系统或托管服务，需另行配置。

## Reproduce the checks / 复现测试

Run the first command in the source directory with Python 3.12. It uses test doubles and does not need models. The remaining commands require the models and a running launcher on the default ports. Run them in a second PowerShell window in a clean installation. The rehearsal writes WAV files and the synthetic conversation trace into its output directory.

第一个命令只使用测试替身，无需模型。其余命令适用于完成独立部署后，保持启动器按默认端口运行，在项目目录另开一个 PowerShell 窗口操作。演练脚本会在指定目录写入合成音频和对话记录。

```powershell
py -3.12 -m unittest discover -s .
.\.venv\Scripts\python.exe compare.py --out development.json
.\.venv\Scripts\python.exe validation.py --out validation.json
.\.venv\Scripts\python.exe rehearse.py --assets assets --out recording
```

The recorded run passed four synthetic speech turns. Twenty unit tests exercise state, error paths and guardrails. With identical inputs and model weights, changing the instructions improved routing on 12 development examples from 7 to 12 correct. On another 12 synthetic text requests kept separate from prompt editing, correct routes went from 9 to 12. The two text sets only measure intent routing. Inspect the [development examples](evidence/development.json), [additional examples](evidence/validation.json) and [voice trace](evidence/voice-trace.json). Results may vary with runtime and hardware.

已记录的四轮合成语音通过流程断言。20 项单元测试覆盖会话状态、异常与防护逻辑。使用相同输入和模型权重，调整提示词后，开发样例的意图判断从 7/12 提高到 12/12，另一组未参与改提示词的合成问题从 9/12 提高到 12/12。两组文本只衡量意图识别。可查看[开发样例](evidence/development.json)、[额外样例](evidence/validation.json)和[语音记录](evidence/voice-trace.json)。不同硬件与运行时可能产生差异。

In a [second run](evidence/validation-rerun.json), the same two totals were observed for the additional set. The baseline changed its choice on two requests, one in each direction. The revised prompt produced the same 12 choices. This is a small regression exercise and cannot establish accuracy on real calls.

在[第二次运行](evidence/validation-rerun.json)中，额外样例组两项总分相同。基础提示词有两道题的结果发生变化，一道由错变对，另一道由对变错。优化后 12 道题的结果都与首次运行一致。这项小样本回归测试无法确定真实通话中的准确率。

No training was performed. Real speakers, accents, background noise, telephone integration, live shipping data and production deployment have not been evaluated. Always confirm critical identifiers before connecting a real system.

未开展微调，也尚未验证真人发音、不同口音、嘈杂背景、电话接入、真实物流数据或生产部署。接入真实系统前，应增加关键标识复核和访问控制。

This is an independent portfolio project. I used Codex to assist with development, testing and documentation.

这是一个独立作品集项目，开发、测试和文档编写使用了 Codex 辅助。
