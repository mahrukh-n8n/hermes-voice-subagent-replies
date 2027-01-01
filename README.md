# Hermes: speak async subagent replies during a voice call

## Problem

**To reproduce (without the patch):** Start a Hermes Desktop voice call, ask Hermes to delegate a task to a background subagent, and leave the call open until it finishes. The final Hermes answer appears in chat, but the call doesn't read it aloud. The completion starts a separate Hermes turn that the call didn't submit, and general auto-read defers while a call is active. If you're hands-free and not watching chat, you miss the update.

## Why this patch

In supported call modes, Hermes waits for detected quiet, then hands the final reply to the call's speech path. It doesn't read the completion card or send a new Hermes prompt. The full reply remains in chat.

Hang-up, chat changes and reconnect discard queued updates. In Chained, GPT-Live and Gemini Live, mic mute stops your input but does not cancel background replies or the GPT-Live retry. Muted Chained calls leave the microphone and barge-in capture off while the background result plays. Webapp handoff stays text-only if same-origin locking and storage cannot prove ownership. When strict arbitration is available, idle auto-read and supported calls share the same claim so both don't play the reply. Outside calls, the existing auto-read setting still applies. Manual read-aloud remains available.

| Voice mode | Subagent reply | How |
| --- | --- | --- |
| Chained | Text + speech | Existing Hermes text-to-speech player. |
| Gemini Live | Text + speech | Existing Gemini Live reply path. |
| GPT-Live | Text + speech | Existing GPT-Live reply path. |
| Realtime (Grok / ElevenLabs) | Text only | No handoff to the live model; ordinary speech is unchanged. |

The live model may reword the reply. An unsolicited update can coincide with the start of speech more often than an answer to a question, even after waiting for detected quiet. See [known voice limits](KNOWN_ISSUES.md) and the [Webapp deployment handoff](DEPLOYMENT.md).

## Background replies going unheard (GPT-Live)

In a simulation, GPT-Live accepted a background reply but never started speaking. Hermes gave up after 2.5 seconds without retrying. It now resends once at the next detected quiet moment. It skips the retry if it detects voice, you speak, you hang up, you change chat, the connection changes, or 90 seconds pass. Mic mute does not cancel the retry. If the first send starts speaking after the retry goes out, you may rarely hear the reply twice. There is no second retry.

On 30 Dec 2026, a real GPT-Live call spoke a background reply about 1.3 seconds after the first send. The trace showed no retry. The retry was verified only in simulation, and the cause of earlier silent replies is unknown.

In a simulation with the GPT-Live client, mic mute previously stopped background replies but not ordinary replies. The fix was verified in simulation; this build has not been tested on a real call, and we do not know whether mute caused the earlier silent replies.

To troubleshoot, add `?voiceTrace=1` before `#` in the Webapp URL, then open **Local voice trace**. It records only event names and relative times. Queue cleanup markers distinguish a call ending, an engine change, an ownership or route change, and a chat change.

**Supported source:** Hermes Agent **1.1.2**, upstream commit `d8778557d325ba4ad5c7da02ec9717c7e7b72e66`. The patch matches the Docker install stamp and the public checkout at that commit. The target's source files must also match `baseline.json` byte for byte. No settings, data or compiled assets are patched. The Hermes source in the patch is MIT-licensed; see `LICENSE`.

## Apply or undo

Use Python 3 and Git. Point the script at a **separate Hermes source checkout**, not a running installation or the compiled Webapp directory. From this repository:

```sh
python3 apply.py check /path/to/hermes-source
python3 apply.py apply /path/to/hermes-source
# When needed:
python3 apply.py revert /path/to/hermes-source
```

`check` is read-only; it reports pristine or patched. Apply and revert save a private archive of the files they replace in a sibling `hermes-voice-backups` directory (or use `--backup-dir`). They refuse a different revision, incompatible files or partial application. Revert also removes the new test and source files. Do not edit the target while the script runs.

## Test and build

Use Node 26 and Hermes's pinned pnpm 12.15.0. From the **full Hermes Git checkout** after applying:

```sh
pnpm install --frozen-lockfile --filter hermes... --filter ./tests-js --filter ./apps/bootstrap-installer
cd apps/desktop
pnpm exec vitest run src/app/chat/composer/hooks src/app/session/hooks/use-message-stream src/app/session/hooks/use-session-actions src/lib/voice-live src/lib/voice-talk-over src/lib/realtime-socket src/lib/gemini-live --maxWorkers=2
pnpm run typecheck
pnpm run build:webapp
```

Regression tests are included in the patch. They exercise event routing, queueing and playback with mocked microphones and transports. The live call above tested first-send playback only. Muted Chained playback, live retry playback and two-window arbitration have not been verified on a real call. To check installation and rollback, run `python3 test_apply.py /path/to/pristine-hermes-git-checkout` from this repository. It uses a disposable clone.

## After a Hermes update

The script will refuse a different version or commit. Check first whether upstream has fixed the issue. If not, port the patch in a new checkout, rerun the tests and build, and regenerate the version and file manifest; do not bypass the checks.

For live use, get deployment approval, retain the currently served bundle/image, deploy a reviewed build using the installation's normal process, then reload or relaunch as that installation requires. Before promotion, test one real async completion in each voice mode and check mute, barge-in, switch, reconnect and a second window. Rollback restores the prior bundle/image; reversing the source patch alone does not replace served assets.
