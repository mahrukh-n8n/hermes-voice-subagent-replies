# Hermes: speak async subagent replies during a voice call

A subagent finishing in the background can start a new Hermes turn. The full final reply always appears in chat. Supported calls wait for detected quiet, then hand the reply over once; they don't read the completion card or send a new Hermes prompt. Mute, hang-up, chat changes and reconnect discard waiting entries. Webapp handoff stays text-only if same-origin locking and storage cannot prove ownership. Outside calls, the existing auto-read setting still applies. When strict arbitration is available, idle auto-read and all supported call modes share the same claim for the final reply. Manual read-aloud remains available.

| Voice mode | Subagent reply | How |
| --- | --- | --- |
| Chained | Text + speech | Existing Hermes text-to-speech player. |
| Gemini Live | Text + speech | Existing Gemini Live reply path. |
| GPT-Live | Text + speech | Existing GPT-Live reply path. |
| Realtime (Grok / ElevenLabs) | Text only | No handoff to the live model; ordinary speech is unchanged. |

The live model may reword the reply. An unsolicited update can coincide with the start of speech more often than an answer to a question, even after waiting for detected quiet. See [known voice limits](KNOWN_ISSUES.md) and the [Webapp deployment handoff](DEPLOYMENT.md).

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

Regression tests are included in the patch. They exercise event routing, queueing and playback with mocked microphones and transports. **Real audio and two real browser windows have not been tested.** To check installation and rollback, run `python3 test_apply.py /path/to/pristine-hermes-git-checkout` from this repository. It uses a disposable clone.

## After a Hermes update

The script will refuse a different version or commit. Check first whether upstream has fixed the issue. If not, port the patch in a new checkout, rerun the tests and build, and regenerate the version and file manifest; do not bypass the checks.

For live use, get deployment approval, retain the currently served bundle/image, deploy a reviewed build using the installation's normal process, then reload or relaunch as that installation requires. Before promotion, test one real async completion in each voice mode and check mute, barge-in, switch, reconnect and a second window. Rollback restores the prior bundle/image; reversing the source patch alone does not replace served assets.
