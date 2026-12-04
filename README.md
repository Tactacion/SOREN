# SOREN

Turns a PDF (the prompts are written for research papers) into a narrated Manim explainer video and answers questions about the video while it plays. Claude analyzes the paper, plans 12 scenes of short narration "beats" and writes the Manim code scene by scene, Manim renders it with an ElevenLabs voiceover, and Gemini answers questions from frames of the video plus the paper text.

![Overview: in real mode the React app posts a PDF to the Flask API, the pipeline turns it into a Manim script with Claude, Manim renders the script to an MP4 with an ElevenLabs voiceover, and questions about the video are answered by Gemini from video frames and text](docs/figures/overview.svg)

*Figure 1 - the path of a PDF and of a question through `eos/` when the UI is in real mode. Out of the box the UI is in demo mode and plays a pre-rendered video instead of calling `/api/upload`.*

The repo holds three versions of the same idea. `eos/` is the one described here (React UI plus Flask backend). `eos_dedalus_agent/` runs the pipeline as six tools driven by a Dedalus Labs agent. `paper_to_video/` holds other versions of the pipeline code. The code is committed flat: `eos/` and `paper_to_video/` each mix the project's own files with thousands of third-party library files in one directory (see What's In The Repo).

## Setup & Run

The backend in `eos/` should run from the flat directory as it is: its modules import each other by bare name and all sit in that one folder. There is no requirements file and no versions are pinned. The code imports `flask`, `flask_cors`, `anthropic`, `fitz`, `PyPDF2`, `google.generativeai`, `dotenv`, `manim` and `manim_voiceover`, so the package names below are the usual ones for those imports (`fitz` is PyMuPDF, as the comment in `main.py` says, and `elevenlabs` comes from the pip hint in `main.py`). The prompts assume Manim 0.18.1.

```
cd eos
pip install flask flask-cors anthropic PyMuPDF PyPDF2 google-generativeai python-dotenv manim manim-voiceover elevenlabs
export ANTHROPIC_API_KEY=...     # analysis, plan and scene code (Claude)
export ELEVENLABS_API_KEY=...    # voiceover, read by the generated script when Manim renders it
export GOOGLE_API_KEY=...        # answers to questions (Gemini)
```

`settings.py` and `doubt_handler.py` call `load_dotenv()`, so a `.env` file works too.

One PDF from the command line (quality is `l`, `m`, `h` or `p`, default `l`):

```
python main.py /path/to/your.pdf [quality]
```

The script goes to `eos/output/<pdf name>/video1.py`, then Manim renders it.

API server for the UI:

```
python server.py
```

Server is on http://127.0.0.1:5001. Uploads go to `eos/uploads/`, scripts and videos to `eos/output/<pdf name>/`.

The React UI does not start from the committed layout. There is no `package.json`, `index.html` loads `/src/main.jsx` and `App.jsx` imports `./components/ChatPanel`, but every file sits flat in `eos/`.

To run it, move the `.jsx` and `.css` files under `src/` (`ChatPanel.jsx` and `ChatPanel.css` in `src/components/`), keep `index.html` and `vite.config.js` one level up, and install what the files import: `react`, `react-dom`, `react-router-dom`, `@react-oauth/google`, `three`, `postprocessing`, `face-api.js`, plus `vite` and `@vitejs/plugin-react`. `vite.config.js` puts the dev server on port 3001 and proxies `/api` to `http://localhost:5001`.

The Dedalus agent version:

```
cd eos_dedalus_agent
pip install dedalus-labs anthropic PyMuPDF python-dotenv manim==0.18.1 manim-voiceover
export DEDALUS_API_KEY=...
export ANTHROPIC_API_KEY=...
export ELEVENLABS_API_KEY=...
python run_pipeline.py /path/to/paper.pdf
```

Log goes to `eos_dedalus_agent/output/pipeline.log`.

These commands come from the imports, the usage strings and pip hints in `main.py` and `run_pipeline.py`, and from `server.py`, `index.html` and `vite.config.js`. They were not re-run for this write-up.

## How It Works

### PDF -> Manim Script

`process_pdf_to_video()` in `eos/main.py` runs four steps:

