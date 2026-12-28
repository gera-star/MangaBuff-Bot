#!/usr/bin/env python3
"""Apply the Buffy edition overlay to a clean Homedroid v2.1.1 checkout."""
from __future__ import annotations
import json
import sys
from pathlib import Path

BUFFY_LAUNCHER = r'''#!/usr/bin/python3
import json
import os
import time

ROOT = "/srv/buffy"
DATA = "/var/lib/buffy"
USER_DATA = os.path.join(DATA, "user_data.json")
PYTHON = os.path.join(ROOT, ".venv", "bin", "python")
MAIN = os.path.join(ROOT, "main.py")

def has_credentials():
    try:
        with open(USER_DATA, "r", encoding="utf-8") as f:
            data = json.load(f)
        return bool(str(data.get("email") or "").strip() and data.get("password"))
    except (OSError, ValueError, TypeError):
        return False

while True:
    if has_credentials():
        break
    print("Buffy is installed. Add your MangaBuff email and password in Homedroid.")
    time.sleep(10)

if not os.path.isfile(PYTHON) or not os.path.isfile(MAIN):
    raise SystemExit("Buffy installation is incomplete. Use Update in Homedroid.")

os.makedirs(DATA, mode=0o700, exist_ok=True)
os.chdir(ROOT)
env = os.environ.copy()
env["BUFFY_HOME"] = DATA
env["PYTHONUNBUFFERED"] = "1"
env["PYTHONIOENCODING"] = "utf-8"
os.execve(PYTHON, [PYTHON, "-u", MAIN, "--daemon"], env)
'''

INSTALL = r'''set -eu
apk add --no-cache git python3 py3-pip py3-virtualenv
mkdir -p /srv /var/lib/buffy
chmod 700 /var/lib/buffy

if [ -d /srv/buffy/.git ]; then
  git -C /srv/buffy remote set-url origin https://github.com/Qu4dyz/MangaBuff-Miner-Bot.git
  git -C /srv/buffy fetch --depth 1 origin main
  git -C /srv/buffy reset --hard FETCH_HEAD
else
  rm -rf /srv/buffy
  git clone --depth 1 --branch main https://github.com/Qu4dyz/MangaBuff-Miner-Bot.git /srv/buffy
fi

if [ ! -x /srv/buffy/.venv/bin/python ]; then
  rm -rf /srv/buffy/.venv
  python3 -m venv /srv/buffy/.venv
fi
if ! /srv/buffy/.venv/bin/python -m pip --version >/dev/null 2>&1; then
  rm -rf /srv/buffy/.venv
  virtualenv -p /usr/bin/python3 /srv/buffy/.venv
fi
/srv/buffy/.venv/bin/python -m pip install --upgrade pip
/srv/buffy/.venv/bin/python -m pip install -r /srv/buffy/requirements.txt

cat > /usr/local/bin/buffy-launcher.py <<'PY'
''' + BUFFY_LAUNCHER + r'''
PY
chmod 755 /usr/local/bin/buffy-launcher.py
'''

APP = {
    "id": "buffy",
    "name": "Buffy",
    "description": "MangaBuff assistant. Runs in the background and keeps its account data between restarts.",
    "port": 50443,
    "size": "≈ 120 MB",
    "install": INSTALL,
    "uninstall": "rm -f /usr/local/bin/buffy-launcher.py; rm -rf /srv/buffy; true",
    "data": ["/var/lib/buffy"],
    "run": ["/usr/bin/python3", "/usr/local/bin/buffy-launcher.py"],
    "env": {
        "BUFFY_HOME": "/var/lib/buffy",
        "PYTHONUNBUFFERED": "1",
        "PYTHONIOENCODING": "utf-8"
    },
    "openable": False,
    "update": {"kind": "manual"}
}

def replace_once(path: Path, old: str, new: str) -> None:
    text = path.read_text(encoding="utf-8")
    count = text.count(old)
    if count != 1:
        raise RuntimeError(f"{path}: expected one patch anchor, found {count}: {old[:100]!r}")
    path.write_text(text.replace(old, new, 1), encoding="utf-8")

