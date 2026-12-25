# My Extensions

收錄三個中文 extension。MMCG18H 與 MMCG18HD 標記為 18+，CxC GL 標記為混合內容。

| 模組 | 顯示名稱 | Source ID |
| --- | --- | --- |
| `src/zh/mmcg18h` | 18H長篇 | `7299580301159591278` |
| `src/zh/mmcg18hd` | 18H短篇、同人 | `7128722986121480384` |
| `src/zh/cxcgl` | CxC GL | `2275339928755032272` |

## 訂閱

在客戶端新增 extension repo 時，貼上下列其中一個網址。

- 新版索引 `https://raw.githubusercontent.com/crystalcat529/my-extensions/repo/index.pb`
- 舊版索引 `https://raw.githubusercontent.com/crystalcat529/my-extensions/repo/index.min.json`

`index.json` 是新版索引的可讀版本。APK 與圖示直接存放在 `apk/`、`icon/`，可開啟 `index.html` 查看本機下載清單。舊版 1.4 建置只提供 APK，沒有獨立 JAR。

## 更新原始碼

原始碼在 `~/Codes/extensions-source`。建置時請在該目錄簽出 `main`，保留本機的 `src/zh/cxcgl`。

- MMCG18H 和 MMCG18HD 使用 `custom-source` 分支已提交的內容，更新時遞增 `build.gradle` 的 `extVersionCode`。
- CxC GL 使用目前 HEAD 的共用建置檔與工作區的 `src/zh/cxcgl`，包含未提交的變更。更新時遞增 `build.gradle.kts` 的 `versionCode`。建置需 JDK 25（macOS 自動尋找，亦可指定 `JAVA_HOME_25`），產出 APK 和 JAR。若已有用相同金鑰簽署的成品，可用 `python3 tools/build.py --cxcgl-build ../extensions-source/src/zh/cxcgl/build` 只更新 CxC GL。

索引格式取自 Keiyoushi extensions-source 的 `.github/scripts/index.proto`。

## 本機預覽

需 Python 3.10+、Python 套件 `protobuf>=4.25`、`protoc`、Git、tar、JDK 17 和 Android SDK Build Tools 35.0.0。SDK 預設位於 `~/Library/Android/sdk`，可用 `ANDROID_HOME` 指定。

```sh
python3 tools/build.py --preview --out .preview
```

預覽僅涵蓋兩個 1.4 模組，會讀取來源目錄中現有的 debug APK，不會重新編譯。根目錄若含指向 `-debug.apk` 的索引，也屬於預覽。請勿直接發佈，這些 APK 已列入 .gitignore。

## 正式建置

另需 Android SDK Platform 34 和可下載 Gradle 8.13 與相依套件的環境。每次更新請沿用首次發佈的簽署金鑰。請在本機設定簽署環境變數後建置，金鑰與密碼應存放在專案外。

```sh
(
  export KEYSTORE="$HOME/.android/my-extensions/release.jks" ALIAS=my-extensions
  export KEY_STORE_PASSWORD="$(cat "$HOME/.android/my-extensions/password")"
  export KEY_PASSWORD="$KEY_STORE_PASSWORD"
  python3 tools/build.py && python3 tools/verify.py
)
```

建置與驗證成功後，確認索引、APK 和圖示的變更，再提交到 `repo` 分支。

```sh
git add apk jar icon index.html index.json index.min.json index.pb repo.json
git diff --cached --stat
git commit -m "Update extensions"
git push origin repo
```
