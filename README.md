# Hermes: speak async subagent replies during a voice call

A subagent finishing in the background can start a new Hermes turn. Its reply appears in chat in every mode. Only a **Chained** call queues the final visible reply for speech; it does not read the completion card or send another prompt. The queue waits for a quiet moment, and mute, hang-up, chat changes and reconnect discard stale entries. A shared claim prevents two windows from reading the same reply; Webapp playback falls back to text if browser locking or storage is unavailable. Manual read-aloud remains available.

| Voice mode | Subagent reply | Why |
| --- | --- | --- |
| Chained | Text + speech | Hermes sends the reply to its existing text-to-speech player. |
| GPT-Live | Text only | Hermes can't reliably tell that someone is already speaking before it hands over the reply. |
| Gemini Live | Text only | If the provider starts a turn but never signals that it ended, later Hermes replies can stay queued. |
| Realtime (Grok / ElevenLabs) | Text only | If the provider acknowledges a reading but never marks it done, later Hermes replies can stay queued. |

Ordinary live replies still use the upstream provider path. The live voice model can reword them, and an interruption before the first audio may not stop a reply from starting late. Neither limit is a reason to withhold the full written reply.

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
pnpm exec vitest run src/app/chat/composer/hooks src/app/session/hooks/use-message-stream src/app/session/hooks/use-session-actions src/lib/voice-live src/lib/voice-talk-over src/lib/realtime-socket src/lib/gemini-live --maxWorkers=3
pnpm run typecheck
pnpm run build:webapp
```

Regression tests are included in the patch. They exercise event routing, queueing and playback with mocked microphones and transports. **Real audio and two real browser windows have not been tested.** To check installation and rollback, run `python3 test_apply.py /path/to/pristine-hermes-git-checkout` from this repository. It uses a disposable clone.

## After a Hermes update

The script will refuse a different version or commit. Check first whether upstream has fixed the issue. If not, port the patch in a new checkout, rerun the tests and build, and regenerate the version and file manifest; do not bypass the checks.

For live use, get deployment approval, retain the currently served bundle/image, deploy a reviewed build using the installation's normal process, then reload or relaunch as that installation requires. Before promotion, test one real async completion in each voice mode and check mute, barge-in, switch, reconnect and a second window. Rollback restores the prior bundle/image; reversing the source patch alone does not replace served assets.
