# ai-interior-kit

An open template for designing your apartment interior with an AI coding agent (Claude Code, Codex and similar).

You describe the apartment in one YAML file. The pipeline produces:

- a contractor set: 24 A3 sheets as one searchable PDF plus an editable DXF per sheet — survey plan, demolition, new partitions, furniture, finishes, lighting, switches, sockets, plumbing, auto-generated wall elevations, a detail, schedules;
- an IFC4 model with walls, openings, spaces, furniture and every engineering point;
- Blender Cycles renders from the same model as the drawings;
- a walkable 3D viewer in the browser: baked lighting, day and evening, doors that open, "sit down" viewpoints;
- automated checks: TV size by viewing angle, lights on axes with equal spacing, palette without matte black, bathroom door on the sink axis, every point ID present on its sheets, camera ray check, share of black pixels, zero console errors.

It also ships the method around the pipeline: owner interview questionnaires, a knowledge-base skeleton with paraphrased rules from public designer videos (with timecodes), and CSV registers for requirements, decisions and conflicts.

The text is in Russian. The sample is a fictional 37 m² studio. No real apartment data is included.

## Quick start

```bash
git clone https://github.com/romarayt/ai-interior-kit.git
cd ai-interior-kit
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python pipeline/run_all.py examples/sample-apartment/apartment.yaml --skip-3d   # drawings only, ~30 s
.venv/bin/python pipeline/run_all.py examples/sample-apartment/apartment.yaml             # everything, ~5 min, needs Blender 4.2+
python3 examples/sample-apartment/out/web/start.py                                         # open the 3D walk
```

## What AI does not replace

A site survey, engineers, approvals, local codes and a contractor. Every sheet carries a status, and work behind a "gate" is not released until the required document or measurement exists.

## License

Code: MIT. Docs, knowledge base and sample: CC BY 4.0. Third-party components: see [THIRD_PARTY.md](THIRD_PARTY.md).

Author: Roma Rayt — [YouTube](https://www.youtube.com/@romarayt) · [Telegram](https://t.me/romarayt)
