# Homedroid 2.1.1 + Buffy integration

This branch builds a separate Homedroid 2.1.1 APK with a native Buffy module.
The original Homedroid package (dev.homedroid) remains untouched. This edition
uses a separate package ID (dev.homedroid.buffy.v211).

## What the overlay adds

- A Buffy application entry in Homedroid's Apps library.
- One first-run form with only MangaBuff email and password.
- Account state is stored in Homedroid's private Alpine app data under
  /var/lib/buffy/user_data.json; it is not passed on a command line or written to logs.
- The Buffy service waits for credentials, then starts python main.py --daemon.
- Python dependencies are installed into /srv/buffy/.venv; system pip is not used.
- Homedroid's service supervisor handles background restart, stop/start and logs.
- Bot source updates are downloaded from the official
  Qu4dyz/MangaBuff-Miner-Bot main branch when Buffy is installed or updated.

## Build

The workflow checks out the official Homedroid v2.1.1 tag, applies
patch-homedroid.py, builds the official Android-native binaries with
native/build-all.sh, runs unit tests and lint, then runs:

./gradlew --no-daemon -PbuffyEdition=true assembleRelease

The APK uses application ID dev.homedroid.buffy.v211, so it can be installed
beside both the original Homedroid and the earlier test Buffy Edition. App
data is separate; enter the MangaBuff account again in the new build.

GitHub Actions publishes ABI APKs and a universal APK as a 14-day artifact.

## Install

1. Install the arm64-v8a APK on a current 64-bit Android phone (or use universal).
2. Open Homedroid 2.1.1 + Buffy and start its server once.
3. Go to Apps, install Buffy, then select Connect MangaBuff.
4. Enter the MangaBuff email and password only in the app on your phone.
5. Use Manage to change the account, restart Buffy or view the Buffy journal.

A successful CI build is not the same as a physical-device test. Battery
optimization and long-running network requests still need testing on the phone.
