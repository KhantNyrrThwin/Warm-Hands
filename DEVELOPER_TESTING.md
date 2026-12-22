# Warm Hands developer handoff

## Run the web app on Windows

From the folder containing package.json, use Node 22.12 or newer and PowerShell.

```powershell
npm.cmd ci --include=dev
npm.cmd test
npm.cmd run lint
npm.cmd run build
npm.cmd run dev
```

Open the local URL Vite prints. For a production smoke test, stop the dev server and run `npm.cmd run preview`. Open `/?preview=breakfast,finished,have_question,i` on the preview server. Replay each clip. Confirm that the question ends with the backs of the hands up and fingertips down, that Finished points slightly forward, and that ကျွန်တော် holds the right hand across the upper chest. Check the browser console and Network panel for errors and missing assets.

## Run recognition and Python tests

From the checkout root, create the environment if needed and install the Python dependencies.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pytest tests pytests -q
```

Run `npm.cmd run dev:ai` and `npm.cmd run dev:clinic` in separate terminals. After editing backend code, restart the AI terminal. Check the active model from the host.

```powershell
Invoke-RestMethod 'http://127.0.0.1:8000/api/health?language=myanmar' |
  Select-Object ok, model, error
```

The checked-in five-sign checkpoints carry their own label lists. If local training gloss files exist, the backend checks their class order against the checkpoint. The 79-sign Myanmar live model requires `models/msl77_model.pt` from the maintainer or a local training run. Set `$env:WH_LEGACY_MODEL = '1'` before launching the AI server to use the legacy Myanmar checkpoint when both models are available.

Open the Patient camera in a regular clinic room. Confirm the colored skeleton follows the mirrored hands, disappears when the hands leave the frame, and clears on reset. Capture a supported sign, try Undo, then tap **ပို့ရန်** during the last sign's round. Verify that the completed sentence appears in the conversation once and the camera closes. Repeat the one-tap Send and overlay checks with `?demo`. In demo mode the words follow the script and the overlay follows the camera.

In live recognition, hold **ကျွန်တော်** steady and check that a confident result can advance before the five-second deadline. Keep holding the pose briefly and verify it appears only once. Change poses and check that the next round starts with five seconds. Movement signs such as **ကချင်** and **ရင်ကြပ်ပန်းနာရောဂါ** should use the full round unless you press Send first.

`npm.cmd run dev:all` is a shortcut that starts a separate Python process. Close that process after testing. Use the two-terminal launch when you need backend logs or a direct restart.

## Git and build review

The ignore file covers dependencies, build output, Python environments, PyTorch checkpoints, and several local datasets. Keep the npm lockfile tracked. Vite now gives `.ts` and `.tsx` priority over adjacent `.js` files, matching the avatar gallery. Edit the TypeScript sources and verify the production preview reflects the edit.

The production build can warn about the size of the Three.js chunk. Camera permissions and visual sign accuracy still require the smoke tests above.

## Windows test result

If npm test reports that the wildcard path cannot be found, use PowerShell to expand the filenames:

```powershell
$files = @(Get-ChildItem tests -Filter *.test.mjs | ForEach-Object FullName)
& .\node_modules\.bin\tsx.cmd --test @files
```

Lint and the production build passed. The Python suite passed all 44 tests using the local grammar fallback with the optional LanguageTool service disabled. The current JavaScript run passed 49 of 50 tests. Headache checks the current rig side, head tilt, and fingertip clearance. Thumbs-up and thumb opposition checks use the nail meshes attached to the animated bones.

The remaining failure is **each finger has three independent joints and curls toward its palm**. With the current rig and curl convention, the fingertip moves forward in the neutral pose. Review the exported hand geometry and authored clips together before altering the shared curl direction.
