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

Open the local URL Vite prints. For a production smoke test, stop the dev server and run `npm.cmd run preview`. Load the avatar, play breakfast, finished, and have you finished, then replay each. Confirm the question ends with backs up and fingertips down and that finished points slightly forward. Check the browser console and Network panel for errors and missing assets.

## Run recognition and Python tests

Install Python with the Windows py launcher. From the project root:

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pytest -q pytests
npm.cmd run dev:all
```

For checkpoint-backed recognition, obtain manual-assets.zip from the maintainer and extract it into the checkout as described in MANUAL_ASSETS.md. Confirm models contains the required checkpoints. Allow camera access, perform a supported sign, and confirm the app receives a recognition result. The combined launcher starts a separate Python process. Close it after testing.

## Git and build review

The ignore file covers node_modules, dist, Python environments, model checkpoints and several local datasets. Keep the npm lockfile tracked. Use git status --short after setup. JavaScript counterparts of TypeScript sources are already tracked, and Vite reported loading .js animation modules during the build. When editing a clip, verify the production preview reflects the edit. Adding an ignore rule alone cannot resolve tracked duplicates.

Lint and the production build passed in the reviewed checkout. Vite warned about chunk size. The initial JavaScript test run lacked tsx, which is listed in the npm lockfile. A clean developer install should include dev dependencies. Camera behavior and visual sign accuracy require the smoke tests above.

## Windows test result

If npm test reports that the wildcard path cannot be found, use PowerShell to expand the filenames:

```powershell
$files = @(Get-ChildItem tests -Filter *.test.mjs | ForEach-Object FullName)
& .\node_modules\.bin\tsx.cmd --test @files
```

The explicit run passed 47 of 55 tests, including the breakfast and have-you-finished motion test. Investigate these failures before release:
- not ok 7 - Headache hovers beside the temples and scratches without touching the head
- not ok 8 - I follows A–E: open palm to chest, hold, withdraw and rest
- not ok 16 - thank-you raises the right hand toward the chin then returns
- not ok 17 - please circles the right palm on the chest
- not ok 18 - help rests a thumbs-up on an open left palm, then lifts once
- not ok 20 - each finger has three independent joints and curls toward its palm
- not ok 21 - thumbs-up keeps the thumb extended while four fingers close
- not ok 22 - thumb opposition is independent and the arm timeline resets all finger offsets