def main() -> None:
    if len(sys.argv) != 2:
        raise SystemExit("usage: patch-homedroid.py /path/to/homedroid")
    root = Path(sys.argv[1]).resolve()
    if not (root / "app/src/main/assets/apps.json").is_file():
        raise SystemExit(f"Not a Homedroid source tree: {root}")

    apps_path = root / "app/src/main/assets/apps.json"
    catalog = json.loads(apps_path.read_text(encoding="utf-8"))
    catalog = [item for item in catalog if item.get("id") != "buffy"]
    catalog.append(APP)
    apps_path.write_text(json.dumps(catalog, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    # Keep Homedroid's catalog regression test aligned with the extra built-in Buffy app.
    # Assert Buffy fields as well, so the integration itself is covered by the test.
    tests_path = root / "app/src/test/java/dev/homedroid/AppsTest.kt"
    replace_once(tests_path, "        assertEquals(27, catalog.size)", "        assertEquals(28, catalog.size)")
    replace_once(
        tests_path,
        "        val byId = catalog.associateBy { it.id }",
        '''        val byId = catalog.associateBy { it.id }
        val buffy = byId.getValue("buffy")
        assertEquals(50443, buffy.port)
        assertFalse(buffy.openable)
        assertEquals("manual", buffy.update.kind)
        assertEquals(listOf("/var/lib/buffy"), buffy.data)'''
    )

    gradle = root / "app/build.gradle.kts"
    replace_once(
        gradle,
        '''applicationId = if (providers.gradleProperty("cameraTest").orNull == "true") "dev.homedroid.cameratest" else "dev.homedroid"''',
        '''applicationId = when {
            providers.gradleProperty("buffyEdition").orNull == "true" -> "dev.homedroid.buffy.v211"
            providers.gradleProperty("cameraTest").orNull == "true" -> "dev.homedroid.cameratest"
            else -> "dev.homedroid"
        }'''
    )
    replace_once(
        gradle,
        '''        versionCode = 21010
        versionName = "2.1.1"''',
        '''        versionCode = if (providers.gradleProperty("buffyEdition").orNull == "true") {
            providers.gradleProperty("buffyVersionCode").orNull?.toIntOrNull() ?: 21012
        } else 21010
        versionName = if (providers.gradleProperty("buffyEdition").orNull == "true") "2.1.1-buffy" else "2.1.1"'''
    )

    strings = root / "app/src/main/res/values/strings.xml"
    replace_once(strings, '<string name="app_name">Homedroid</string>',
                 '<string name="app_name">Homedroid + Buffy</string>')

    activity = root / "app/src/main/java/dev/homedroid/AppsActivity.kt"
    replace_once(
        activity,
        '''    private var errorSeen: String? = null''',
        '''    private var errorSeen: String? = null
    private var buffyUpdaterRow: View? = null'''
    )
    replace_once(
        activity,
        '''modules.item(design.listRow(Icon.Tune, "Modules & connections", "SSH, web hosting, tunnels, camera and AI") {
            DashboardActivity.open(this, "modules")
        }.view)

        page.addView(design.header("Library"))''',
        '''modules.item(design.listRow(Icon.Tune, "Modules & connections", "SSH, web hosting, tunnels, camera and AI") {
            DashboardActivity.open(this, "modules")
        }.view)
        apps.catalog.firstOrNull { it.id == "buffy" }?.let { buffy ->
            buffyUpdaterRow = design.listRow(
                Icon.Refresh,
                "Buffy Updater",
                "Update the latest bot code. MangaBuff account and progress are kept.",
            ) {
                if (Jobs.running) {
                    design.snackbar("Wait for the current job to finish")
                } else if (apps.isInstalled(buffy)) {
                    confirmUpdate(buffy)
                } else {
                    design.snackbar("Install Buffy first")
                }
            }.view.also {
                modules.item(it)
                it.visibility = if (apps.isInstalled(buffy)) View.VISIBLE else View.GONE
            }
        }

        page.addView(design.header("Library"))'''
    )
    replace_once(
        activity,
        '''    private fun refresh() {
        val busy = Jobs.running''',
        '''    private fun refresh() {
        val busy = Jobs.running
        val buffyInstalled = apps.catalog.firstOrNull { it.id == "buffy" }?.let { apps.isInstalled(it) } == true
        buffyUpdaterRow?.setVisibleIfChanged(buffyInstalled)'''
    )
    replace_once(
        activity,
        '''val setupLogin = design.button(getString(R.string.apps_setup_login), ButtonKind.Filled, compact = true) {
            setupLoginSheet(app)
        }''',
        '''val setupLogin = design.button(
            if (app.id == "buffy") "Connect MangaBuff" else getString(R.string.apps_setup_login),
            ButtonKind.Filled, compact = true,
        ) { setupLoginSheet(app) }'''
    )
    replace_once(
        activity,
        '''val loginPending = installed && !off && d?.state == Supervisor.State.RUNNING &&
                AppAuth.statusFor(apps, app)?.pending == true''',
        '''val loginPending = installed && !off && d?.state == Supervisor.State.RUNNING &&
                (if (app.id == "buffy") !buffyCredentialsConfigured()
                 else AppAuth.statusFor(apps, app)?.pending == true)'''
    )
    replace_once(
        activity,
        '''    private fun setupLoginSheet(app: AppDef) {
        val s = design.sheet(''',
        '''    private fun setupLoginSheet(app: AppDef) {
        if (app.id == "buffy") {
            buffySetupSheet(app)
            return
        }
        val s = design.sheet('''
    )

    buffy_methods = r'''
    /** Reads only the non-secret presence of the saved account to decide whether setup is pending. */
    private fun buffyCredentialsConfigured(): Boolean {
        val file = File(alpine.root, "var/lib/buffy/user_data.json")
        val data = runCatching { org.json.JSONObject(file.readText(Charsets.UTF_8)) }.getOrNull() ?: return false
        return data.optString("email").isNotBlank() && data.optString("password").isNotBlank()
    }

    /** Enables comments in the exact Alpine data file and verifies the saved value before restarting. */
    private fun enableBuffyComments(app: AppDef) {
        Thread({
            val result = runCatching {
                val dir = File(alpine.root, "var/lib/buffy")
                val target = File(dir, "user_data.json")
                if (!dir.isDirectory) throw java.io.IOException("Buffy data folder not found: " + dir.absolutePath)
                if (!target.isFile) throw java.io.IOException("Buffy settings file not found: " + target.absolutePath)

                val data = org.json.JSONObject(target.readText(Charsets.UTF_8))
                val wasEnabled = data.optBoolean("comments_enabled", false)
                data.put("comments_enabled", true)

                val temp = File(dir, "user_data.json.tmp")
                if (temp.exists() && !temp.delete()) throw java.io.IOException("Cannot clear temporary settings file")
                temp.writeText(data.toString(4) + "\n", Charsets.UTF_8)
                temp.setReadable(false, false)
                temp.setReadable(true, true)
                temp.setWritable(false, false)
                temp.setWritable(true, true)

                try {
                    java.nio.file.Files.move(temp.toPath(), target.toPath(),
                        java.nio.file.StandardCopyOption.REPLACE_EXISTING,
                        java.nio.file.StandardCopyOption.ATOMIC_MOVE)
                } catch (_: Exception) {
                    java.nio.file.Files.move(temp.toPath(), target.toPath(),
                        java.nio.file.StandardCopyOption.REPLACE_EXISTING)
                }

                val saved = org.json.JSONObject(target.readText(Charsets.UTF_8))
                if (!saved.optBoolean("comments_enabled", false)) {
                    throw java.io.IOException("Could not verify comments_enabled=true after saving")
                }
                target.setReadable(false, false)
                target.setReadable(true, true)
                target.setWritable(false, false)
                target.setWritable(true, true)
                wasEnabled
            }
            ui.post {
                if (isFinishing || isDestroyed) return@post
                if (result.isSuccess) {
                    ServerService.restartAppServices(app)
                    design.snackbar(
                        if (result.getOrThrow()) "Comments were already enabled. Buffy is restarting."
                        else "Comments enabled. Buffy is restarting.",
                        long = true,
                    )
                    refresh()
                } else {
                    design.snackbar(result.exceptionOrNull()?.message ?: "Could not enable comments", long = true)
                }
            }
        }, "buffy-enable-comments").apply { isDaemon = true; start() }
    }

    /** Credentials are written to Buffy data directly, never to logs or command-line arguments. */
    private fun buffySetupSheet(app: AppDef) {
        val s = design.sheet("Connect MangaBuff", "Enter the email and password you use on MangaBuff.")
        val emailField = design.field(s.body, "MangaBuff email", "")
        val passwordField = design.field(s.body, "MangaBuff password", "", secret = true)
        var closed = false
        var submitting = false
        s.onClosed = {
            closed = true
            passwordField.edit.setText("")
        }
        val cancelBtn = design.button(getString(R.string.common_cancel), ButtonKind.Text) {
            if (!submitting) s.close()
        }
        lateinit var submitBtn: UiButton
        submitBtn = design.button("Save and start", ButtonKind.Filled) {
            if (submitting) return@button
            emailField.error(null)
            passwordField.error(null)
            val email = emailField.value.trim()
            val password = passwordField.value
            if (email.isEmpty() || !email.contains("@") || email.any { it.code < 0x20 || it.code == 0x7f }) {
                emailField.error("Enter a valid MangaBuff email")
                return@button
            }
            if (password.isEmpty() || password.length > 512 || password.any { it == '\n' || it == '\r' || it.code == 0x7f }) {
                passwordField.error("Enter a valid password")
                return@button
            }
            submitting = true
            s.dismissible = false
            submitBtn.isEnabled = false
            cancelBtn.isEnabled = false
            submitBtn.setTextIfChanged("Saving…")
            s.dialog.setCancelable(false)

            Thread({
                val result = runCatching {
                    val dir = File(alpine.root, "var/lib/buffy")
                    if (!dir.exists() && !dir.mkdirs()) throw java.io.IOException("Buffy data folder is unavailable")
                    val target = File(dir, "user_data.json")
                    val data = if (target.isFile) {
                        runCatching { org.json.JSONObject(target.readText(Charsets.UTF_8)) }
                            .getOrElse { org.json.JSONObject() }
                    } else org.json.JSONObject()

                    val previous = data.optString("account_email").ifBlank { data.optString("email") }
                    if (previous.isNotBlank() && !previous.equals(email, ignoreCase = true)) {
                        listOf(
                            "arena_no_deck", "arena_rank_tracker", "bonus_cards_dry", "bonus_cards_off_date",
                            "club_crystals_date", "club_none_date", "club_slug", "notified_trade_ids",
                            "tower_no_squad", "tower_squad", "tracked_active_trades", "visit_ping_day",
                            "halloween_candy_day", "halloween_event_info", "halloween_watch_state", "account_profile"
                        ).forEach { data.remove(it) }
                        listOf("reading_state.json", "manual_arena_state.json", "jackpot_cards.json",
                            "arena_management.json", "session_cache.json").forEach { File(dir, it).delete() }
                    }

                    data.put("email", email)
                    data.put("password", password)
                    data.put("login_method", org.json.JSONObject.NULL)
                    data.put("account_email", email)

                    val temp = File(dir, "user_data.json.tmp")
                    temp.writeText(data.toString(4), Charsets.UTF_8)
                    temp.setReadable(false, false)
                    temp.setReadable(true, true)
                    temp.setWritable(false, false)
                    temp.setWritable(true, true)
                    if (!temp.renameTo(target)) {
                        temp.delete()
                        throw java.io.IOException("Could not save Buffy account settings")
                    }
                    target.setReadable(false, false)
                    target.setReadable(true, true)
                    target.setWritable(false, false)
                    target.setWritable(true, true)
                    dir.setReadable(false, false)
                    dir.setReadable(true, true)
                    dir.setWritable(false, false)
                    dir.setWritable(true, true)
                }
                ui.post {
                    if (isFinishing || isDestroyed) return@post
                    submitting = false
                    s.dismissible = true
                    s.dialog.setCancelable(true)
                    submitBtn.isEnabled = true
                    cancelBtn.isEnabled = true
                    submitBtn.setTextIfChanged("Save and start")
                    if (result.isSuccess) {
                        if (!closed) s.close()
                        ServerService.restartAppServices(app)
                        design.snackbar("MangaBuff account saved. Buffy is starting.", long = true)
                        refresh()
                    } else {
                        val reason = result.exceptionOrNull()?.message ?: "Could not save the account"
                        if (!closed) s.snackbar(reason) else design.snackbar(reason, long = true)
                    }
                }
            }, "buffy-account-setup").apply { isDaemon = true; start() }
        }
        val row = design.row().apply { gravity = Gravity.END }
        row.addView(cancelBtn, design.lp(0, -2, 1f, end = Space.SM))
        row.addView(submitBtn, design.lp(0, -2, 1f))
        s.body.addView(row, design.lp(top = Space.XXL))
        s.show()
    }

    /** Sends a one-off test message without writing the bot token to logs. */
    private fun telegramTestMessage(token: String, chatId: String): String? {
        return try {
            val connection = (java.net.URL("https://api.telegram.org/bot" + token + "/sendMessage")
                .openConnection() as java.net.HttpURLConnection)
            try {
                connection.requestMethod = "POST"
                connection.connectTimeout = 12_000
                connection.readTimeout = 12_000
                connection.doOutput = true
                connection.setRequestProperty("Content-Type", "application/x-www-form-urlencoded; charset=UTF-8")
                val params = "chat_id=" + java.net.URLEncoder.encode(chatId, "UTF-8") +
                    "&text=" + java.net.URLEncoder.encode("✅ Buffy: Telegram notifications are connected.", "UTF-8")
                connection.outputStream.use { it.write(params.toByteArray(Charsets.UTF_8)) }
                val status = connection.responseCode
                val stream = if (status in 200..299) connection.inputStream else
                    (connection.errorStream ?: throw java.io.IOException("Telegram returned HTTP " + status))
                val body = stream.bufferedReader(Charsets.UTF_8).use { it.readText() }
                val json = runCatching { org.json.JSONObject(body) }.getOrNull()
                if (status in 200..299 && json?.optBoolean("ok") == true) {
                    null
                } else {
                    json?.optString("description")?.takeIf { it.isNotBlank() }
                        ?: ("Telegram returned HTTP " + status)
                }
            } finally {
                connection.disconnect()
            }
        } catch (e: Exception) {
            e.message?.takeIf { it.isNotBlank() } ?: e.javaClass.simpleName
        }
    }

    /** Telegram credentials share the protected Buffy data file; the token is never echoed back. */
    private fun buffyTelegramSheet(app: AppDef) {
        val dir = File(alpine.root, "var/lib/buffy")
        val target = File(dir, "user_data.json")
        val saved = if (target.isFile) {
            runCatching { org.json.JSONObject(target.readText(Charsets.UTF_8)) }.getOrElse { org.json.JSONObject() }
        } else org.json.JSONObject()
        val savedToken = saved.optString("tg_token")
        val savedChatId = saved.optString("tg_chat_id")
        val s = design.sheet(
            "Telegram notifications",
            "Enter a bot token and the chat where Buffy should send notifications.",
        )
        s.body.addView(
            design.text(
                "1. Open @BotFather in Telegram and create a bot with /newbot.\n" +
                    "2. Open your new bot and send /start.\n" +
                    "3. Get your numeric Chat ID from @userinfobot and enter it below.",
                TypeStyle.BodySmall,
            ),
            design.lp(bottom = Space.MD),
        )
        val tokenField = design.field(s.body, "Bot token (leave empty to keep saved)", "", secret = true)
        val chatField = design.field(s.body, "Chat ID", savedChatId)
        var enabled = saved.optBoolean("tg_enabled", false)
        val enabledRow = design.switchRow(
            Icon.Bell,
            "Enable Telegram notifications",
            "Send bot messages and daily summaries to this chat",
            enabled,
        ) { enabled = it }
        s.body.addView(enabledRow.view, design.lp(top = Space.SM))

        var closed = false
        var submitting = false
        s.onClosed = {
            closed = true
            tokenField.edit.setText("")
        }
        val cancelBtn = design.button(getString(R.string.common_cancel), ButtonKind.Text) {
            if (!submitting) s.close()
        }
        lateinit var saveBtn: UiButton
        saveBtn = design.button("Save and test", ButtonKind.Filled) {
            if (submitting) return@button
            tokenField.error(null)
            chatField.error(null)
            val token = tokenField.value.trim().ifBlank { savedToken }
            val chatId = chatField.value.trim()
            if (enabled && (token.isBlank() || token.length > 120 ||
                    token.count { it == ':' } != 1 ||
                    token.any { !(it.isLetterOrDigit() || it == ':' || it == '_' || it == '-') })) {
                tokenField.error("Enter a valid token from @BotFather")
                return@button
            }
            if (enabled && !chatId.matches(Regex("-?[0-9]{1,20}"))) {
                chatField.error("Enter a numeric Chat ID")
                return@button
            }

            submitting = true
            s.dismissible = false
            saveBtn.isEnabled = false
            cancelBtn.isEnabled = false
            saveBtn.setTextIfChanged("Saving…")
            s.dialog.setCancelable(false)

            Thread({
                val result = runCatching {
                    if (enabled) {
                        val testError = telegramTestMessage(token, chatId)
                        if (testError != null) throw java.io.IOException(testError)
                    }
                    if (!dir.exists() && !dir.mkdirs()) throw java.io.IOException("Buffy data folder is unavailable")
                    val data = if (target.isFile) {
                        runCatching { org.json.JSONObject(target.readText(Charsets.UTF_8)) }
                            .getOrElse { org.json.JSONObject() }
                    } else org.json.JSONObject()
                    if (token.isNotBlank()) data.put("tg_token", token)
                    if (chatId.isNotBlank()) data.put("tg_chat_id", chatId)
                    data.put("tg_enabled", enabled)

                    val temp = File(dir, "user_data.json.tmp")
                    temp.writeText(data.toString(4), Charsets.UTF_8)
                    temp.setReadable(false, false)
                    temp.setReadable(true, true)
                    temp.setWritable(false, false)
                    temp.setWritable(true, true)
                    if (!temp.renameTo(target)) {
                        temp.delete()
                        throw java.io.IOException("Could not save Telegram settings")
                    }
                    target.setReadable(false, false)
                    target.setReadable(true, true)
                    target.setWritable(false, false)
                    target.setWritable(true, true)
                    dir.setReadable(false, false)
                    dir.setReadable(true, true)
                    dir.setWritable(false, false)
                    dir.setWritable(true, true)
                }
                ui.post {
                    if (isFinishing || isDestroyed) return@post
                    submitting = false
                    s.dismissible = true
                    s.dialog.setCancelable(true)
                    saveBtn.isEnabled = true
                    cancelBtn.isEnabled = true
                    saveBtn.setTextIfChanged("Save and test")
                    if (result.isSuccess) {
                        if (!closed) s.close()
                        ServerService.restartAppServices(app)
                        design.snackbar(
                            if (enabled) "Telegram connected. Test message sent; Buffy is restarting."
                            else "Telegram notifications disabled.",
                            long = true,
                        )
                        refresh()
                    } else {
                        val reason = result.exceptionOrNull()?.message ?: "Could not save Telegram settings"
                        if (!closed) s.snackbar(reason) else design.snackbar(reason, long = true)
                    }
                }
            }, "buffy-telegram-setup").apply { isDaemon = true; start() }
        }
        val row = design.row().apply { gravity = Gravity.END }
        row.addView(cancelBtn, design.lp(0, -2, 1f, end = Space.SM))
        row.addView(saveBtn, design.lp(0, -2, 1f))
        s.body.addView(row, design.lp(top = Space.XXL))
        s.show()
    }

    private fun buffyLogSheet() {
        val file = File(Paths(this).logs, "buffy.log")
        val lines = LogRing.lastLines(file, 250)
        val s = design.sheet("Buffy journal", "Recent output from the MangaBuff service")
        val body = lines.joinToString("\n").ifBlank { "No Buffy output yet. Start the server and connect your MangaBuff account." }
        s.body.addView(
            design.text(body, TypeStyle.BodySmall).apply {
                typeface = Typeface.MONOSPACE
                setTextIsSelectable(true)
            },
            design.lp(top = Space.SM, bottom = Space.MD),
        )
        s.done()
        s.show()
    }
'''
    replace_once(
        activity,
        '''    private fun setupLoginError(app: AppDef, res: AppAuth.SetupResult): String = when (res.errorKey) {''',
        buffy_methods + '''
    private fun setupLoginError(app: AppDef, res: AppAuth.SetupResult): String = when (res.errorKey) {'''
    )
    replace_once(
        activity,
        '''        g.item(run.view)
        // Built inside the Minecraft branch, attached once the simple rows are in place.
        var advanced: LinearLayout? = null
        if (app.id == "minecraft") {''',
        '''        g.item(run.view)
        if (app.id == "buffy") {
            g.item(design.listRow(
                Icon.Bell,
                "Telegram notifications",
                "Connect a Telegram bot and choose where Buffy sends messages",
            ) {
                s.close()
                buffyTelegramSheet(app)
            }.view)
            g.item(design.listRow(Icon.Key, "Change MangaBuff account", "Update the saved email or password") {
                s.close()
                buffySetupSheet(app)
            }.view)
            g.item(design.listRow(
                Icon.Bell,
                "Enable comments",
                "Set comments_enabled to true and restart Buffy",
            ) {
                s.close()
                enableBuffyComments(app)
            }.also { it.setEnabled(!busy) }.view)
            g.item(design.listRow(Icon.Refresh, "Restart Buffy", "Restart the background service") {
                ServerService.restartAppServices(app)
                design.snackbar("Restarting Buffy…")
            }.also { it.setEnabled(!busy) }.view)
            g.item(design.listRow(Icon.Logs, "View Buffy journal", "Read recent bot activity") {
                s.close()
                buffyLogSheet()
            }.view)
        }
        // Built inside the Minecraft branch, attached once the simple rows are in place.
        var advanced: LinearLayout? = null
        if (app.id == "minecraft") {'''
    )
    print("Buffy overlay applied successfully.")
    print("Build with: ./gradlew --no-daemon -PbuffyEdition=true assembleRelease")

if __name__ == "__main__":
    main()
