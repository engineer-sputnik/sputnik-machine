# EXP-0003 — E1 hardware: идентификация чипа, схема, первая прошивка blink

Дата: 2026-12-01. Предшественник: EXP-0002.

## Идентификация (уровень: hardware-наблюдение через JTAG)

- Оператор установил udev-правило (0403:6010 → plugdev); устройство
  перечислилось заново (bus 001 dev 125, `crw-rw---- root plugdev`).
- `nix develop --command openFPGALoader -c ft2232 --detect`:
  **IDCODE 0x100481b, manufacturer Gowin, family GW1N, model GW1N(R)-9C,
  irlength 8**. Заказной код GW1NR-LV9QN88PC6/I5 согласуется с чипом.

## Верификация пинов по официальной схеме

Оператор предоставил `hardware/tangnano9k/tang_nano_9k_schematic.pdf`
(Sipeed rev 6202, 2022/10/23). Извлечение: `pdftotext -layout` (poppler-utils
добавлен во flake; первая попытка с именем `poppler_utils` не сработала — переименован
в `poppler-utils`), текст: `artifacts/tang_nano_9k_schematic.txt`.

Подтверждено:
- clk 27 MHz XTAL_IN = **pin 52** (IOR17A/GCLKT_3, банк 2).
- LED1..LED6 = **pins 10, 11, 13, 14, 15, 16** (IOL15A/16B/21B/22B/25B/26B).
- **Банк 3 = VCCO3_1V8 (1.8 В)**: LED и кнопки. Предварительный LVCMOS33 для
  LED был НЕВЕРЕН — исправлен на LVCMOS18 до прошивки.
- Банки 0/1/2 = net VCCO0_1_2_3V3 (3.3 В): clk LVCMOS33 корректен.
- Кнопки: **S1 = pin 3** (IOT2A), **S2 = pin 4** (IOL5A/JTAG_SEL), банк 3, 1.8 В.
  Предположение агента «S1=4, S2=3» было неверным; схема — источник истины.
- HDMI (банк 0, 3.3 В, резисторная псевдо-TMDS сеть):
  D0_P/N = 71/70, D1_P/N = 73/72, D2_P/N = 75/74, CK_P/N = 69/68.
- На плате: BL702 (отладчик), SPI flash P25Q32U, TF-слот, RGB LCD FPC.

## Прошивка (уровень: hardware load; визуальное наблюдение — оператор)

- Пересборка с исправленным cst: `tools/build_blink.sh`; ресурсы те же
  (LUT4 5, DFF 24), Fmax 245.52 МГц (PASS at 27).
- Битстрим: `artifacts/blink/blink.fs` SHA256
  `cd8e95ff2c728d2fe551cb7ef8e279cb1f4ff73c7d250a755c99d26073119a54`.
- Команда: `nix develop --command openFPGALoader -b tangnano9k artifacts/blink/blink.fs`
  → SRAM load 100%, **CRC check: Success** (`artifacts/blink/flash_20261201.log`).
- Загрузка в SRAM (энергозависимая), flash-память не тронута.
- Ожидаемый эффект: LED1 мигает, полный цикл ~0.62 с (27e6/2^24 ≈ 1.6 Гц).
  **Факт визуального наблюдения записывается только после подтверждения
  оператора** — агент не наблюдает плату.

## Статус

- [x] JTAG IDCODE прочитан (hardware).
- [x] Пины верифицированы документом оператора.
- [x] Битстрим загружен, CRC OK (hardware).
- [x] Визуальное подтверждение: оператор сообщил «мигает» (2026-12-01, чат). E1 закрыт: hardware-уровень достигнут.

## Следующее

E2: видеотайминг HDMI (640×480@60, пиксельный 25.2 МГц через rPLL, OSER16) +
вертикальный срез физики в симуляции со сверкой с оракулом.
