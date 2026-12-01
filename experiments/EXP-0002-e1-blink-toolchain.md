# EXP-0002 — E1: среда, идентификация стенда, первый синтез (blink)

Дата: 2026-12-01. commit базы: 0d7ba94 (+ правки этой сессии).

## Окружение (реальные команды)

- Nix 2.34.6, direnv 2.37.1, NixOS 7.0.1; nixpkgs locked rev
  `9aa1957a97793db1ac0df0b9f6a9d1da286a24f9` (nixos-26.05), `flake.lock` в Git.
- `nix develop --command bash tools/probe_environment.sh` →
  `artifacts/probe_environment_20261201.log`.
- `nix develop --command bash tools/check_all.sh` → 12/12 тестов OK, 121 снимок;
  SHA256 трассы совпал с исходным:
  `38a56cacc4c128a512abf5633ed2d3bed965ca494449f9b5b69c7a74b47a2015`
  (`artifacts/check_all_20261201.log`). Уровень: model.
- Flake дополнен агентом: `nextpnr` 0.10 (himbaechel, uarch gowin),
  `python3.withPackages [apycula 0.32]` (gowin_pack), `openfpgaloader` 1.0.0.
  yosys 0.62, iverilog 13.0, verilator 5.048 — уже были.

## Факты о стенде (уровень: наблюдение хоста, НЕ прошивка)

- USB `0403:6010`, iManufacturer=SIPEED, iProduct="JTAG Debugger" — onboard
  отладчик платы Sipeed; `/dev/ttyUSB0`, `/dev/ttyUSB1` существуют.
- Маркировка чипа на плате оператором ещё НЕ подтверждена; используется
  заказной код GW1NR-LV9QN88PC6/I5 (Tang Nano 9K) как рабочее предположение,
  принятое chipdb без ошибок.
- `openFPGALoader -c ft2232 --detect` → `usb_open() failed (-4)`: узел
  `/dev/bus/usb/001/124` имеет права `crw-rw-r-- root root`. Блокер: udev-правило
  (запрошено у оператора, обходные пути запрещены директивой).

## Синтез E1 (уровни: synthesis + timing; hardware — НЕТ)

Команда: `nix develop --command bash tools/build_blink.sh`
(yosys synth_gowin → nextpnr-himbaechel --device GW1NR-LV9QN88PC6/I5
--vopt family=GW1N-9C --freq 27 → gowin_pack -d GW1N-9C).

- Дизайн: `hardware/tangnano9k/blink.v` — 24-бит счётчик от 27 МГц, LED ~1.6 Гц.
- Constraints `hardware/tangnano9k/tangnano9k.cst`: clk=52, led=10 —
  **PROVISIONAL, из знаний агента о схеме Tang Nano 9K, не подтверждены
  документом оператора. Прошивка запрещена до подтверждения.**
- Ресурсы (nextpnr report, `artifacts/blink/report.json`):
  LUT4 5/8640, DFF 24/6480, ALU 26/6480, IOB 2/276, BSRAM 0/26.
- Timing: `Max frequency for clock 'clk_IBUF_I_O': 245.52 MHz (PASS at 27.00 MHz)`
  (`artifacts/blink/nextpnr.log`, отчёт post-route).
- Битстрим: `artifacts/blink/blink.fs`, SHA256
  `34bb13f634bacd06e96f7dfab0e44df9fd8f638522f0297d50093bacd152501a`.

## Неудачные попытки (сохранены)

1. `gowin_pack -d GW1NR-9C` → FileNotFoundError GW1NR-9C.msgpack.xz; правильное
   имя семейства в apycula — GW1N-9C (R-вариант использует ту же базу).
2. `--sdc blink.sdc` с create_clock 37.037 нс игнорировался (constraint остался
   12 МГц по умолчанию); рабочий способ — `--freq 27`.

Итерации агента до успешного битстрима: 3 запуска сборки (2 ошибки, оба
исправления с первого раза). Полный цикл сборки ~5 с.

## Следующая проверка

После udev-правила: `openFPGALoader -c ft2232 --detect` (чтение IDCODE).
После подтверждения пинов оператором: прошивка blink.fs, наблюдение LED.
