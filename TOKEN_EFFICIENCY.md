# Token efficiency

Adapted from `W:\dev\zeta-function\TOKEN_EFFICIENCY.md`.

1. **Tier the work.** Main loop (largest model): design, pre-registration, synthesis, diff review.
   Sonnet: sweeps, builds, adversary passes. Haiku: mechanical work (reformatting, link checks,
   batch tagging).
2. **Batch small judgments** into one agent call instead of one agent per item.
3. **Scope inputs and outputs.** Point agents at file paths, not pasted content. Ask for capped reports
   (100 to 200 words) and have them write details to files.
4. **Salvage, do not recompute.** Keep per-game results files; never replay a batch to re-derive a number.
5. **No polling.** Background agents notify on completion.
6. **Do not re-read files you just wrote.**
7. **State a budget** for any fan-out (agents x expected size) before launching it.
8. **The cheapest agent is the one you do not launch.** A lookup you can do in two tool calls stays
   in the main loop.
