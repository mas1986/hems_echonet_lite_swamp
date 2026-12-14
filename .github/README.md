# HEMS Echonet Lite – SWAMP Edition

> [!NOTE]
> This repository is an unofficial modified fork of
> [sayurin/hems_echonet_lite](https://github.com/sayurin/hems_echonet_lite).

## About this fork

This fork extends the original HEMS Echonet Lite
integration for Home Assistant with additional
support for the Sharp KI-N52 air purifier.

## Fork-specific features

- Additional support for Sharp KI-N52.
- Automatic synchronization with the upstream repository.
- Release versioning aligned with upstream releases.
- HACS-compatible release packages.

## Sharp UA-KIN52E humidification

On a UA-KIN52E (`KIN52`), humidification is a separate **Humidification** switch. It updates byte 15 of vendor EPC `0xF3` (`0xFF` on, `0x00` off) while preserving the other 26 bytes. The switch is created only when the product code is `KIN52` and EPC `0xF3` is both readable and writable. The fan entity continues to start or stop the whole purifier.

## シャープ UA-KIN52E の加湿

このリポジトリは [sayurin/hems_echonet_lite](https://github.com/sayurin/hems_echonet_lite) の `master` のフォークです。上流のインテグレーションを維持しつつ、上流のカタログでは公開されないシャープ UA-KIN52E（ECHONET 商品コード `KIN52`）の操作を追加しています。

UA-KIN52E では、加湿は独立した **加湿** スイッチです。メーカー独自 EPC `0xF3` の 15 バイト目を更新し（オンは `0xFF`、オフは `0x00`）、残りの 26 バイトは保持します。商品コードが `KIN52` で、EPC `0xF3` が読み書き可能な場合のみスイッチを作成します。ファンエンティティは、これまでどおり本体全体の運転を開始・停止します。

## Upstream synchronization

[![Sync upstream](https://github.com/mas1986/hems_echonet_lite_swamp/actions/workflows/sync-upstream.yml/badge.svg)](https://github.com/mas1986/hems_echonet_lite_swamp/actions/workflows/sync-upstream.yml)

The fork is automatically synchronized with the
upstream repository while preserving fork-specific
modifications.

## Documentation

For general documentation, configuration and
supported devices, see the
[original README](../README.md).

## Credits

All credit for the original integration goes to
[sayurin](https://github.com/sayurin) and the
upstream contributors.

This fork is independently maintained and is not
an official release of the original project.

## License

This project retains the original MIT license.
