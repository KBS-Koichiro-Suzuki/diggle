# `core/exceptions.py`

## 責務
業務自動化共通の例外階層を定義する。

```text
RuntimeError
└─ AutomationError
   ├─ AuthenticationError
   ├─ PageOperationError
   │  └─ DataSourceNotFoundError
   ├─ DownloadError
   └─ FileSelectionError
```

## 利用状況
収録ソース内では `services.put_kb_cos` が `FileSelectionError` を利用する。他の専用例外は現行のPage Objectでは未使用で、主に `RuntimeError` が送出される。
