# Homedroid + Buffy integration

This branch builds a separate Homedroid 1.1.0 APK with a native Buffy module.
The original Homedroid package (dev.homedroid) and this edition
(dev.homedroid.buffy) can be installed side by side.

## What the overlay adds

- A Buffy application entry in Homedroid's Apps library.
- One first-run form with only MangaBuff email and password.
- Account state is stored in Homedroid's private app data under Alpine
  /var/lib/buffy/user_data.json; it is not passed on a command line or written to logs.
- The Buffy service waits for credentials, then starts python main.py --daemon.
- Python dependencies are installed into /srv/buffy/.venv; system pip is not used.
- Homedroid's service supervisor handles background restart, stop/start,
  service logs and manual update.
- Progress/state files live in /var/lib/buffy, separate from the checked-out
  bot source, so updating the bot does not erase account state.

## Build

The workflow checks out the official Homedroid v1.1.0 tag, applies
patch-homedroid.py, then runs:

./gradlew --no-daemon -PbuffyEdition=true assembleRelease

The APK uses application ID dev.homedroid.buffy; it does not overwrite the
existing Homedroid installation. GitHub Actions publishes the APKs as a
14-day workflow artifact.

## Notes

- Install the Android arm64-v8a APK on current 64-bit Android phones.
- Start Homedroid's server once; install Buffy from Apps; then use Connect MangaBuff.
- Use Manage -> Change MangaBuff account, Restart Buffy and View Buffy journal.
- Bot updates are fetched from the official Qu4dyz/MangaBuff-Miner-Bot main
  branch when Update is pressed.
- This is a first integration build. A successful CI compile does not replace
  testing on a physical Android phone, especially around battery optimization
  and long-running network requests.
