# JobPulse for Android

Native Kotlin and Jetpack Compose client for the JobPulse FastAPI project. This folder contains the Android Studio project. It reads the API in [`backend/`](../backend/README.md). No dataset files, Python setup or model training are needed inside the Android project.

## Open with JDK 25

1. Clone the repository and open the **frontend** folder, which contains `settings.gradle.kts`, in Android Studio.
2. Use an Android Studio version compatible with Android Gradle Plugin 9.5.3, as in the original Android project. In **Settings → Build, Execution, Deployment → Build Tools → Gradle**, use the project's **Gradle wrapper** and set **Gradle JDK** to the installed **JDK 25**. Select the JDK directory containing `bin`, not the executable. Do not change the IDE runtime.
3. In SDK Manager, install **Android SDK Platform 35** and **Android SDK Build-Tools 36.0.0** if missing. The emulator can run a newer Android version.
4. Turn off Gradle offline mode for the first sync. Choose **File → Sync Project with Gradle Files**. FastAPI can stay off during sync and compilation.

If sync fails, run the following from the `frontend` folder in PowerShell with `JAVA_HOME` pointing to the JDK 25 directory for that terminal.

```powershell
.\gradlew.bat --version
.\gradlew.bat help --stacktrace
```

The output should show Gradle 9.6.0 and Java 25. If it still shows Gradle 8.9, check the project folder and wrapper selection. If the terminal and IDE use different Java versions, check Gradle JDK and any local `org.gradle.java.home` override. This project has no machine-specific JDK path. On Linux or macOS, use `./gradlew` in place of `.\gradlew.bat`.

## Run on an emulator

1. Start the backend from the repository root with its Python environment active. Install its dependencies as described in `backend/README.md` if needed.

   ```text
   python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000 --no-proxy-headers --no-access-log
   ```

   Leave that terminal open. On the computer, open http://127.0.0.1:8000/ready and look for `{"status":"ready"}`.

2. Choose the **app** run configuration, **debug** build variant and a standard Android Studio emulator running API 24 or later. Press Run. The app uses `http://10.0.2.2:8000/`, Android Emulator's address for the development computer. The app adds `api/v1/` to data requests automatically. The two status routes are at the root.
3. The status button and controls icon at the top open Connection. If FastAPI started after the app, tap **Reconnect and refresh**. Use the same button after changing the backend export.

## Run on a physical phone

Enable USB debugging and authorize the computer. Connect the phone, then run `adb reverse tcp:8000 tcp:8000` in a terminal with Android SDK Platform Tools on the path. Choose **USB phone** in Connection. The phone then reaches the same local server through `http://127.0.0.1:8000/`. Repeat port reversal after reconnecting the device. Remove it with `adb reverse --remove tcp:8000`.

Plain HTTP is limited to the two development hosts in debug builds. The release variant blocks cleartext. For deployment, configure a real HTTPS service before building a release. If Android requests local network access for the debug build, grant it to reach your development host.

## Using the app

- **Home** shows national counts and dates, a demand chart and ranked markets. Choose a ranked row to explore it. A vacancy is one opening. One posting can advertise many openings.
- **Explore** provides demand by market, time window and interval, annual pay quartiles by four dimensions, and dataset coverage. Tap or drag on a chart, or use its arrow controls to inspect exact observations. Salary tables describe the full export.
- **Forecast** lets you choose a market and model, inspect the next estimate and compare historical estimates with actuals. Chart dates are independent of the full test-period scores. Market, Group and All change the scope of the error metrics. Expand a model in the all-markets comparison to see its full metrics.
- **Portal** searches regions and occupation groups. Sort by name or vacancies, save markets on the device and jump into detailed analytics. The server exposes aggregate markets, with no individual listings or applications.
- **Connection** shows the current host, dataset and snapshot. Its inspector runs all 16 typed GET requests individually with the current selection. Tap a route to read or copy the decoded response as JSON.

## Endpoint coverage

All entries except `/health` and `/ready` are relative to `/api/v1/`.

| Screen | GET routes |
|---|---|
| Connection | `/health`, `/ready`, `metadata` |
| Home | `dashboard`, `dashboard/top-provinces`, `dashboard/top-occupations` |
| Portal and market selectors | `provinces`, `occupations` |
| Explore | `demand/{segment_type}/{segment_id}`, `salaries/{dimension}` |
| Forecast | `forecasts/{segment_type}/{segment_id}`, `forecasts/compare`, `forecasts/history` |
| Model analysis | `models`, `models/metrics`, `models/comparison` |

The app displays the export's dates. A missing future outcome is **Not observed**. A missing metric is **Unavailable**. Missing salary summaries use a dash. Genuine zero values remain zero. The app uses the backend snapshot header to prevent mixing results across exports. It never supplies sample values on failure. Only bookmarks and the chosen host persist locally.

## Build and test

Gradle 9.6.0 runs on JDK 25. Android Gradle Plugin 9.5.3 handles Kotlin directly, with Kotlin, Compose compiler and serialization plugins aligned to 2.4.21. Keep Java 17 in `compileOptions`. It sets the Android bytecode target, independently of the JDK running Gradle. The application ID remains `com.example.jobpulse`. If Android reports a signing conflict with the previous development build, use a separate emulator or uninstall the older build after preserving anything you need.

```bash
# Linux or macOS
chmod +x gradlew
./gradlew :app:testDebugUnitTest :app:assembleDebug
```

```powershell
# Windows PowerShell
.\gradlew.bat :app:testDebugUnitTest :app:assembleDebug
```

Tests use a local HTTP test server and run independently of the Python backend. Test cases are confined to `app/src/test`. The debug APK produced by Gradle is under `app/build/outputs/apk/debug/`.
