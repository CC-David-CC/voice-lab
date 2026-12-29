# Local production notes

## Optional live controls

The foreground service listens on 127.0.0.1. Configuration comes from the operator. Use the directory `$XDG_CONFIG_HOME/voice-lab` or its fallback `~/.config/voice-lab`. Keep it private. Use `./voice-lab serve` to print the local URL without opening a browser. For a repeatable address, run `./voice-lab serve --port 8765` and open [Write and cast](http://localhost:8765/). The service accepts only localhost and 127.0.0.1 on the selected port. Generation requests must come from the same origin. Keep the process running while editing. The media edition also offers [the listening room](http://localhost:8765/Start%20Here.html).

**Voice audition.** Put the absolute path to a prepared speech runtime in `engine.json` under the key `runtime`. For an SSH worker add `host` and, if needed, `identity` and `known_hosts` pointing to existing local SSH files. Alternatively pass `--engine FILE`. Only an explicit Generate audition request sends the voice description and a fresh seed to that worker. The worker speaks a fixed, original English sentence. It creates a temporary audition and returns its audio. A saved audition includes the generated WAV, brief and model information. Keep these private.

**One spoken passage.** After preparing a private pilot with its own plan and samples, add the key `passage_runtime` to the engine configuration. Point this to the directory containing `work`, `environment`, the verified `plan.json`, the model and sample directories, manifests and `scripts/{design,read,passage}.py`. Copy `runtime/scripts/passage.py` into that scripts directory. Choose a catalog actor and a passage, then Generate reading. Only that passage, the actor ID and the take seed go to this worker. Listen for mistakes and truncation. Use up to 55 words and 360 characters per preview. Save the WAV separately. The playback control does not render an entire book or implement custom audition playback of your manuscript.

**Illustration.** Use `illustrator.json` or `--illustrator FILE` for an operator-controlled Chat Completions endpoint.

```json
{
  "endpoint": "http://127.0.0.1:8000/v1/chat/completions",
  "model": "your-installed-text-model"
}
```

An optional `token_command` is an array with the absolute path to a credential helper followed by its arguments. The helper must print a bearer token on stdout. This is private operator configuration. The browser cannot select the service or helper. A provider that supports reasoning controls can also use `reasoning_effort`. Endpoints outside loopback require HTTPS. Creating an alternate sends the edited prompt and any included example to the configured service, which may charge for inference. It has no tool calls. Treat the result as untrusted SVG. The workshop accepts only a small set of drawing primitives and rebuilds them without scripts, links or external assets.

## Rebuilding the listening study

The catalog describes eight existing voices and twelve candidates. The pilot used the following model revisions. Raw audio, reference files, weights, environments and operator settings are separate. The code alone cannot regenerate a particular actor or guarantee identical samples.

| Model | Revision |
| --- | --- |
| Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign | 5ecdb67327fd37bb2e042aab12ff7391903235d3 |
| Qwen/Qwen3-TTS-12Hz-1.7B-Base | fd4b254389122332181a7c3db7f27e918eec64e3 |
| openai/whisper-large-v3-turbo | 41f01f3fe87f28c78e2fbf8b568835947dd65ed9 |

The recording environment used PyTorch 2.9.1 with CUDA 12.8, qwen-tts 0.1.1, transformers 4.57.3, numpy 2.2.6, scipy 1.18.1 and soundfile 0.14.0. FFmpeg with libmp3lame produces the listening copies. Playback and review require no GPU.

1. Copy the runtime template into a separate private folder. Supply a compatible Python environment and operator-owned model snapshots under `models/Base`, `models/VoiceDesign` and `models/ASR`. Supply matching manifests in `manifests/<name>.json` with model ID and revision in `id` and `sha`. Place a copy of the verified installed cast configuration in `scripts/voices.json` and provide authorized references as `samples/<reference>/reference.wav` and `reference.json` with generation metadata and SHA-256. Inspect `runtime/scripts/read.py` for the reference fields. Validate their permitted use before rendering.
2. Create a fresh private pilot directory. Copy the source folders `config` and `tools` into it. From that directory, run `bash tools/stage.sh /absolute/path/to/runtime` once. Review the GPU and free space guard in `work` and `tools/record.py`. Use an idle CUDA device. Jobs take a local lock and the wrapper refuses an occupied GPU.
3. Run each command in a separate foreground invocation. A tag with a status file is reserved. For a restart with identical inputs, give the invocation a new tag. A source or input change requires a fresh experiment.

```sh
bash work candidates gpu scripts/design.py config/candidates.json
bash work passages gpu tools/record.py
bash work recognition gpu tools/screen.py
bash work questions gpu tools/cues.py
bash work questioncheck gpu scripts/grade.py logs/timing.json 'cues/*.wav'
bash work scene gpu tools/perform.py config/review.json
bash work scenecheck gpu scripts/grade.py logs/fold.json 'scenes/the-fold-v1/*.wav'
```

From the checkout, use `./voice-lab bundle --pilot /path/to/private-pilot`. This builds the listening edition, including its evidence and static editor. Keep the original private directory. Optional local art files go under its `illustrations` directory.

The listening protocol has 14 teaching tasks, with a plain take, phrased take and independent repeat for every voice. Two common takes per voice bring the total to 880. Punctuation is a delivery experiment. It does not prove emotional control. A separate timing exercise uses two recordings per voice and inserts either 12,000 or 72,000 silent mono samples at 24 kHz. The verifier compares the speech before and after both gaps byte for byte. Recognition is a triage aid. Check uncertain words, speaker identity, phrasing and pacing by ear.
