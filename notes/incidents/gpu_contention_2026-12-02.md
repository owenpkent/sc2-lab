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
3. **The pause command matched itself.** `pkill -f` with the pattern inside the same command line
   stops or kills its own shell.

## Rules from now on

- The GPU is shared with Owen's other projects. A GPU job runs only after Owen says plainly that
  the GPU is free for a stated length of time. "Relatively free" is not a yes. Before launch, also
  check that no Unreal, ComfyUI, render or video process is running, and stop if one is.
- Signal a GPU job only by its PID, recorded at launch (`echo $! > pidfile`). Never signal by
  pattern (`pkill -f`): a pattern can match its own shell, and a short one such as the script name
  also matches other runs of the same harness (a CPU smoke run, a hook validation). If the PID
  file is lost, list candidates with `pgrep -af b0_smax_ippo_vs_mappo.py` (pgrep needs a
  pattern; listing by one is safe, signalling by one is not), read each full command line, and
  signal the one PID.
- Do not pause to give the GPU back. `kill -STOP <pid>` stops the Python process, but GPU work it
  has already queued keeps running, and its GPU memory stays allocated. To free the GPU for
  another workload, kill the process.

## Effect on B0

This aborted pilot attempt is counted in the registration's post-freeze record. It produced no
evidence file and no numbers. It was not out of the registered order: the freeze sequence's step 1
(the adversary re-check) ran on 2026-12-01
([report](../../experiments/b/_b0_smax_ippo_vs_mappo_preRun_recheck_adversary.md)) but had not
been ticked off. The short adversary pass on that re-check's fixes is still open and is due
before the freeze, not before the pilot.

Correction (2026-12-02, review of pull request 6): the first version of this note said the pilot
ran before step 1. That was wrong, and so was its advice to signal by a bracketed pattern and to
pause a GPU job; both are corrected above.

## Addendum (2026-12-03): attempt 2 and a wrong PID

Attempt 2 waited for 30 idle minutes and ran with a guard that would kill it by PID if a render
started. The launch line was `cd ... && git merge ... && nohup python ... & echo $! > pidfile`.
The `&` applies to the whole `&&` list, so bash ran the list in a subshell and `$!` was that
subshell's PID, not Python's. The guard found that PID gone and stopped after 5 seconds, so the
pilot ran unguarded for about 30 seconds until the real PID (from `pgrep -af
b0_smax_ippo_vs_mappo.py`, one candidate, its command line read) was written and the guard
restarted.

Rule (revised after the review of pull request 7): a GPU job that needs a guard does not start
until the guard is armed. Writing the PID file after the job starts is not enough, because a
failed write leaves the job running with no guard. The launch holds the worker first:

1. Run the setup steps (fetch, merge) as their own commands, before the job.
2. Start a held worker: `nohup bash -c 'kill -STOP $$; exec python ...' > log 2>&1 & pid=$!`. The
   shell stops itself before Python starts; `exec` later replaces it with Python under the same
   PID.
3. Write the PID file. If the write fails, `kill -KILL $pid` and abort.
4. Check that `ps -o stat= -p $pid` starts with `T` (held) and that its command line is the job's.
   Otherwise kill it and abort.
5. Start the guard on that PID and wait for its confirmation, a marker file it writes only
   after its monitoring loop is running and its first full render check has completed and found
   no render, video or other GPU workload. `kill -0` alone is not enough: it shows the guard can
   signal the PID, not that it has looked at the host. If the first check fails, finds a
   workload, or does not confirm in time, kill the held worker and abort.
6. Only then `kill -CONT $pid`, and check that the PID's command line is now Python's.

Checked on 2026-12-03 in WSL with a harmless worker (`sleep`): the held worker showed state `T`,
resumed as `sleep` under the same PID, and with an unwritable PID-file path it was killed before
it ran.
