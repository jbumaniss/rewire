# Rewire setup, for an AI assistant

You are helping someone install Rewire, a Windows tool that turns keyboard + mouse into a virtual
PlayStation (DualShock 4) or Xbox (360) controller for Remote Play / cloud gaming apps. Follow these steps in
order and stop to ask the user only where it says ASK.

## 1. Check the machine

- Windows 10 or 11 only.
- `py -3.12 --version` must succeed. If missing: `winget install -e --id Python.Python.3.12`,
  then open a new terminal so PATH updates.

## 2. Get the code

```
git clone https://github.com/jbumaniss/rewire.git
cd rewire
```

## 3. Drivers (admin prompts the user must accept)

- Required: `winget install -e --id ViGEm.ViGEmBus` (virtual controller driver).
- Optional on PlayStation only: `winget install -e --id Nefarius.HidHide` if the user opts into physical-controller forwarding and hiding. See [architecture](docs/architecture.md). Xbox keyboard/mouse does not require it.

## 4. Packages and shortcut

```
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Then make a desktop shortcut to `Rewire.bat` (or just run `install.bat`, which does steps 1, 3 and 4).

## 5. First run

- Run `Rewire.bat`. On first start it asks PlayStation or Xbox (saved in `config.json` as `console`).
- PlayStation: works with Veyra, Chiaki / chiaki-ng and Sony's PS Remote Play.
- Xbox: works with the Xbox app (cloud gaming and remote play) and xbox.com/play in Edge, Chrome,
  Firefox or Brave.
- Any streaming window can be bound explicitly; no executable-name configuration is required.

## 6. Using it

- Focus the game window and press F10 to bind it. Alt+Tab releases inputs; returning to the same window resumes. F10 disarms.
- Rewire only acts while it is on AND the game app is the window in front, so it never touches other apps.
- Sliders: Mouse speed, Starting push (raise if tiny mouse moves do nothing), Small moves (lower = small
  moves turn more).

## Things not to do

- Don't change Windows settings, startup entries or file associations. Rewire needs none.
- If a controller ever stays hidden after a crash, run `unhide.bat`.
