// Go 版の qata-agent（アイディア 0004）。ビルドとテストは Go 1.10 で、GOPATH の qata/agent に置いて行う（.github/scripts/go110.sh）。
// このファイルは golangci-lint（新しい Go で動く）がパッケージを読むためにある。Go 1.10 は読まない。
// 外のモジュールに頼らない（標準ライブラリと syscall だけ）。決まりは .claude/skills/worker-flow/coding-rules.md の「Go 版」。
module qata/agent

go 1.10
