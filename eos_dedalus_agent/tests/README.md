# Running the tests

```bash
cd eos_dedalus_agent
pip install python-dotenv pytest
python -m pytest tests
```

Each test loads an unmodified copy of `settings.py` from a temp directory. Importing it in place would create `output/`
and `uploads/` in the repo and read `.env`.

**Covered:** `models.py` (defaults, per-instance scene lists) and `settings.py` (defaults with no environment, env-var
loading, the `ELEVEN_API_KEY` alias, `DEBUG` parsing, directory creation, `validate_config` errors and success,
`print_config` never printing key values).

**Not covered:**
- `video_tools.py` has no pure helpers: every function calls an LLM, PyMuPDF, manim or the filesystem.
- `run_pipeline.py` needs `dedalus_labs`, `anthropic` and `fitz` just to import. None were installed, so no stubbed-stage
  test could be verified here.
- `paper_to_video/` and `eos/` are vendored third-party code.
