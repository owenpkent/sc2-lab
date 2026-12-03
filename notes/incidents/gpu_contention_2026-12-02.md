# Incident: B0 pilot run on a shared GPU, 2026-12-02

## What happened

- Owen said the GPU was "relatively free" and approved the B0 pilot (`--pilot --gpu-free-confirmed
  --mem-fraction 0.5`). Before launch the GPU showed 4.7 of 32 GB in use and 8 per cent load.
- The pilot ran in WSL from about 20:48 to 20:52 local time. The WSL virtual machine started at
  20:47:02 and stopped at 20:53:33 (Hyper-V VmSwitch events in the System log). Before that, WSL
  had been off since 13:55.
- At the same time, an agent working on another of Owen's projects was running Unreal Engine
  renders on the same GPU. Its editor started at 20:48 and wrote its log until 20:49, which falls
  inside the pilot window.
- Owen reported that the other project's work and video playback broke. The other agent
  received a security flag for interfering with workloads.
- Owen asked for a pause. The pause command (`pkill -STOP -f '<pattern>'` inside `bash -lc`)
  matched its own shell's command line and stopped itself, so it hung. The pilot was then killed
  with SIGKILL, which freed the GPU. Nothing was written: no pilot evidence, no log output, and the
  WSL clone stayed clean.

## What the logs show and do not show

- No GPU driver reset was logged (no `nvlddmkm` or Display events) and no application errors were
  logged in the 3 hours before 20:54.
- The other project's Unreal crash dumps that day are all from 19:27 to 20:05, before the pilot.
  The pilot did not cause them.
- Not established: how the pilot affected the other agent's render and video playback. Owen
  stopped the reading of that project's logs, since it is another agent's workspace. The likely
  mechanism is GPU contention: CUDA work from WSL competing with Unreal rendering and video
  decoding on one GPU. That is an inference, not a log finding.

## Causes on our side

1. **"Relatively free" was treated as free.** A snapshot of `nvidia-smi` does not show workloads
   that start and stop in bursts. The other agent launches Unreal fresh for each render job, so the
   GPU looked idle between jobs.
2. **No check for other agents or GPU applications** (Unreal, ComfyUI, After Effects, renders)
   before launch.
3. **Out of registered order.** The B0 freeze sequence puts a short adversary re-check (step 1)
   before the pilot (step 3). Step 1 had not been done.
4. **The pause command matched itself.** `pkill -f` with the pattern inside the same command line
   stops or kills its own shell.

## Rules from now on

- The GPU is shared with Owen's other projects. A GPU job runs only after Owen says plainly that
  the GPU is free for a stated length of time. "Relatively free" is not a yes. Before launch, also
  check that no Unreal, ComfyUI, render or video process is running, and stop if one is.
- Signal a GPU job by its PID, recorded at launch (`echo $! > pidfile`). Never use `pkill -f`
  where the pattern is part of the same command line. If a pattern is unavoidable, use the
  bracket trick (`'[b]0_smax'`).
- To pause instead of kill: `kill -STOP <pid>` stops compute but keeps the GPU memory. To free
  the GPU, kill the process.
- Run the B0 freeze sequence in its registered order.

## Effect on B0

This aborted pilot attempt is counted in the registration's post-freeze record. It produced no
evidence file and no numbers. The next pilot run follows the adversary re-check.
