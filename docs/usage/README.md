# 利用手順書

機能ごとの使い方。

## 初めに一度だけ要る準備

qata-agent と qata-server を起動し、Claude Code に qata-server を登録しておく（[導入手順書](../install/README.md)）。

## ツール

Claude Code から呼ぶツール（qata-server のツール）の一覧。ツールごとにファイルがある。

| ツール | 何をするか |
| --- | --- |
| [take_screenshot](tools/take_screenshot.md) | 画面を撮る |
| [press_key](tools/press_key.md) | キーを一つ押す |
| [tap_screen](tools/tap_screen.md) | 画面の位置を一つタップする |
| [create_procedure](tools/create_procedure.md) | 手順を保存する（手順の共通の説明もここ） |
| [list_procedures](tools/list_procedures.md) | 保存した手順を一覧する |
| [get_procedure](tools/get_procedure.md) | 保存した手順の中身を読む |
| [update_procedure](tools/update_procedure.md) | 保存した手順の説明と操作の並びを置き換える |
| [rename_procedure](tools/rename_procedure.md) | 保存した手順の名前を直す |
| [delete_procedure](tools/delete_procedure.md) | 保存した手順を消す |
| [run_procedure](tools/run_procedure.md) | 保存した手順を再生する |

## qata-agent を直に呼ぶ

Claude Code を使わない人向けの、試すための使い方。ブラウザやコマンドで撮る・キーを押す・タップする方法は、[qata-agent を直に呼ぶ](agent.md) にある。