- `extract_text_from_pdf()` - PyMuPDF text of every page, whitespace collapsed to single spaces
- `PaperAnalyzer.analyze()` - one Claude call on the first 40,000 characters, returns JSON with a hook, the problem, the key insight and 12 concepts (each with an analogy and a visual idea)
- `VideoPlanner.plan_videos()` - one Claude call that turns the analysis into 12 scenes of 5-10 beats (a beat is a 10-20 word narration phrase paired with one visual command)
- `ManimGenerator.generate_video_file()` - writes each scene's code with the loop in Figure 2, then wraps all scenes into one `VoiceoverScene` class in `output/<pdf name>/video1.py`

![How one scene becomes code: the generator asks Claude for the scene code, a second Claude call validates it, failed validations go through fix and validate again for up to 6 rounds, after that the scene is rewritten from scratch, and the cleaned scene bodies are wrapped into one Manim script](docs/figures/how-it-works.svg)

*Figure 2 - the loop `_generate_perfect_scene()` in `eos/generator.py` runs for every scene. A scene costs 2 Claude calls when the first validation passes and 13 when none does.*

- all Claude calls use `claude-sonnet-4-5` (`MODEL` in `settings.py`)
- the validator is itself a Claude call - a scene passes when the reply contains `PERFECT` (or is empty)
- before that call the generator counts the beats, the `with self.voiceover` blocks and the `run_time=tracker.duration` uses, and puts an OK or ERROR line into the prompt (fewer blocks than 80% of the beats is an error)
- every prompt in the loop carries a hardcoded Manim 0.18.1 cheat sheet (`_build_manim_api()`, 8,014 characters) - allowed calls, and banned ones such as camera animation and `interpolate_color`
- `_final_cleanup()` drops code fences and any `class`, `def construct(self):`, `import` and `from` lines, because the model is asked for the body of `construct()` only

### Render

`server.py` runs `python3 -m manim render -ql <script> Video1` in the script's folder. The CLI in `main.py` runs the same command with the chosen quality, `--disable_caching` and a 5 minute timeout. The generated script sets `ElevenLabsService` as its speech service, so the voiceover is fetched while Manim renders, and the animations are timed with `tracker.duration`.

### Questions About The Video

- the UI posts to `/api/context` first and gets back the paper text (first 10 pages, capped at 5,000 characters) and the whole Manim script
- it then posts the question, the player's current time and that context to `/api/doubt`
- `VideoContextExtractor` asks ffmpeg for up to 16 frames - one every 2 s over the 30 s before the question
- `DoubtHandler` sends the frames and one prompt to Gemini (`gemini-2.0-flash-exp`, temperature 0.3, at most 300 output tokens) and asks for 2-3 sentences
- of the text context, the prompt uses the first 500 characters of the paper (2,000 when there are no frames) and the first 800 characters of the script

![Worked example of the frame timestamps: a question at 40 seconds gets 16 frames at 10, 12, up to 40 seconds, and a question at 6 seconds gets 13 copies of the frame at 0 seconds plus the frames at 2, 4 and 6 seconds](docs/figures/example.svg)

*Figure 3 - the timestamps `_capture_frames()` asks ffmpeg for, computed from `max(0, t - 2i)` for `i = 15..0`. Illustrative, nothing was run. Early in a video the window clamps to 0 s, so the first frame is sent several times.*

### Demo Mode In The UI

`App.jsx` starts in demo mode. An upload then shows four timed progress stages (2.8 s in total) and plays one of two pre-rendered videos picked by file name: a name containing `lora` gets the LoRA video, anything else the `gag` one. Pressing `d` three times, each within 1 s of the last, switches to real mode, where the upload goes to `/api/upload`. Questions go to the backend in both modes.

### Dedalus Agent Version

`eos_dedalus_agent/run_pipeline.py` hands six tool functions from `video_tools.py` (`extract_text_from_pdf`, `analyze_paper`, `plan_video_script`, `generate_manim_file`, `render_video`, `fix_manim_script`) to a `DedalusRunner`, with a prompt that spells out the order. Two differences from `eos/`: the whole script comes from one LLM call instead of a loop per scene, and errors are fixed after the render. When a render fails, the traceback goes to `fix_manim_script()` and the render is retried, 3 attempts at most as the agent prompt instructs.

