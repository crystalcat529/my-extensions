# My Extensions

只收錄兩個自用的中文 extension，均標記為 18+。

| 模組 | 顯示名稱 | Source ID |
| --- | --- | --- |
| `src/zh/mmcg18h` | 18H長篇 | `7299580301159591278` |
| `src/zh/mmcg18hd` | 18H短篇、同人 | `7128722986121480384` |

## 訂閱

在客戶端新增 extension repo 時，貼上下列其中一個網址。

- 新版索引 `https://raw.githubusercontent.com/crystalcat529/my-extensions/repo/index.pb`
- 舊版索引 `https://raw.githubusercontent.com/crystalcat529/my-extensions/repo/index.min.json`

`index.json` 是新版索引的可讀版本。APK 與圖示直接存放在 `apk/`、`icon/`，可開啟 `index.html` 查看本機下載清單。舊版 1.4 建置只提供 APK，沒有獨立 JAR。

## 更新原始碼

在 `~/Codes/extensions-source` 的 `custom-source` 分支修改 Kotlin，並在對應模組的 `build.gradle` 遞增 `extVersionCode` 後提交。建置腳本只匯出該分支已提交的兩個模組和共用建置檔到暫存目錄，不會切換或修改來源工作區。可用 `--source 路徑` 和 `--ref 分支或提交` 覆寫。

目前腳本依照這兩個模組的 Groovy 設定與 HttpSource 預設 ID 規則產生索引。若改用新 DSL 或自訂 ID，需同步更新腳本。索引格式取自 Keiyoushi extensions-source 的 `.github/scripts/index.proto`。

## 本機預覽

需 Python 3.10+、Python 套件 `protobuf>=4.25`、`protoc`、Git、tar、JDK 17 和 Android SDK Build Tools 35.0.0。SDK 預設位於 `~/Library/Android/sdk`，可用 `ANDROID_HOME` 指定。

```sh
python3 tools/build.py --preview --out .preview
```

預覽會讀取來源目錄中現有的 debug APK，不會重新編譯。根目錄若含指向 `-debug.apk` 的索引，也屬於預覽。請勿直接發佈，這些 APK 已列入 .gitignore。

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
git add apk icon index.html index.json index.min.json index.pb repo.json
git diff --cached --stat
git commit -m "Update extensions"
git push origin repo
```
