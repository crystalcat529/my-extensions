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

`index.json` 是新版索引的可讀版本。APK 與圖示直接存放在 `apk/`、`icon/`，可開啟 `index.html` 查看本機下載清單。三個模組均提供簽署的 APK 和 JAR，JAR 位於 `jar/`。

## 更新原始碼

三個模組都使用 Keiyoushi 1.6。建置腳本會從 `~/Codes/extensions-source` 目前的 HEAD 匯出共用建置檔，並複製上表三個目錄的工作區內容（包含未提交的變更）到暫存目錄。更新時請遞增對應 `build.gradle.kts` 的 `versionCode`，並保留原本的 Source ID。索引取自 Gradle 產出的 `keiyoushi-source-info.json`。

## 建置與發佈

需 Python 3.10+、`protobuf>=4.25`、`protoc`、Git、tar、JDK 25 和 Android SDK（含 Build Tools 35.0.0）。macOS 會自動尋找 JDK 25，也可設定 `JAVA_HOME_25` 和 `ANDROID_HOME`。預覽可在下方建置指令加上 `--preview`，將簽署產物輸出到 `.preview/`。已有三個模組的正式建置結果時，可用 `python3 tools/build.py --built ../extensions-source` 匯入。

每次更新請沿用首次發佈的簽署金鑰。請在本機設定簽署環境變數後建置，金鑰與密碼應存放在專案外。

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