## What's In The Repo

`eos/` - 2,716 files, 35 of them the project's own:

- `server.py` - Flask API on port 5001 (`/api/upload`, `/api/video/<path>`, `/api/context`, `/api/doubt`, `/api/videos/list`, `/api/videos/<id>/metadata`, `/api/output/<path>`, two `/api/demo/` routes, `/api/health`)
- `main.py` - the pipeline and the CLI entry point
- `analyzer.py`, `planner.py`, `generator.py` - the three Claude steps
- `context_extractor.py`, `doubt_handler.py` - context and the Gemini call for questions
- `settings.py`, `models.py` - model name, paths, the `Scene` and `Video` dataclasses
- `video1.py` - a generated script (12 scenes, 123 voiceover blocks, on dynamic programming)
- `index.html`, `main.jsx`, `App.jsx`, `Header.jsx`, `ChatPanel.jsx`, `Login.jsx`, `Signup.jsx`, `Samples.jsx`, `AuthContext.jsx`, `GridScan.jsx`, `vite.config.js` and 8 `.css` files - the React UI (`GridScan.jsx` is the animated WebGL grid behind the upload and samples pages)
- `manim_knowledge.py`, `safe_templates.py`, `narrator.py`, `server_broken.py`, `ColorBends.jsx` and `VideoPlayer.jsx` are also there but not on the path described above
- the other 2,668 `.js`, 11 `.html` and 2 `.css` files are third-party code from `node_modules`, copied in flat (three.js, caniuse-lite, TensorFlow.js, face-api.js, Babel helpers, PostCSS, Vite and its pre-bundled deps, among others)

`eos_dedalus_agent/` - 5 files, all the project's own: `run_pipeline.py`, `video_tools.py`, `settings.py`, `models.py`, `manim_knowledge.py`.

`paper_to_video/` - 7,152 files, about 27 of which look like the project's own:

- pipeline modules from more than one iteration (`main.py`, `analyzer.py`, `generator.py`, `director.py`, `manim.py`, `video_planner.py`, `narrative_planner.py`, `equation_extractor.py`, `visual_plan.py` and 7 more)
- `serverbackup.py` - a Flask server with a job id, a background thread and status polling
- `doubt_clearing.py`, `extractor.py`, `video_player.html`, `chat.js` - a FastAPI question endpoint that sends Claude one frame, and an HTML player for it
- `video1.py` to `video4.py`, `video1_scene1.py`, `video1_scene2.py` - generated Manim scripts
- the rest is a Python environment copied in flat (sympy, torch, numba, scipy, numpy, networkx, pygments, manim, the anthropic SDK and others)

## Example

One beat from the committed `eos/video1.py` (lines 77-97, indentation removed). The two comment lines have the form the planner stores a beat in (`planner.py` line 141), the block under them is the code written for that beat:

```python
# Narration: "The rule is simple: always take the biggest cookie you can see."
# Visual: Animate a hand reaching in and grabbing the cookie labeled 10. Show +10 points appearing.
with self.voiceover(text="The rule is simple: always take the biggest cookie you can see.") as tracker:
    # Create hand (simplified as arrow pointing down)
    hand = Arrow(start=UP * 3 + LEFT * 0.5, end=UP * 1.5, color=YELLOW, buff=0, stroke_width=8)
    # Animate hand reaching
    self.play(
        GrowFromEdge(hand, edge=UP),
        run_time=tracker.duration * 0.4
    )
    # Emphasize the biggest cookie
    self.play(
        Indicate(VGroup(cookie10, label10), color=YELLOW, scale_factor=1.3),
        run_time=tracker.duration * 0.3
    )
    # Grab animation
    self.play(
        hand.animate.shift(DOWN * 1.2),
        VGroup(cookie10, label10).animate.shift(UP * 0.5).scale(0.8),
        run_time=tracker.duration * 0.3
    )
```

No rendered video is in the repo (`.gitignore` excludes `*.mp4`).

## Optimizations Implemented (marked in code with opt: comments)

