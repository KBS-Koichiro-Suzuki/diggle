# DIGGLE自動処理アプリケーション

## 事前準備

### SharePoint Online（SPO）のローカル同期

本アプリケーションでは、SharePoint Online（SPO）上の共有フォルダに格納されたファイルを使用します。

初回利用時に、以下のSharePointフォルダをOneDriveを使用してローカルPCへ同期してください。

**同期対象**

[KBS_KB運用委託_共有](https://cloudkirin.sharepoint.com/:f:/r/sites/Tc04517/Shared%20Documents/General?d=wb16c7d8d22354400b39051e76b6c9b0f&csf=1&web=1&e=7CeIaf)

#### 同期手順

1. 上記のリンクをWebブラウザーで開きます。

2. SharePointの画面で **「同期」** をクリックします。

3. ブラウザーからMicrosoft OneDriveを開く確認画面が表示された場合は、OneDriveを開くことを許可します。

4. OneDriveによる同期処理が開始されます。

5. Windowsのエクスプローラーを開き、同期したSharePointのフォルダが表示されていることを確認します。

6. 以下のフォルダがローカルPCから参照できることを確認します。

```text
KIRIN/
└─ KBS_KB運用委託_共有 - General/
   └─ 01_インプットデータ/
```

> [!IMPORTANT]
> 本アプリケーションは、SharePoint Onlineへ直接アクセスするのではなく、
> OneDriveによってローカルPCへ同期されたフォルダを参照します。
>
> アプリケーション実行前にOneDriveが起動し、対象フォルダが正常に同期されていることを確認してください。

#### ファイルをローカルで利用可能にする

OneDriveの設定によっては、ファイルがクラウド上にのみ存在し、必要になったタイミングでダウンロードされる場合があります。

安定した自動処理を行うため、必要に応じて対象フォルダをエクスプローラーで右クリックし、

**「このデバイス上で常に保持する」**

を選択してください。

これにより、アプリケーション実行時に対象ファイルがローカルPCから読み取れる状態を維持できます。

---

## 開発環境初期設定

### 1. Pythonバージョンの確認

VS Codeでプロジェクトフォルダを開き、ターミナルから以下を実行します。

```powershell
python --version
```

以下のようにPython 3.14が表示されることを確認します。

```text
Python 3.14.x
```

---

### 2. 仮想Python環境の作成

プロジェクト直下で以下を実行し、仮想Python環境 `.venv` を作成します。

```powershell
python -m venv .venv
```

`.venv` は開発環境ごとに作成するため、Git管理対象には含めません。

---

### 3. 仮想Python環境の有効化

PowerShellの場合は以下を実行します。

```powershell
.\.venv\Scripts\Activate.ps1
```

有効化されると、ターミナルの先頭に `(.venv)` が表示されます。

```text
(.venv) PS C:\...\diggle>
```

使用しているPythonを確認する場合は以下を実行します。

```powershell
python -c "import sys; print(sys.executable)"
```

プロジェクト配下の `.venv` が表示されれば正常です。

```text
C:\...\diggle\.venv\Scripts\python.exe
```

---

### 4. VS CodeのPython Interpreter設定

VS Codeで以下を実行します。

1. `Ctrl + Shift + P` を押す
2. `Python: Select Interpreter` を選択する
3. `.venv\Scripts\python.exe` を選択する

---

### 5. 必要なライブラリのインストール

仮想Python環境が有効になっている状態で、以下を実行します。

```powershell
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

`requirements.txt` に本アプリケーションで使用するライブラリ、およびEXEビルド用のPyInstallerを定義します。

---

### 6. 設定ファイルの確認

環境ごとに異なる設定は `.env` に設定します。

```env
SHARED_FOLDER=KIRIN/KBS_KB運用委託_共有 - General/01_インプットデータ

HEADLESS=true

DEFAULT_TIMEOUT_MS=30000
NAVIGATION_TIMEOUT_MS=60000

LOG_LEVEL=debug
```

`SHARED_FOLDER` には、事前準備でOneDriveに同期したSharePoint Online上のフォルダを指定します。

秘密情報ではないアプリケーション設定は `src/config.yaml` に定義します。

Playwrightでは内包Chromiumではなく、端末にインストールされているGoogle Chromeを使用します。

```yaml
browser:
  channel: chrome
  executable_path: null
  user_data_dir: user_data
  slow_mo_ms: 0
```

そのため、本プロジェクトでは以下のコマンドによるPlaywright管理Chromiumのインストールは不要です。

```text
python -m playwright install chromium
```

---

## アプリケーションの実行

仮想Python環境を有効化します。

```powershell
.\.venv\Scripts\Activate.ps1
```

`src` フォルダへ移動します。

```powershell
cd src
```

アプリケーションを起動します。

```powershell
python main.py
```

---

## EXEのビルド

PyInstallerのインストールを確認します。

```powershell
python -m PyInstaller --version
```

VS Codeで

```text
Ctrl + Shift + B
```

を押し、`Build EXE` タスクを実行します。

ビルドが正常終了すると、プロジェクト直下の `dist` フォルダに以下が生成されます。

```text
dist/
└─ kb_automation.exe
```

---

## 開発環境を再度開いた場合

`.venv` を一度作成した後は、毎回作り直す必要はありません。

```powershell
.\.venv\Scripts\Activate.ps1
```

その後、アプリケーションを実行します。

```powershell
cd src
python main.py
```

`requirements.txt` が変更された場合は、以下を再実行します。

```powershell
python -m pip install -r requirements.txt
```