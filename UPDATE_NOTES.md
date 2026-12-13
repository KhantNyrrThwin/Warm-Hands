# Warm Hands update notes

<<<<<<< HEAD
These notes cover the two DEMO commits after 3ca0643.
=======
These notes cover the two DEMO commits after `3ca0643` and the follow-up changes in the current checkout.

## Follow-up changes

- Both Patient camera modes can show the hand skeleton. The demo preserves its scripted output while the overlay follows tracked hands.
- The avatar’s ကျွန်တော် clip uses the right hand across the upper chest, based on the reference and recorded landmarks. Three retired clips are excluded from avatar translation and clinic recognition output.
- The main Vite app and the avatar gallery resolve TypeScript before adjacent JavaScript copies. The Windows combined launcher uses `npm.cmd`.
- Legacy recognition can start with the checked-in checkpoints when local gloss JSON files are absent. When the gloss files are present, their label order is still validated.
- See the [current test results and smoke checks](DEVELOPER_TESTING.md).
>>>>>>> 9ddbe6ebad617389b6a2b5c750dd1ee7dfec7e7e

## Patient camera and Myanmar sign recognition

Commit `8dec298` makes the patient camera the default input for signing in the clinic conversation. The patient can review the recognized text, retry capture, or send it. The capture view shows the latest recognized sign and prompts the patient to repeat an uncertain sign. Open the conversation with `?demo` to use the scripted demo.

The backend selects the 79-sign Myanmar model when `models/msl77_model.pt` is present. Set `WH_LEGACY_MODEL=1` before starting the server to use the earlier five-sign model. Live capture supports resetting and completing a session. The model status response includes its labels and metrics.

The commit includes the confusion matrix and evaluation metrics in `models/msl77_confusion.csv` and `models/msl77_metrics.json`. The checkpoint itself is distributed separately.

## Developer handoff

Commit `6903db3` adds [the developer testing guide](DEVELOPER_TESTING.md) with installation, startup, camera checks, and a Windows test command. It also updates Git ignore rules for local environment settings, test caches, coverage, and TypeScript build metadata.

<<<<<<< HEAD
The handoff recorded a successful lint check and production build, with 47 of 55 JavaScript tests passing. Those results predate the later recognition commit. Use the guide to verify the current revision.
=======
The original handoff recorded 47 of 55 JavaScript tests passing. That count describes commit `6903db3`.
>>>>>>> 9ddbe6ebad617389b6a2b5c750dd1ee7dfec7e7e