- `eos/context_extractor.py` `_capture_frames()` - one ffmpeg run per distinct timestamp - for a question at or before 28 s the early timestamps all clamp to 0, and each one started its own ffmpeg process for the same frame (16 runs -> 1 at t=0, 16 -> 4 at t=6). The frame list sent to Gemini is unchanged, repeats included

## Optimizations Worth Doing Next (not done here)

- `eos/generator.py` `generate_video_file()` generates the scenes one after another, and every scene is 2-13 sequential Claude calls. Each prompt only sees its own scene, so a thread pool over `video.scenes` would bring the wall time down to roughly that of the slowest scene. Catch: the progress prints interleave and 12 loops at once can run into the API rate limit.
- `eos/generator.py` sends the 8,014 character cheat sheet again in every one of those calls and nothing marks it as cacheable. Putting the cheat sheet, the error list and the examples into one `system` block with a `cache_control` breakpoint would let every call after the first read that part from Anthropic's prompt cache. Catch: the four prompts order these blocks differently today, so the prompt layout changes and the output needs checking again. The saving was not measured here.
- `App.jsx` `handleAskQuestion()` and `/api/context` in `eos/server.py`: for every question the server sends the full Manim script to the browser (199 KB for `eos/video1.py`) and the browser posts it straight back to `/api/doubt`, where 800 characters of it are used. Each question can also parse PDF pages twice, once per endpoint. `/api/doubt` already loads the script from the same output folder, so the first request can go. Catch: the UI and the API have to change together, and `/api/doubt` would need to look the PDF up by name the way `/api/context` does.
- `eos/server.py` `upload_file()` answers only when analysis, planning, every scene loop and the render are done, and the UI shows "Uploading..." at 5% until then. `paper_to_video/serverbackup.py` already has a pattern for this: a job id, a background thread and a `/status/<job_id>` route polled every 2 s. Catch: needs a job store and progress reporting out of the generator.
- `eos/GridScan.jsx` loads two face-api.js models from the jsDelivr URL in `modelsPath` on every mount, while face tracking only runs with `enableWebcam` and no page sets it. Guarding the load with `enableWebcam` skips both. Not done because JSX could not be syntax-checked here.

## Issues & Special Notes

- the code is committed flat - the UI needs its folders back before it runs (see Setup & Run), and `paper_to_video/` does not run in place: its modules import package paths that are not there (`paper_to_video.generators.models`), and `planner.py`, `config.py` and `json.py` in that folder are library files
- the UI starts in demo mode, and the videos, PDFs and logo it points at (`/output/lorapaper/...`, `/output/gag/...`, `/output/ldm/...`, `/soren-logo.png`) are not in the repo
- `getVideoForPdf()` in `App.jsx` hardcodes the question context to the two demo papers (`lorapaper.pdf` or `gag.pdf`), also in real mode
- generating a video needs an Anthropic and an ElevenLabs key and makes 26 to 158 Claude calls for one PDF when the plan has 12 scenes (2 for analysis and plan, then 2-13 per scene). Questions need a Google key
- model names are hardcoded - `claude-sonnet-4-5` in `eos/settings.py`, `gemini-2.0-flash-exp` in `eos/doubt_handler.py`, `openai/gpt-4` in `eos_dedalus_agent/settings.py`
- login is local to the browser - `AuthContext.jsx` keeps accounts in `localStorage`, and neither the UI nor the API checks for a logged-in user
- the Flask server is set up for local use - it binds to 127.0.0.1, has no auth, and `/api/upload` returns only when the whole run is done

## Requirements

- Python 3.9+ (`eos/main.py` and `eos_dedalus_agent/settings.py` use `tuple[...]` annotations)
- Manim (the prompts target 0.18.1) and manim-voiceover, plus Manim's own system dependencies, which the repo does not list
- `ffmpeg` on the PATH - `context_extractor.py` calls it directly for the frames
- Anthropic, ElevenLabs and Google API keys for `eos/`, and a Dedalus key for the agent version
- Node and Vite for the UI (no versions recorded anywhere in the repo)

A demo-first setup: the UI plays pre-rendered videos unless it is switched to real mode, and the generation pipeline behind it is the Python code in `eos/`. The repo is committed flat next to its dependencies, so the UI needs its folder layout back before it runs.
