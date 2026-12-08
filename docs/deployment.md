# Deployment and local setup

## 1. Configuration

```bash
cd mvp
copy .env.example .env        # macOS/Linux: cp .env.example .env
```

Fill in at least one LLM key (free: Gemini, Groq or OpenRouter) and, for anything beyond local testing, `JWT_SECRET`. Every key is documented in [`.env.example`](../.env.example). `.env` and `backend/.env` are git-ignored; never commit them. (`backend/.env` is still read for backwards compatibility with the MVP.)

## 2. Backend — one command (Docker, PostgreSQL + pgvector)

```bash
docker compose up --build            # API on http://localhost:8000
API_PORT=8010 docker compose up -d   # if 8000 is taken (PowerShell: $env:API_PORT=8010; docker compose up -d)
```

The backend container runs `alembic upgrade head`, then the idempotent KB seed, then uvicorn. Health: `GET /health/live`, `GET /health/ready` (database, approved KB count, configured LLM providers, email/SMS provider status). Interactive docs at `/docs` unless `APP_ENV=production`.

## 3. Backend — without Docker (Windows, SQLite)

Requires Python 3.12 (3.10+ should work).

```powershell
cd mvp\backend
py -3.12 -m venv .venv
.venv\Scripts\activate
pip install -r requirements-dev.txt
alembic upgrade head                 # creates backend\embrace.db
python -m scripts.seed               # curated knowledge base
python -m scripts.seed --demo        # optional demo caregiver (set DEMO_CAREGIVER_PASSWORD first)
python -m scripts.check_llm          # checks each configured provider, never prints keys
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

`--host 0.0.0.0` lets a phone on the same Wi-Fi reach the laptop (allow Python through Windows Firewall when asked).

### Database tasks

| Task | Command (in `backend/`) |
|---|---|
| Apply migrations | `alembic upgrade head` |
| Roll back everything | `alembic downgrade base` |
| New migration after model change | `alembic revision -m "describe change"` (write upgrade/downgrade by hand; keep SQLite + PostgreSQL branches as in `0001_initial`) |
| Seed / refresh KB (keeps review status) | `python -m scripts.seed` |
| Re-embed after changing `EMBEDDING_PROVIDER` | `python -m scripts.reembed` |
| Point at PostgreSQL | `DATABASE_URL=postgresql+psycopg://user:pass@host:5432/embrace` |

## 4. Flutter app on Windows (laptop review / demo)

Prerequisites (one-time):
1. Flutter SDK (stable) on PATH — `flutter doctor`.
2. **Visual Studio 2022+ (or Build Tools) with the "Desktop development with C++" workload**, including a Windows 10/11 SDK, "C++ CMake tools for Windows" and **"C++ ATL for latest build tools"** (`flutter_secure_storage` needs `atlstr.h`; add it with `vs_installer.exe modify --installPath "<BuildTools path>" --add Microsoft.VisualStudio.Component.VC.ATL --passive`). `flutter doctor` must show the Visual Studio line without errors.
3. **Windows Developer Mode ON** (Settings → System → For developers), required by Flutter to build apps that use plugins (symlinks). Command: `start ms-settings:developers`.

```powershell
cd mvp\mobile
flutter pub get
flutter run -d windows                                         # uses http://127.0.0.1:8000
flutter run -d windows --dart-define=API_BASE_URL=http://127.0.0.1:8010
flutter build windows                                          # build\windows\x64\runner\Release\embrace_app.exe
```

**Voice input on Windows** uses the classic Windows speech recognizers (SAPI) and needs one installed for the app language.
Check: `Get-ChildItem HKLM:\SOFTWARE\Microsoft\Speech\Recognizers\Tokens`. Add English (admin PowerShell):
`Add-WindowsCapability -Online -Name "Language.Speech~~~en-US~0.0.1.0"`, or Settings → Time & language → Language & region →
add *English (United States)* with *Speech recognition*. Windows has no Arabic recognizer, so in Arabic the app asks the child to type.
The app uses a patched copy of `speech_to_text_windows` (`mobile/packages/`, see EMBRACE_PATCH.md) so it uses the right language instead of the system default.

The server address can also be changed in the app: **Settings → Server address → Save · Test connection**.

## 5. Flutter app on Android

Prerequisites: an Android SDK, a JDK 17+, `flutter doctor --android-licenses` accepted, and a phone with USB debugging (or an emulator).

Android Studio is not required. Lightweight setup (no admin rights; ≈4–5 GB on disk once the NDK and Gradle cache are in), as used on the dev laptop:
1. JDK 17 zip (Eclipse Temurin) unpacked to `%LOCALAPPDATA%\Programs\jdk\`.
2. Android command-line tools (`commandlinetools-win-*_latest.zip` from dl.google.com) unpacked to `%LOCALAPPDATA%\Android\Sdk\cmdline-tools\latest\`.
3. From `cmd` (PowerShell splits the `;` in package names):
   `sdkmanager.bat --licenses` then `sdkmanager.bat platform-tools "platforms;android-36" "build-tools;36.0.0" "ndk;28.2.13676358"`.
   Install the NDK yourself (≈2 GB unpacked): Gradle's automatic NDK install fails with this sdkmanager version. Gradle installs CMake 3.22.1 automatically. The first `flutter build apk` took ~14 min (Gradle cache ≈1.6 GB).
4. `flutter config --android-sdk %LOCALAPPDATA%\Android\Sdk --jdk-dir <jdk folder>` and `flutter doctor --android-licenses`.
5. Skip the emulator (≈2 GB more): use a real phone with Developer options → USB debugging, same Wi-Fi as the laptop.

```powershell
cd mvp\mobile
flutter devices
flutter run                                                    # emulator → http://10.0.2.2:8000 by default
flutter run --dart-define=API_BASE_URL=http://192.168.1.20:8000   # physical phone → laptop LAN IP
flutter build apk --release --dart-define=API_BASE_URL=https://api.example.org
```

- **Debug builds** allow plain `http://` (needed for a local laptop backend) via `android/app/src/debug/AndroidManifest.xml`.
- **Release builds** use Android's default HTTPS-only policy. Put the API behind TLS (e.g. a reverse proxy such as Caddy/nginx, or a managed host) before building a release APK.
- Release signing: create a keystore and configure `android/key.properties` per https://docs.flutter.dev/deployment/android (the template currently signs release with the debug key).

## 6. Production checklist

- `APP_ENV=production`, strong `JWT_SECRET`, `ADMIN_EMAILS` set, HTTPS in front of the API, `ALLOWED_ORIGINS` limited.
- Managed PostgreSQL with pgvector, backups, and encryption at rest; restrict DB network access.
- Rate limiting here is **in-process**: with more than one API instance put a shared limiter (gateway, Redis) in front.
- Configure at least one out-of-app alert channel (SMTP or Twilio, or a private ntfy topic via the in-app webhook setting) and test it from **Notifications → Send test alert**.
- Review and approve the knowledge base with specialists; native-speaker review of Arabic.
- Log shipping: logs are JSON on stdout and never contain child message text (alerts store only a redacted 160-character excerpt, which can be disabled with `SAFETY_STORE_EXCERPT=false`).
- Data-protection review (GDPR/COPPA/local law) for children's data, retention policy, and a DPA with each LLM provider. Child message text and the child's nickname are sent to the configured LLM provider.
